"""
Corre a bateria de QA (tests/qa_queries.py) pelos 3 modelos candidatos,
e produz uma tabela de comparação: resposta, ferramentas chamadas,
iterações, tokens, custo estimado, e checks automáticos simples.
"""
import sys
import time
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).parent.parent))

from agent.models import get_all_agents
from tests.qa_queries import QA_QUERIES

# preço por 1M tokens (input, output) - Dados da Open AI
MODEL_PRICING = {
    "gpt-4.1-nano": (0.10, 0.40),
    "gpt-4.1-mini": (0.40, 1.60),
    "gpt-5-mini": (0.25, 2.00),
}


def estimate_cost(model: str, prompt_tokens: int, completion_tokens: int) -> float:
    input_price, output_price = MODEL_PRICING[model]
    return (prompt_tokens / 1_000_000 * input_price) + (completion_tokens / 1_000_000 * output_price)


def run_automated_checks(test_case: dict, result: dict) -> dict:
    """
    Validações automáticas simples (keyword-based). Não substituem
    avaliação humana da qualidade da resposta, mas apanham falhas óbvias.
    """
    response_text = (result["final_response"] or "").lower()
    tool_names = [tc["name"] for tc in result["tool_calls"]]
    checks = {}

    if test_case.get("expect_no_tool_call"):
        checks["no_tool_call"] = len(tool_names) == 0

    expect_contains_any = test_case.get("expect_contains_any")
    if expect_contains_any:
        checks["contains_expected"] = any(kw.lower() in response_text for kw in expect_contains_any)

    expect_not_contains = test_case.get("expect_not_contains")
    if expect_not_contains:
        checks["excludes_forbidden"] = not any(kw.lower() in response_text for kw in expect_not_contains)

    return checks


def run_comparison() -> pd.DataFrame:
    agents = get_all_agents()
    rows = []

    for test_case in QA_QUERIES:
        for model_key, agent in agents.items():
            start = time.time()
            result = agent.run_with_trace(test_case["query"], verbose=True)
            elapsed = time.time() - start

            checks = run_automated_checks(test_case, result)
            cost = estimate_cost(agent.model, result["prompt_tokens"], result["completion_tokens"])

            rows.append(
                {
                    "test_id": test_case["id"],
                    "model": agent.model,
                    "tool_calls": ", ".join(tc["name"] for tc in result["tool_calls"]) or "(nenhuma)",
                    "iterations": result["iterations"],
                    "prompt_tokens": result["prompt_tokens"],
                    "completion_tokens": result["completion_tokens"],
                    "cost_usd": round(cost, 5),
                    "elapsed_s": round(elapsed, 2),
                    "checks_passed": all(checks.values()) if checks else None,
                    "final_response": result["final_response"],
                }
            )

    return pd.DataFrame(rows)


if __name__ == "__main__":
    df = run_comparison()

    output_path = Path(__file__).parent / "comparison_results.xlsx"
    df.to_excel(output_path, index=False)
    print(f"\nResultados completos guardados em {output_path}\n")

    summary = df.groupby("model").agg(
        total_cost_usd=("cost_usd", "sum"),
        avg_elapsed_s=("elapsed_s", "mean"),
        avg_iterations=("iterations", "mean"),
        checks_passed=("checks_passed", lambda x: x.dropna().sum()),
        checks_total=("checks_passed", lambda x: x.notna().sum()),
    )
    pd.set_option("display.width", 200)
    print(summary)