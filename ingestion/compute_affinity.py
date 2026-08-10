"""
Calcula o affinity_score (PMI - Pointwise Mutual Information) para cada
aresta de product_cooccurrence, e escreve o resultado de volta na tabela.

Corre-se como um job batch (offline), não em tempo real por query do agente,
porque precisa de conhecer o total de transações para normalizar - um valor
que só faz sentido recalcular periodicamente, não a cada pedido do utilizador.

PMI(i,j) = log( P(i,j) / (P(i) * P(j)) )
onde:
    P(i,j) = co_occurrence_count(i,j) / total_transacoes
    P(i)   = times_sold(i) / total_transacoes  (proxy: quantas vezes o produto aparece numa transação)

Isto penaliza pares que só co-ocorrem muito porque ambos são, isoladamente,
muito vendidos (ex: qualquer coisa + Animal Crossing), e destaca pares que
se compram juntos mais do que seria de esperar ao acaso.
"""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
from db.connection import get_connection


def compute_affinity_scores(conn) -> None:
    with conn.cursor() as cur:
        # total_transacoes: aproximamos pelo total de vendas de todos os
        # produtos, como proxy da "dimensão do universo" de compras.
        # Numa base de dados real de produção, isto viria de uma contagem
        # real de transações/carrinhos, não de uma soma de times_sold.
        cur.execute("SELECT SUM(times_sold) FROM products")
        total_transactions = cur.fetchone()[0]

        cur.execute("SELECT product_id, times_sold FROM products")
        times_sold_by_id = dict(cur.fetchall())

        cur.execute(
            "SELECT product_a_id, product_b_id, co_occurrence_count FROM product_cooccurrence"
        )
        edges = cur.fetchall()

        for product_a_id, product_b_id, co_occurrence_count in edges:
            p_ij = co_occurrence_count / total_transactions
            p_i = times_sold_by_id[product_a_id] / total_transactions
            p_j = times_sold_by_id[product_b_id] / total_transactions

            pmi = math.log(p_ij / (p_i * p_j))

            cur.execute(
                f"""
                UPDATE product_cooccurrence
                SET affinity_score = {pmi}
                WHERE product_a_id = {product_a_id} AND product_b_id = {product_b_id}
                """
            )
    conn.commit()


if __name__ == "__main__":
    conn = get_connection()
    try:
        compute_affinity_scores(conn)
        print("affinity_score calculado para todas as arestas.")
    finally:
        conn.close()
