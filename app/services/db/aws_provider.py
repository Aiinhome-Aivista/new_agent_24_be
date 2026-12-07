"""AWS RDS MySQL database provider (DB_PROVIDER=AWS)."""
from mysql.connector import pooling
from app.config.settings import Config
from app.services.db.base import BaseDBProvider


class AWSRDSDBProvider(BaseDBProvider):
    """Initializes a MySQL connection pool using AWS_RDS_* configuration keys."""

    def get_connection_config(self) -> dict:
        return {
            "host": Config.AWS_RDS_HOST,
            "port": Config.AWS_RDS_PORT,
            "database": Config.AWS_RDS_DATABASE,
            "user": Config.AWS_RDS_USER,
            "password": Config.AWS_RDS_PASSWORD,
        }

    def init_pool(self) -> pooling.MySQLConnectionPool:
        return self._create_mysql_pool(
            provider_label="AWS_RDS",
            pool_name="tdd_aws_rds_pool",
            pool_size=Config.AWS_RDS_POOL_SIZE,
            **self.get_connection_config(),
        )
