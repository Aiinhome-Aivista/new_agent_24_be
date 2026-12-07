"""Factory for selecting the configured storage provider."""
from typing import Optional, Type
from app.config.settings import Config
from app.services.storage.base import BaseStorageProvider
from app.services.storage.local_storage import LocalStorageProvider
from app.services.storage.aws_storage import AWSStorageProvider
from app.services.storage.azure_storage import AzureStorageProvider


class StorageFactory:
    """Resolves a BaseStorageProvider instance based on CLOUD_PROVIDER."""

    _PROVIDERS: dict[str, Type[BaseStorageProvider]] = {
        "DEFAULT": LocalStorageProvider,
        "AWS": AWSStorageProvider,
        "AZURE": AzureStorageProvider,
    }

    @classmethod
    def register_provider(cls, name: str, provider_cls: Type[BaseStorageProvider]) -> None:
        """Register an additional storage provider strategy."""
        key = (name or "").strip().upper()
        if not key:
            raise ValueError("Provider name cannot be empty.")
        cls._PROVIDERS[key] = provider_cls

    @classmethod
    def get_provider(cls, provider_name: Optional[str] = None) -> BaseStorageProvider:
        """Return an instantiated storage provider for provider_name or Config.CLOUD_PROVIDER."""
        raw = provider_name if provider_name is not None else getattr(Config, "CLOUD_PROVIDER", "DEFAULT")
        key = (raw or "DEFAULT").strip().upper()
        provider_cls = cls._PROVIDERS.get(key)
        if provider_cls is None:
            supported = ", ".join(sorted(cls._PROVIDERS))
            raise ValueError(f"Unsupported CLOUD_PROVIDER '{key}'. Supported providers: {supported}")
        return provider_cls()
