"""
Ponto de entrada simples para testar o agente com uma única query,
sem correr a bateria de testes completa.
"""
from agent.models import get_agent


def main():
    agent = get_agent("mini4")  # gpt-4.1-mini, o modelo escolhido

    query = "I want to buy a game for my nephew, at Store A, who is 5 years old. We loved Super Mario Odyssey, but I cannot buy a game from this family as he already has all Super Mario games."

    result = agent.run_with_trace(query, verbose=True)

    print()
    print("Query:", query)
    print()
    print("Tools called:")
    for tc in result["tool_calls"]:
        print(f"  - {tc['name']}({tc['arguments']})")
    print()
    print("Answer:", result["final_response"])


if __name__ == "__main__":
    main()