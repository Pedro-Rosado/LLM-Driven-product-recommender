"""
Ligação à base de dados Postgres (Neon), lida a partir da variável de
ambiente DATABASE_URL - carregada automaticamente de um ficheiro .env
na raiz do projeto (nunca escrita diretamente no código).

Criar um ficheiro .env na raiz do projeto com:
    DATABASE_URL=postgresql://<user>:<password>@<host>.neon.tech/<database>?sslmode=require
    OPENAI_API_KEY=sk-...
"""
import os

import psycopg2
from dotenv import load_dotenv

load_dotenv()


def get_connection():
    database_url = os.environ.get("DATABASE_URL")
    if not database_url:
        raise RuntimeError(
            "Variável de ambiente DATABASE_URL não definida. "
            "Cria um ficheiro .env na raiz do projeto com essa variável."
        )
    return psycopg2.connect(database_url)