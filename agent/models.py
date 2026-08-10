"""
Os três candidatos a modelo para o agente, para comparação empírica antes de fixar um
definitivo.
"""
from agent.core import NintendoRecommendationAgent

CANDIDATE_MODELS = {
    "nano4": "gpt-4.1-nano",
    "mini4": "gpt-4.1-mini",
    "mini5": "gpt-5-mini",
}


def get_agent(model_key: str) -> NintendoRecommendationAgent:
    if model_key not in CANDIDATE_MODELS:
        raise ValueError(f"Modelo desconhecido: {model_key}. Opções: {list(CANDIDATE_MODELS)}")
    return NintendoRecommendationAgent(model=CANDIDATE_MODELS[model_key])


def get_all_agents() -> dict[str, NintendoRecommendationAgent]:
    return {key: get_agent(key) for key in CANDIDATE_MODELS}