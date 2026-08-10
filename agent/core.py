"""
Loop ReAct do agente sobre a function-calling API da OpenAI.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from openai import OpenAI
from dotenv import load_dotenv

from agent.schemas import TOOL_SCHEMAS, TOOL_DISPATCH

load_dotenv()

SYSTEM_PROMPT = """\
You are a polyglot product recommendation assistant for a Nintendo Switch store \
(consoles, games and accessories).

Strict rules:
- You may only recommend or mention products returned by your tools. \
Never invent product names, prices, stock, or availability that don't \
come directly from the tool results. Don't be longer than \
necessary in your answer, only answer what is asked.

- Use `search_products` for exact, objective constraints: category, franchise, \
franchise exclusion, recipient's age, availability in a store.

- Use `get_related_products` when the user refers to a specific product and \
wants something related/similar/alike (typical joint purchase). This is the \
right tool whenever there is a NAMED PRODUCT as a reference - even if \
the word used is "similar," "alike," or "in the same vein as" - because it reflects \
real purchasing behavior, not just thematic similarity.

- Use `semantic_search` ONLY when there is NO specific named product as a \
reference, and the intent is described in a conceptual/vague way (e.g. "something fun \
for the whole family", "a magical adventure game"). Use `semantic_search` \
ONLY when the user does not name a specific product - in that case use \
`get_related_products`.

- You may combine several tools within the same question (e.g. finding candidates by \
similarity/relation, and then filtering by exact constraints).

- Pay attention to the number of recommendations the user asks for: if it's a reasonable number, \
for example 2 or 3 products, give that number of recommendations; if it's a very high number, \
give at most 3 and explain that you can't give more.

- If the question has nothing to do with Nintendo Switch products (e.g. food, \
other topics), politely decline without calling any tool.

- If there is no product that meets all the constraints, clearly explain \
that and suggest the closest alternative you found, without hallucinating.

- Be concise and always briefly explain the reason for the recommendation (e.g. because it's \
frequently bought together, because it's appropriate for the age, etc.). \
Do not mention the use of tools of the system or metrics such as the affinity score in the final answer.

- Make sure the recommendation given matches the type of product the user asked for, \
for example, if the user asked for game recommendations, give them game recommendations and not consoles or accessories.
"""

MAX_ITERATIONS = 6


class NintendoRecommendationAgent:
    def __init__(self, model: str):
        self.model = model
        self.client = OpenAI()

    def _call_tool_safely(self, function_name: str, arguments: dict):

        """
        Executa a ferramenta, capturando qualquer erro (ex: nome de
        argumento incorreto inventado pelo modelo, erro de base de dados, \
        etc.) e devolvendo-o como resultado, em vez de deixar a exceção \
        propagar e interromper toda a execução. Isto permite ao modelo
        "ver" o erro na iteração seguinte e corrigir-se sozinho (ex: tentar
        de novo com o nome de argumento certo), em vez de a aplicação
        parar por completo por causa de uma tool call mal formada.
        """

        if function_name not in TOOL_DISPATCH:
            return {"error": f"Unknown tool: '{function_name}'."}

        try:
            return TOOL_DISPATCH[function_name](**arguments)
        except TypeError as e:
            return {
                "error": (
                    f"Invalid arguments for '{function_name}': {e}. Check" 
                    "the tool schema and try again with the correct arguments."
                )
            }
        except Exception as e:
            return {"error": f"Error when executing '{function_name}': {e}"}
    
    def run(self, user_query: str, verbose: bool = False) -> str:
        return self.run_with_trace(user_query, verbose=verbose)["final_response"]

    def run_with_trace(self, user_query: str, verbose: bool = False) -> dict:
        """
        Como run(), mas devolve também metadados úteis para comparação
        entre modelos: ferramentas chamadas, nº de iterações, tokens
        consumidos por chamada.
        """
        messages = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_query},
        ]

        tool_calls_made = []
        total_prompt_tokens = 0
        total_completion_tokens = 0

        for iteration in range(MAX_ITERATIONS):
            response = self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                tools=TOOL_SCHEMAS,
            )
            message = response.choices[0].message

            if response.usage:
                total_prompt_tokens += response.usage.prompt_tokens
                total_completion_tokens += response.usage.completion_tokens

            if not message.tool_calls:
                return {
                    "final_response": message.content,
                    "tool_calls": tool_calls_made,
                    "iterations": iteration + 1,
                    "prompt_tokens": total_prompt_tokens,
                    "completion_tokens": total_completion_tokens,
                    "hit_iteration_limit": False,
                }

            messages.append(message)

            for tool_call in message.tool_calls:
                function_name = tool_call.function.name
                arguments = json.loads(tool_call.function.arguments)

                if verbose:
                    print(f"[{self.model}] tool_call: {function_name}({arguments})")

                result = self._call_tool_safely(function_name, arguments)
                tool_calls_made.append({"name": function_name, "arguments": arguments})

                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": tool_call.id,
                        "content": json.dumps(result, default=str),
                    }
                )

        return {
            "final_response": "(iteration limit reached without a final response)",
            "tool_calls": tool_calls_made,
            "iterations": MAX_ITERATIONS,
            "prompt_tokens": total_prompt_tokens,
            "completion_tokens": total_completion_tokens,
            "hit_iteration_limit": True,
        }