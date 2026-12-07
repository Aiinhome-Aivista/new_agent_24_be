"""Database migration runner — applies 001_schema.sql and 002_seed.sql."""
import sys
from pathlib import Path
import mysql.connector

# Ensure backend root is in sys.path
backend_dir = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(backend_dir))

from app.config import Config
from app.services.db.factory import DBFactory


def run_sql_file(conn, file_path: Path):
    print(f"Executing {file_path.name}...")
    with open(file_path, "r", encoding="utf-8") as f:
        sql_content = f.read()

    cursor = conn.cursor()
    statement_count = 0
    for result in cursor.execute(sql_content, multi=True):
        statement_count += 1
        if result.with_rows:
            result.fetchall()
    conn.commit()
    cursor.close()
    print(f"Successfully applied {file_path.name} ({statement_count} statements).")


def main():
    provider = DBFactory.get_provider()
    if hasattr(provider, "get_connection_config"):
        conn_cfg = provider.get_connection_config()
        print(
            f"Connecting to MySQL ({Config.DB_PROVIDER}) at {conn_cfg['host']}:{conn_cfg['port']} "
            f"(DB: {conn_cfg['database']}, User: {conn_cfg['user']})..."
        )
        conn = mysql.connector.connect(**conn_cfg, autocommit=False)
    else:
        pool = provider.init_pool()
        conn = pool.get_connection()

    migrations_dir = Path(__file__).resolve().parent
    schema_file = migrations_dir / "001_schema.sql"
    seed_file = migrations_dir / "002_seed.sql"

    run_sql_file(conn, schema_file)
    run_sql_file(conn, seed_file)

    conn.close()
    print("Database schema and seed data loaded successfully!")


if __name__ == "__main__":
    main()
