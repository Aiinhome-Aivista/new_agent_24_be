"""Azure Database for MySQL provider (DB_PROVIDER=AZURE)."""
from mysql.connector import pooling
from app.config.settings import Config
from app.services.db.base import BaseDBProvider


class AzureDBProvider(BaseDBProvider):
    """Initializes a MySQL connection pool using AZURE_DB_* configuration keys."""

    def get_connection_config(self) -> dict:
        return {
            "host": Config.AZURE_DB_HOST,
            "port": Config.AZURE_DB_PORT,
            "database": Config.AZURE_DB_DATABASE,
            "user": Config.AZURE_DB_USER,
            "password": Config.AZURE_DB_PASSWORD,
        }

    def init_pool(self) -> pooling.MySQLConnectionPool:
        return self._create_mysql_pool(
            provider_label="AZURE_MYSQL",
            pool_name="tdd_azure_mysql_pool",
            pool_size=Config.AZURE_DB_POOL_SIZE,
            **self.get_connection_config(),
        )
