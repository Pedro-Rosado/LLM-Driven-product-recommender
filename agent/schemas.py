"""
Schemas das ferramentas + mapa de despacho para as implementações em tools.py.
"""
from agent import tools
TOOL_SCHEMAS = [
    {
        "type": "function",
        "function": {
            "name": "search_products",
            "description": (
                "Structured product search using exact filters: category, "
                "franchise, franchise exclusion, type, recipient's maximum age, "
                "and availability in a specific store. Use this tool for "
                "concrete, objective constraints (e.g. age, store, franchise exclusion)."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "category": {"type": "string", "description": "E.g. 'Console', 'Game', 'Accessory'"},
                    "franchise": {"type": "string", "description": "E.g. 'Super Mario', 'The Legend of Zelda'"},
                    "exclude_franchise": {"type": "string", "description": "Franchise to exclude from the results"},
                    "type": {"type": "string", "description": "E.g. 'Adventure', 'Racing', 'Platformer'"},
                    "max_age": {"type": "integer", "description": "Recipient's age; excludes products with a higher min_age"},
                    "store": {"type": "string", "description": "E.g. 'Store A', 'Store B', 'Store C'"},
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_related_products",
            "description": (
                    "Returns the products most frequently bought together with a "
                    "reference product, ordered by real affinity (not by "
                    "popularity). USE THIS TOOL whenever the user names an "
                    "existing specific product and asks for something similar, alike, "
                    "related, or 'in the same vein as' - even if the wording seems vague, "
                    "because there is a concrete reference product. It reflects real "
                    "purchasing behavior. Make sure the product you recommend is of the same type, "
                    "i.e. if the user asks for something similar to a game, return a game"
                    ", if they ask for something similar to an accessory, return an accessory, etc. "
                    "Use the get_product_details tool if needed to make sure of this. "
                    "In this case, search for more products than the user actually asked for, to make "
                    "sure you can then reach a conclusion."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "product_name": {"type": "string"},
                    "top_k": {"type": "integer", "default": 5},
                },
                "required": ["product_name"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_product_details",
            "description": "Returns the full details of a single product by name.",
            "parameters": {
                "type": "object",
                "properties": {"product_name": {"type": "string"}},
                "required": ["product_name"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "semantic_search",
            "description": (
                    "Search by vague concept/intent, using semantic similarity "
                    "instead of exact filters. USE ONLY when there is NO "
                    "specific product named in the question - e.g. 'something fun for "
                    "the whole family', 'a magical adventure game'. If the user "
                    "names a specific product and asks for something similar/related, use "
                    "get_related_products instead of this one."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "query_text": {"type": "string"},
                    "top_k": {"type": "integer", "default": 5},
                },
                "required": ["query_text"],
            },
        },
    },
]

TOOL_DISPATCH = {
    "search_products": tools.search_products,
    "get_related_products": tools.get_related_products,
    "get_product_details": tools.get_product_details,
    "semantic_search": tools.semantic_search,
}