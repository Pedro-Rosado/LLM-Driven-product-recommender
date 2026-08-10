"""
Implementação real das ferramentas que o agente pode chamar.
Cada função aqui corresponde a uma "tool" exposta ao LLM (ver schemas.py).
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
from db.connection import get_connection


def _resolve_product_id(cur, product_name: str) -> int | None:
    """
    Resolve um nome de produto (possivelmente impreciso/parcial, vindo do
    LLM) para um product_id. Tenta match exato primeiro, depois um
    match parcial case-insensitive (ILIKE) como fallback.
    """
    cur.execute("SELECT product_id FROM products WHERE name = %s", (product_name,))
    row = cur.fetchone()
    if row:
        return row[0]

    cur.execute("SELECT product_id FROM products WHERE name ILIKE %s", (f"%{product_name}%",))
    row = cur.fetchone()
    return row[0] if row else None


def search_products(
    category: str | None = None,
    franchise: str | None = None,
    exclude_franchise: str | None = None,
    type: str | None = None,
    max_age: int | None = None,
    store: str | None = None,
) -> list[dict]:
    """
    Pesquisa estruturada de produtos com filtros combináveis.

    max_age: idade do destinatário - devolve produtos com min_age <= max_age
             (ou sem min_age definido, ou seja, sem restrição de idade).
    store: só devolve produtos disponíveis nessa loja (units_sold IS NOT NULL).
    """
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            conditions = []
            params = []

            if category:
                conditions.append("p.category = %s")
                params.append(category)
            if franchise:
                conditions.append("p.franchise = %s")
                params.append(franchise)
            if exclude_franchise:
                conditions.append("(p.franchise IS NULL OR p.franchise != %s)")
                params.append(exclude_franchise)
            if type:
                conditions.append("p.type = %s")
                params.append(type)
            if max_age is not None:
                conditions.append("(p.min_age IS NULL OR p.min_age <= %s)")
                params.append(max_age)
            if store:
                conditions.append(
                    """
                    EXISTS (
                        SELECT 1 FROM product_store_sales s
                        WHERE s.product_id = p.product_id AND s.store = %s AND s.units_sold IS NOT NULL
                    )
                    """
                )
                params.append(store)

            where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""
            query = f"""
                SELECT p.product_id, p.name, p.category, p.type, p.franchise, p.min_age, p.times_sold
                FROM products p
                {where_clause}
                ORDER BY p.times_sold DESC
            """
            cur.execute(query, params)
            columns = [desc[0] for desc in cur.description]
            return [dict(zip(columns, row)) for row in cur.fetchall()]
    finally:
        conn.close()


def get_related_products(product_name: str, top_k: int = 5) -> list[dict]:
    """
    Devolve os top_k produtos mais frequentemente comprados junto com
    product_name, ordenados por affinity_score.
    """
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            product_id = _resolve_product_id(cur, product_name)
            if product_id is None:
                return []

            cur.execute(
                """
                SELECT
                    CASE WHEN c.product_a_id = %(pid)s THEN b.name ELSE a.name END AS related_name,
                    c.co_occurrence_count,
                    c.affinity_score
                FROM product_cooccurrence c
                JOIN products a ON a.product_id = c.product_a_id
                JOIN products b ON b.product_id = c.product_b_id
                WHERE c.product_a_id = %(pid)s OR c.product_b_id = %(pid)s
                ORDER BY c.affinity_score DESC
                LIMIT %(top_k)s
                """,
                {"pid": product_id, "top_k": top_k},
            )
            columns = [desc[0] for desc in cur.description]
            return [dict(zip(columns, row)) for row in cur.fetchall()]
    finally:
        conn.close()


def get_product_details(product_name: str) -> dict | None:
    """Detalhe completo de um único produto, incluindo as vendas por loja."""
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            product_id = _resolve_product_id(cur, product_name)
            if product_id is None:
                return None

            cur.execute(
                """
                SELECT product_id, name, category, type, franchise, min_age,
                       release_date, times_sold, solo_sales_count
                FROM products WHERE product_id = %s
                """,
                (product_id,),
            )
            columns = [desc[0] for desc in cur.description]
            details = dict(zip(columns, cur.fetchone()))

            cur.execute(
                "SELECT store, units_sold FROM product_store_sales WHERE product_id = %s",
                (product_id),
            )
            details["store_sales"] = {store: units for store, units in cur.fetchall()}

            return details
    finally:
        conn.close()


def semantic_search(query_text: str, top_k: int = 5) -> list[dict]:
    """
    Pesquisa por similaridade semântica (embedding da query vs. embedding
    de cada produto), usando o operador de distância de cosseno do pgvector.
    """
    from openai import OpenAI

    client = OpenAI()
    embedding = client.embeddings.create(
        model="text-embedding-3-small", input=[query_text]
    ).data[0].embedding
    embedding_literal = "[" + ",".join(str(x) for x in embedding) + "]"

    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT name, category, type, franchise, min_age,
                       1 - (embedding <=> %(emb)s::vector) AS similarity
                FROM products
                WHERE embedding IS NOT NULL
                ORDER BY embedding <=> %(emb)s::vector
                LIMIT %(top_k)s
                """,
                {"emb": embedding_literal, "top_k": top_k},
            )
            columns = [desc[0] for desc in cur.description]
            return [dict(zip(columns, row)) for row in cur.fetchall()]
    finally:
        conn.close()