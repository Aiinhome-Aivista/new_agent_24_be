"""Factory for selecting the configured database provider."""
from typing import Optional, Type
from app.config.settings import Config
from app.services.db.base import BaseDBProvider
from app.services.db.default_provider import DefaultDBProvider
from app.services.db.aws_provider import AWSRDSDBProvider
from app.services.db.azure_provider import AzureDBProvider


class DBFactory:
    """Resolves a BaseDBProvider instance based on DB_PROVIDER."""

    _PROVIDERS: dict[str, Type[BaseDBProvider]] = {
        "DEFAULT": DefaultDBProvider,
        "AWS": AWSRDSDBProvider,
        "AZURE": AzureDBProvider,
    }

    @classmethod
    def register_provider(cls, name: str, provider_cls: Type[BaseDBProvider]) -> None:
        """Register an additional database provider strategy."""
        key = (name or "").strip().upper()
        if not key:
            raise ValueError("Provider name cannot be empty.")
        cls._PROVIDERS[key] = provider_cls

    @classmethod
    def get_provider(cls, provider_name: Optional[str] = None) -> BaseDBProvider:
        """Return an instantiated DB provider for provider_name or Config.DB_PROVIDER."""
        raw = provider_name if provider_name is not None else getattr(Config, "DB_PROVIDER", "DEFAULT")
        key = (raw or "DEFAULT").strip().upper()
        provider_cls = cls._PROVIDERS.get(key)
        if provider_cls is None:
            supported = ", ".join(sorted(cls._PROVIDERS))
            raise ValueError(f"Unsupported DB_PROVIDER '{key}'. Supported providers: {supported}")
        return provider_cls()
