"""Base interface and shared MySQL pool builder for dynamic DB providers."""
from abc import ABC, abstractmethod
from mysql.connector import pooling


class BaseDBProvider(ABC):
    """Strategy interface implemented by every database provider."""

    def _create_mysql_pool(
        self,
        *,
        provider_label: str,
        pool_name: str,
        host: str,
        port: int,
        database: str,
        user: str,
        password: str,
        pool_size: int,
        **extra_kwargs,
    ) -> pooling.MySQLConnectionPool:
        """Validate config, clamp pool size to MySQL Connector limits, and initialize pool."""
        clean_host = (host or "").strip()
        clean_db = (database or "").strip()
        clean_user = (user or "").strip()

        missing = [
            field
            for field, val in (("host", clean_host), ("database", clean_db), ("user", clean_user))
            if not val
        ]
        if missing:
            raise ValueError(
                f"[Database:{provider_label}] Missing required configuration: {', '.join(missing)}"
            )

        # mysql-connector caps pool_size at 32
        effective_pool_size = max(1, min(int(pool_size), 32))
        effective_port = int(port or 3306)

        print(
            f"[Database:{provider_label}] Connecting to MySQL at {clean_host}:{effective_port} "
            f"(DB: {clean_db}, User: {clean_user}, Pool Size: {effective_pool_size})..."
        )
        try:
            pool = pooling.MySQLConnectionPool(
                pool_name=pool_name,
                pool_size=effective_pool_size,
                pool_reset_session=True,
                host=clean_host,
                port=effective_port,
                database=clean_db,
                user=clean_user,
                password=password,
                autocommit=False,
                connection_timeout=15,
                **extra_kwargs,
            )
            print(
                f"[Database:{provider_label}] Connection successful: connected to {clean_db} "
                f"on {clean_host}:{effective_port}"
            )
            return pool
        except Exception as e:
            print(f"[Database:{provider_label}] Connection failed ({clean_host}:{effective_port}): {e}")
            raise

    @abstractmethod
    def init_pool(self) -> pooling.MySQLConnectionPool:
        """Initialize and return a MySQLConnectionPool for the target provider."""
