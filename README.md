# Nintendo Switch Recommendation System

Agentic LLM based product recommendation system, built for Part 2 of the JTA The Data Scientists technical exercise. The system combines a relational and vector database with a tool using LLM agent to answer natural language product recommendation queries, grounded entirely in real data.

---

## Quick Start

> The database used during development is private and not included in this delivery. To run the project, you first need to create your own database and populate it using the scripts and source data provided here. This takes about 5 minutes.

1. Create a PostgreSQL database with the pgvector extension (a free tier on [Neon](https://neon.tech) works well and avoids local installation issues).
2. Copy `.env.example` to `.env` and fill in your own values:
   ```
   DATABASE_URL=postgresql://<user>:<password>@<host>/<database>?sslmode=require
   OPENAI_API_KEY=sk-...
   ```
3. Install dependencies:
   ```
   pip install -r requirements.txt
   ```
4. Apply the schema and run the ingestion pipeline, in order:
   ```
   psql $DATABASE_URL -f db/schema.sql
   python ingestion/load_data.py
   python ingestion/compute_affinity.py
   python ingestion/generate_embeddings.py
   ```
5. Test the agent with a single query:
   ```
   python main.py
   ```

> Note for corporate networks with SSL inspection (self signed certificates in the chain): if step 4 or 5 fails with a `CERTIFICATE_VERIFY_FAILED` error, run `pip install pip_system_certs` and try again. This is a local network workaround, not a project dependency, so it is not included in `requirements.txt`.

---

## Overview

The project takes two source files, `dataset.json` (product catalog with per store sales) and `Nintendo_Cooccurrence_Matrix.xlsx` (a co purchase matrix), and turns them into:

1. A structured, scalable database (PostgreSQL with the pgvector extension).
2. An LLM agent that can query that database through a defined set of tools and answer both simple and complex natural language requests.
3. A test suite comparing three candidate OpenAI models on cost, latency, and correctness.
4. A presentation notebook that documents the data, the agent behavior, the model comparison, and the limitations of the system.

---

## Architecture

A single PostgreSQL database was chosen over separate relational, graph, and vector stores. At the current scale (thousands of products, not billions of relations), a single database keeps the system simple to operate and explain, while still supporting all required access patterns:

- Structured filtering (SQL) for exact constraints like category, franchise, or store availability.
- Graph style traversal (self joins) for co purchase relationships.
- Semantic similarity search via the pgvector extension for vague, conceptual queries.

### Database schema

**`products`**
Stores product attributes: id, name, category, type, franchise, minimum age, release date, total units sold, a solo sales count (the diagonal of the original co-occurrence matrix), and an embedding vector (1536 dimensions, generated with `text-embedding-3-small`).

**`product_store_sales`**
A normalized table (product id, store, units sold) instead of one column per store. This keeps the schema stable if new stores are added later, and preserves the distinction between `NULL` (the store does not carry the product) and `0` (the store carries it but has not sold any yet).

**`product_cooccurrence`**
A sparse edge list (product a id, product b id, co-occurrence count, affinity score), storing only pairs that were actually purchased together at least once. This avoids the O(N squared) storage cost of a dense matrix as the catalog grows.

### Affinity metric (PMI)

Raw co-occurrence counts favor popular products regardless of real affinity. To correct for this, an affinity score is precomputed using Pointwise Mutual Information (PMI), which compares observed co-occurrence to what would be expected if the two products were statistically independent. Positive values indicate genuine affinity, values near zero indicate independence, and negative values indicate the products are purchased together less often than chance would predict.

> **Known limitation:** PMI is unstable for pairs with very few observations, a single coincidental co-purchase between two low volume products can produce an artificially high score. A minimum count threshold or a Bayesian shrinkage approach would mitigate this in production.

---

## The agent

The agent is implemented as an explicit loop over the OpenAI function calling API (no heavy agent framework), following a ReAct style pattern: at each step it decides whether to call a tool or return a final answer, for up to 6 iterations.

### Tools available to the agent

| Tool | Used for |
|---|---|
| `search_products` | Exact, objective filters: category, franchise, franchise exclusion, type, maximum recipient age, store availability |
| `get_related_products` | Recommendations based on a named reference product, using real co-purchase affinity (not just thematic similarity) |
| `get_product_details` | Full details of a single, specifically named product |
| `semantic_search` | Vague or conceptual requests with no product named, using embedding similarity |

### Grounding and guardrails

- The agent may only recommend products actually returned by its tools. It is instructed never to invent product names, prices, stock, or availability.
- Off topic queries (unrelated to Nintendo Switch products) are declined directly, without calling any tool.
- Tool call errors (for example, a model passing an invalid argument name) are caught and returned to the model as an error message, so it can retry with corrected arguments instead of crashing the whole run.
- Product name matching for the agent's tools uses a three tier fallback: exact match, then partial case-insensitive match, then a semantic embedding search (only accepted above a similarity threshold) for names the earlier tiers cannot resolve, such as ambiguous or misspelled product names.

---

## Model comparison

Three candidate models were tested on an identical battery of queries (from a simple pizza request that should be declined, to a multi constraint recommendation and an impossible request): `gpt-4.1-nano`, `gpt-4.1-mini`, and `gpt-5-mini`.

**Result:** `gpt-4.1-mini` was selected as the production model. It matched or exceeded `gpt-4.1-nano` on response quality, and matched `gpt-5-mini` on most queries except the most complex ones, at a fraction of the cost and latency. `gpt-5-mini` produced more detailed answers on complex queries but was substantially slower and, in some cases, made redundant or repeated tool calls before answering, occasionally reaching the iteration limit.

At production scale (millions of queries per month), the cost gap between `gpt-4.1-nano` and `gpt-4.1-mini` becomes more significant, and a model routing strategy (a cheap model handling simple queries, escalating to a stronger model for complex ones) is recommended as a next step rather than committing to a single fixed model.

---

## Project structure

```
project2/
├── db/
│   ├── schema.sql          # table definitions, indexes, pgvector extension
│   └── connection.py       # DATABASE_URL based connection helper (.env)
├── ingestion/
│   ├── load_data.py        # loads dataset.json and the co-occurrence matrix into Postgres
│   ├── compute_affinity.py # computes and stores the PMI affinity score
│   └── generate_embeddings.py  # generates and stores product embeddings
├── agent/
│   ├── tools.py            # real implementations of the four tools (SQL and embedding queries)
│   ├── schemas.py          # OpenAI function calling schemas and tool dispatch table
│   ├── core.py             # the agent loop (NintendoRecommendationAgent)
│   └── models.py           # the three candidate model configurations
├── tests/
│   ├── qa_queries.py       # the QA battery of test queries
│   └── compare_models.py   # runs the battery across all three models and reports cost, latency, and correctness
├── dataset.json
├── Nintendo_Cooccurrence_Matrix.xlsx
├── main.py                 # quick manual test: runs a single query through the agent
├── .env.example
├── requirements.txt
└── Presentation.ipynb       # data exploration, agent demo, model comparison, and write-up
```

---

## Setup (detailed)

1. Create a PostgreSQL database with the pgvector extension.
2. Create a `.env` file in the project root (see `.env.example`) with:
   ```
   DATABASE_URL=postgresql://<user>:<password>@<host>/<database>?sslmode=require
   OPENAI_API_KEY=sk-...
   ```
3. Install dependencies:
   ```
   pip install -r requirements.txt
   ```
4. Apply the schema:
   ```
   psql $DATABASE_URL -f db/schema.sql
   ```
5. Run the ingestion pipeline, in order:
   ```
   python ingestion/load_data.py
   python ingestion/compute_affinity.py
   python ingestion/generate_embeddings.py
   ```
6. Test the agent with a single query:
   ```
   python main.py
   ```
7. Run the QA battery (optional, uses your OpenAI budget):
   ```
   python tests/compare_models.py
   ```

---

## Known limitations

- No real time stock or price data, only historical aggregated sales.
- The co-occurrence matrix has no time decay, it treats a purchase from years ago the same as a recent one.
- PMI is unstable for rare product pairs (see above).
- Only one embedding model was tested (`text-embedding-3-small`); a larger model was not evaluated for potential precision gains.
- The QA battery has a small sample size (a handful of queries) and relies partly on human judgment, since keyword based automated checks can produce false positives (a correct answer mentioning an excluded product's name in context was once flagged as a failure).
- The agent's fixed iteration limit can be reached on queries that require detail on multiple products at once.

---

## Next steps

1. A larger, more adversarial test set, evaluated with an LLM judge rather than keyword matching alone.
2. An HNSW index on the embedding column once the catalog grows large enough to justify it (not needed at the current scale).
3. Real time sales integration with a timestamp column on the co-occurrence table, to support recency weighted recommendations.
4. A minimum count threshold or Bayesian shrinkage for the PMI score.
5. A model routing system that uses a cheaper model for simple queries and escalates to a stronger model for complex ones.

---

## What if: customer history

If individual customer purchase history became available, the problem shifts from item based recommendation ("what is bought together") to user based recommendation (predicting the next item from an individual's history). This would require a new purchase events table, a `get_customer_history` tool for the agent, and personal embeddings (a weighted average of a customer's purchased product embeddings, optionally weighted toward more recent purchases). New customers with no history would fall back to the current population level system, which remains useful as a cold start solution rather than becoming obsolete. Any system using individual purchase data would also need to be accompanied by explicit consent and data retention policies.
