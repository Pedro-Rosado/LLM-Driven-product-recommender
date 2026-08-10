-- =====================================================================
-- Esquema da base de dados de produtos Nintendo Switch + recomendações
-- =====================================================================

CREATE EXTENSION IF NOT EXISTS vector;

-- ---------------------------------------------------------------------
-- products: atributos de cada produto (consola, jogo, acessório)
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS products (
    product_id      SERIAL PRIMARY KEY,
    name             TEXT NOT NULL UNIQUE,
    category         TEXT NOT NULL,           -- 'Console', 'Game', 'Accessory'
    type             TEXT,                     -- 'Adventure', 'Racing', 'Controller', ...
    franchise        TEXT,                     -- NULL para acessórios/consola
    min_age          INTEGER,                  -- NULL quando não aplicável
    release_date     DATE,                     -- NULL quando desconhecida
    times_sold       INTEGER NOT NULL DEFAULT 0,
    solo_sales_count INTEGER NOT NULL DEFAULT 0,  -- vendas "sozinho" (diagonal da matriz original)
    embedding        vector(1536)              -- embedding textual, para pesquisa semântica
);

-- ---------------------------------------------------------------------
-- product_store_sales: quebra de vendas por loja (normalizado, não em colunas)
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS product_store_sales (
    product_id  INTEGER NOT NULL REFERENCES products(product_id) ON DELETE CASCADE,
    store       TEXT NOT NULL,
    units_sold  INTEGER,   -- NULL = loja não vende este produto; 0 = vendeu zero unidades
    PRIMARY KEY (product_id, store)
);

-- ---------------------------------------------------------------------
-- product_cooccurrence: arestas esparsas do grafo de co-compra
-- convenção: product_a_id < product_b_id (evita duplicar (i,j) e (j,i))
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS product_cooccurrence (
    product_a_id         INTEGER NOT NULL REFERENCES products(product_id) ON DELETE CASCADE,
    product_b_id         INTEGER NOT NULL REFERENCES products(product_id) ON DELETE CASCADE,
    co_occurrence_count  INTEGER NOT NULL,
    affinity_score       DOUBLE PRECISION,     -- PMI/lift, calculado em batch (próximo passo)
    PRIMARY KEY (product_a_id, product_b_id),
    CHECK (product_a_id < product_b_id)
);

-- ---------------------------------------------------------------------
-- Índices para os padrões de acesso esperados do agente
-- ---------------------------------------------------------------------
-- CREATE INDEX IF NOT EXISTS idx_products_category   ON products(category);
-- CREATE INDEX IF NOT EXISTS idx_products_franchise   ON products(franchise);
-- CREATE INDEX IF NOT EXISTS idx_products_min_age     ON products(min_age);

-- CREATE INDEX IF NOT EXISTS idx_cooc_product_a ON product_cooccurrence(product_a_id);
-- CREATE INDEX IF NOT EXISTS idx_cooc_product_b ON product_cooccurrence(product_b_id);

-- Índice vetorial: com poucos produtos, uma pesquisa exaustiva já é
-- instantânea; o índice HNSW só compensa a partir de dezenas de milhares
-- de vetores. Fica aqui comentado como demonstração de como escalaria:
-- CREATE INDEX idx_products_embedding ON products
--     USING hnsw (embedding vector_cosine_ops);