"""
Ingestão dos dados de origem (dataset.json + Nintendo_Cooccurrence_Matrix.xlsx)
para as tabelas Postgres: products, product_store_sales, product_cooccurrence.
"""
import json
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).parent.parent))
from db.connection import get_connection

STORE_COLUMNS = ("Store A", "Store B", "Store C")


def load_products_from_json(json_path: str) -> list[dict]:
    """
    Achata o dataset.json (agrupado por categoria: Console/Games/Accessories)
    numa lista plana de produtos, cada um com os seus campos originais.
    """
    with open(json_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    products = []
    for _category_key, items in data.items():
        for item in items:
            products.append(item)
    return products


def insert_products_and_store_sales(conn, products: list[dict]) -> dict:
    """
    Insere cada produto em `products` e a respetiva quebra por loja em
    `product_store_sales`. Devolve um dict {nome_produto: product_id},
    necessário a seguir para mapear a matriz de co-ocorrência.
    """
    name_to_id = {}
    with conn.cursor() as cur:
        for p in products:
            cur.execute(
                """
                INSERT INTO products
                    (name, category, type, franchise, min_age, release_date, times_sold)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                RETURNING product_id
                """,
                (
                    p["name"],
                    p.get("category"),
                    p.get("type"),
                    p.get("franchise"),
                    p.get("min_age"),
                    p.get("release_date"),
                    p.get("times_sold", 0),
                ),
            )
            product_id = cur.fetchone()[0]
            name_to_id[p["name"]] = product_id

            for store in STORE_COLUMNS:
                if store in p:
                    cur.execute(
                        """
                        INSERT INTO product_store_sales (product_id, store, units_sold)
                        VALUES (%s, %s, %s)
                        """,
                        (product_id, store, p[store]),
                    )
    conn.commit()
    return name_to_id


def insert_cooccurrence_and_solo_sales(conn, matrix_path: str, name_to_id: dict) -> None:
    """
    Lê a matriz de co-ocorrência: a diagonal atualiza `solo_sales_count`
    em `products`; as células fora da diagonal (só o triângulo superior,
    para não duplicar (i,j)/(j,i)) tornam-se arestas em `product_cooccurrence`.
    """
    matrix = pd.read_excel(matrix_path, index_col=0)

    with conn.cursor() as cur:
        for product_name in matrix.index:
            product_id = name_to_id[product_name]
            solo_count = int(matrix.loc[product_name, product_name])
            cur.execute(
                "UPDATE products SET solo_sales_count = %s WHERE product_id = %s",
                (solo_count, product_id),
            )

        names = list(matrix.index)
        for i, name_a in enumerate(names):
            for name_b in names[i + 1:]:  # só o triângulo superior
                count = int(matrix.loc[name_a, name_b])
                if count <= 0:
                    continue

                id_a, id_b = name_to_id[name_a], name_to_id[name_b]
                # garantir a convenção product_a_id < product_b_id
                lo, hi = min(id_a, id_b), max(id_a, id_b)

                cur.execute(
                    """
                    INSERT INTO product_cooccurrence (product_a_id, product_b_id, co_occurrence_count)
                    VALUES (%s, %s, %s)
                    """,
                    (lo, hi, count),
                )
    conn.commit()


def run_ingestion(json_path: str, matrix_path: str) -> None:
    conn = get_connection()
    try:
        products = load_products_from_json(json_path)
        name_to_id = insert_products_and_store_sales(conn, products)
        insert_cooccurrence_and_solo_sales(conn, matrix_path, name_to_id)
        print(f"Ingeridos {len(products)} produtos.")
    finally:
        conn.close()


if __name__ == "__main__":
    run_ingestion(
        json_path=r"data\dataset.json",
        matrix_path=r"data\Nintendo_Cooccurrence_Matrix.xlsx",
    )
