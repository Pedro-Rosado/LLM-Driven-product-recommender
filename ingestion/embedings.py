"""
Gera um embedding textual para cada produto e guarda-o na coluna
`embedding` da tabela `products` (pgvector).
"""
import sys
from pathlib import Path

from openai import OpenAI

sys.path.insert(0, str(Path(__file__).parent.parent))
from db.connection import get_connection

EMBEDDING_MODEL = "text-embedding-3-small"  # 1536 dimensões, compatível com o schema criado


def build_product_description(product: dict) -> str:
    """
    Constrói uma descrição textual do produto, combinando os
    campos estruturados. É este texto que é convertido em
    embedding, para que pesquisas vagas em
    linguagem natural ("algo de aventura para crianças pequenas")
    consigam aproximar-se semanticamente dos conceitos certos.
    """
    parts = [product["name"], product["category"]]

    if product.get("type"):
        parts.append(product["type"])
    if product.get("franchise"):
        parts.append(f"franchise {product['franchise']}")
    if product.get("min_age") is not None:
        parts.append(f"recommended for ages {product['min_age']}+")
    if product.get("release_date"):
        parts.append(f"released {product['release_date']}")

    return " - ".join(parts)


def fetch_products_needing_embedding(conn) -> list[dict]:
    """
    Só produtos sem embedding ainda (permite correr o script várias vezes
    sem reprocessar tudo, e suporta adicionar produtos novos mais tarde
    sem reprocessar os já existentes).
    """
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT product_id, name, category, type, franchise, min_age, release_date
            FROM products
            WHERE embedding IS NULL
            """
        )
        columns = [desc[0] for desc in cur.description]
        rows = cur.fetchall()
    return [dict(zip(columns, row)) for row in rows]


def generate_embeddings(client: OpenAI, descriptions: list[str]) -> list[list[float]]:
    """
    Uma única chamada à API para todas as descrições de uma vez
    (a API de embeddings aceita uma lista em `input`) - mais barato e
    mais rápido do que uma chamada por produto.
    """
    response = client.embeddings.create(model=EMBEDDING_MODEL, input=descriptions)
    return [item.embedding for item in response.data]


def update_product_embeddings(conn, product_ids: list[int], embeddings: list[list[float]]) -> None:
    with conn.cursor() as cur:
        for product_id, embedding in zip(product_ids, embeddings):
            
            embedding_literal = "[" + ",".join(str(x) for x in embedding) + "]"
            cur.execute(
                "UPDATE products SET embedding = %s::vector WHERE product_id = %s",
                (embedding_literal, product_id),
            )
    conn.commit()


def run(conn=None) -> None:
    client = OpenAI()  # lê OPENAI_API_KEY do ambiente automaticamente
    conn = conn or get_connection()

    try:
        products = fetch_products_needing_embedding(conn)
        if not products:
            print("Nenhum produto por processar (todos já têm embedding).")
            return

        descriptions = [build_product_description(p) for p in products]
        product_ids = [p["product_id"] for p in products]

        embeddings = generate_embeddings(client, descriptions)
        update_product_embeddings(conn, product_ids, embeddings)

        print(f"Embeddings gerados para {len(products)} produtos.")
    finally:
        conn.close()


if __name__ == "__main__":
    run()