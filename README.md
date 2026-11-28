# Nintendo Switch Recommendation System
 
An agentic, LLM-based product recommender for a Nintendo Switch catalog. It combines a relational and vector database with a tool-using LLM agent to answer natural-language recommendation queries, grounded entirely in real sales and co-purchase data.
 
I built it as a personal project to explore how far a single PostgreSQL database (with pgvector) can go as the backbone of a recommendation agent: exact SQL filters, graph-style co-purchase signals, and semantic search, all behind one natural-language interface.
 
---
 
## Getting started
 
> The database I used during development is private and is not part of this repository. To run the project, create your own database and populate it with the scripts and source data included here. It takes about 5 minutes.
 
1. Create a PostgreSQL database with the pgvector extension (the free tier on [Neon](https://neon.tech) works well and avoids local installation issues).
2. Create a `.env` file in the project root with your own values:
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
6. Run the QA battery across the candidate models (optional, uses your OpenAI budget):
```
python tests/compare_models.py
```
 
> **Corporate networks with SSL inspection** (self-signed certificates in the chain): if step 4 or 5 fails with a `CERTIFICATE_VERIFY_FAILED` error, run `pip install pip_system_certs` and try again. This is a local network workaround, not a project dependency, so it is not included in `requirements.txt`.
 
---
 
## Overview
 
The project starts from two source files, `dataset.json` (product catalog with per-store sales) and `Nintendo_Cooccurrence_Matrix.xlsx` (a co-purchase matrix), and turns them into:
 
1. A structured, scalable database (PostgreSQL with the pgvector extension).
2. An LLM agent that queries that database through a defined set of tools and answers both simple and complex natural-language requests.
3. A test suite comparing three OpenAI models on cost, latency, and correctness.
4. A notebook that walks through the data, the agent's behavior, the model comparison, and the limitations of the system.
---
 
## Architecture
 
I chose a single PostgreSQL database over separate relational, graph, and vector stores. At this scale (thousands of products, not billions of relations), one database keeps the system simple to operate and explain, while still supporting every access pattern the agent needs:
 
- **Structured filtering (SQL)** for exact constraints such as category, franchise, or store availability.
- **Graph-style traversal (self-joins)** for co-purchase relationships.
- **Semantic similarity search (pgvector)** for vague, conceptual queries.
### Database schema
 
**`products`**
Product attributes: id, name, category, type, franchise, minimum age, release date, total units sold, a solo sales count (the diagonal of the original co-occurrence matrix), and an embedding vector (1536 dimensions, generated with `text-embedding-3-small`).
 
**`product_store_sales`**
A normalized table (product id, store, units sold) instead of one column per store. This keeps the schema stable if new stores are added, and preserves the distinction between `NULL` (the store does not carry the product) and `0` (the store carries it but has not sold any yet).
 
**`product_cooccurrence`**
A sparse edge list (product a id, product b id, co-occurrence count, affinity score) that stores only pairs actually purchased together at least once. This avoids the O(N²) storage cost of a dense matrix as the catalog grows.
 
### Affinity metric (PMI)
 
Raw co-occurrence counts favor popular products regardless of real affinity. To correct for this, an affinity score is precomputed using Pointwise Mutual Information (PMI), which compares the observed co-occurrence with what would be expected if the two products were statistically independent. Positive values indicate genuine affinity, values near zero indicate independence, and negative values indicate the products are bought together less often than chance would predict.
 
> **Known limitation:** PMI is unstable for pairs with very few observations; a single coincidental co-purchase between two low-volume products can produce an artificially high score. A minimum count threshold or Bayesian shrinkage would mitigate this in production.
 
---
 
## The agent
 
The agent is an explicit loop over the OpenAI function-calling API (no heavy agent framework), following a ReAct-style pattern: at each step it decides whether to call a tool or return a final answer, for up to 6 iterations.
 
### Tools available to the agent
 
| Tool | Used for |
|---|---|
| `search_products` | Exact, objective filters: category, franchise, type, minimum age, store availability |
| `get_related_products` | Recommendations based on a named reference product, using real co-purchase affinity |
| `get_product_details` | Full details of a single, specifically named product |
| `semantic_search` | Vague or conceptual requests with no product named, using embedding similarity |
 
### Grounding and guardrails
 
- The agent may only recommend products actually returned by its tools. It is instructed never to invent product names, prices, stock, or availability.
- Off-topic queries (unrelated to Nintendo Switch products) are declined directly, without calling any tool.
- Tool-call errors (for example, the model passing an invalid argument name) are caught and returned to the model as an error message, so it can retry with corrected arguments instead of crashing the whole run.
- Product name matching uses a two-tier fallback: an exact match first, then a partial, case-insensitive match.
---
 
## Model comparison
 
Three models were benchmarked on the same battery of queries, ranging from an off-topic request (a pizza order) that should be declined, to a multi-constraint recommendation and an impossible request: `gpt-4.1-nano`, `gpt-4.1-mini`, and `gpt-5-mini`.
 
**Result:** `gpt-4.1-mini` is the default model. It matched or beat `gpt-4.1-nano` on answer quality, and matched `gpt-5-mini` on most queries except the most complex ones, at a fraction of the cost and latency. `gpt-5-mini` gave more detailed answers on complex queries but was substantially slower.
 
At larger scale (millions of queries per month), the cost gap between `gpt-4.1-nano` and `gpt-4.1-mini` becomes significant. A model-routing strategy, where a cheap model handles simple queries and escalates to a stronger model for complex ones, is a natural next step rather than committing to a single fixed model.
 
---
 
## Project structure
 
```
nintendo-switch-recommender/
├── db/
│   ├── schema.sql              # table definitions, indexes, pgvector extension
│   └── connection.py           # DATABASE_URL-based connection helper (.env)
├── data/
│   ├── dataset.json
│   └── Nintendo_Cooccurrence_Matrix.xlsx
├── ingestion/
│   ├── load_data.py            # loads dataset.json and the co-occurrence matrix into Postgres
│   ├── compute_affinity.py     # computes and stores the PMI affinity score
│   └── generate_embeddings.py  # generates and stores product embeddings
├── agent/
│   ├── tools.py                # implementations of the four tools (SQL and embedding queries)
│   ├── schemas.py              # OpenAI function-calling schemas and tool dispatch table
│   ├── core.py                 # the agent loop (NintendoRecommendationAgent)
│   └── models.py               # the three candidate model configurations
├── tests/
│   ├── qa_queries.py           # the QA battery of test queries
│   └── compare_models.py       # runs the battery across all three models and reports cost, latency, and correctness
├── presentation/
│   ├── Presentation.html
│   └── Presentation.ipynb      # data exploration, agent demo, model comparison, and write-up
├── main.py                     # quick manual test: runs a single query through the agent
└── requirements.txt
```
 
---
 
## Known limitations
 
- No time-level sales history, only aggregated sales.
- The co-occurrence matrix has no time decay: a purchase from years ago counts the same as a recent one.
- PMI is unstable for rare product pairs.
- Only one embedding model was tested (`text-embedding-3-small`); a larger model was not evaluated for potential precision gains.
- The QA battery is small (8 queries) and relies partly on human judgment.
- The agent's fixed iteration limit can be reached on queries that need details on several products at once.
---
 
## Next steps
 
1. A larger, more adversarial test set, evaluated with an LLM judge.
2. An HNSW index on the embedding column once the catalog grows large enough to justify it.
3. Real-time sales integration, with a timestamp column on the co-occurrence table to support recency-weighted recommendations.
4. A minimum count threshold or Bayesian shrinkage for the PMI score.
5. Model routing: a cheaper model for simple queries, escalating to a stronger one for complex queries.
---
 
## Extending to customer-level history
 
With individual customer purchase history, the problem shifts from item-based recommendation ("what is bought together") to user-based recommendation (predicting the next item from an individual's history). This would require a new purchase events table, a `get_customer_history` tool for the agent, and personal embeddings (a weighted average of the embeddings of a customer's purchased products, optionally weighted toward recent purchases). New customers with no history would fall back to the current population-level system, which would remain useful as a cold-start solution rather than becoming obsolete. Any system using individual purchase data would also need explicit consent and data retention policies.