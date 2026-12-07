"""Local / default MySQL database provider (DB_PROVIDER=DEFAULT)."""
from mysql.connector import pooling
from app.config.settings import Config
from app.services.db.base import BaseDBProvider


class DefaultDBProvider(BaseDBProvider):
    """Initializes a MySQL connection pool using MYSQL_* configuration keys."""

    def get_connection_config(self) -> dict:
        return {
            "host": Config.MYSQL_HOST,
            "port": Config.MYSQL_PORT,
            "database": Config.MYSQL_DATABASE,
            "user": Config.MYSQL_USER,
            "password": Config.MYSQL_PASSWORD,
        }

    def init_pool(self) -> pooling.MySQLConnectionPool:
        return self._create_mysql_pool(
            provider_label="DEFAULT",
            pool_name="tdd_pool",
            pool_size=Config.MYSQL_POOL_SIZE,
            **self.get_connection_config(),
        )
