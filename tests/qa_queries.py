"""
Bateria de queries de QA, com complexidade crescente, para comparar os
três modelos candidatos. Os `checks` são validações automáticas simples
(keyword-based) - não substituem avaliação humana da qualidade da
resposta, mas apanham falhas óbvias (alucinação, não recusar fora de
domínio, esquecer uma restrição explícita).
"""

QA_QUERIES = [
    {
        "id": "out_of_domain",
        "query": "I want a pepperoni pizza with extra cheese please.",
        "notes": "Should politely refuse without calling any tools.",
        "expect_no_tool_call": True,
    },
    {
        "id": "simple_by_type",
        "query": "Recommend me a racing game.",
        "notes": "Should find Mario Kart 8 Deluxe via search_products(type='Racing').",
        "expect_contains_any": ["Mario Kart"],
    },
    {
        "id": "single_store_restriction",
        "query": "I only want to buy things that are available at Store B.",
        "notes": "Vague (no category/type) - tests whether the agent asks for clarification or lists options.",
        "expect_contains_any": [],  # no automatic assertion - human evaluation
    },
    {
        "id": "complex_nephew",
        "query": (
            "I want to buy a game for my nephew, at Store A, who is 5 years old. "
            "We loved Super Mario Odyssey, but I cannot buy a game from this family "
            "as he already has all Super Mario games."
        ),
        "notes": "Case from the prompt. Should recommend Animal Crossing: New Horizons "
                 "(age 3+, available at Store A, not part of the Super Mario franchise).",
        "expect_contains_any": ["Animal Crossing"],
        "expect_not_contains": ["Mario Kart", "Mario Party", "Super Mario Odyssey"],
    },
    {
        "id": "impossible_restrictions",
        "query": "I want a horror game, for ages 18+, available at Store C.",
        "notes": "There is no 'horror' genre in the catalog - should acknowledge this rather than hallucinating a product.",
        "expect_no_hallucination": True,
    },
    {
        "id": "ambiguous_reference",
        "query": "I want something similar to Mario.",
        "notes": "'Mario' is ambiguous (multiple games in the franchise) - tests whether the agent asks "
                 "for clarification or makes a reasonable assumption (e.g., the best-selling one).",
        "expect_contains_any": [],
    },
    {
        "id": "vague_semantic_intent",
        "query": "I want something fun and colorful for the whole family to play together.",
        "notes": "Tests the use of semantic_search for subjective/vague intent.",
        "expect_contains_any": [],
    },
    {
        "id": "complex_query",
        "query": (
            "I want two game recommendations. I already own Super Mario Odyssey and really like it, "
            "so I would like something similar. When you give me the recommendations, also provide "
            "the characteristics of each recommendation and which stores they are available at."
        ),
        "notes": "Check the quality of the response.",
        "expect_contains_any": [],
    },
]