"""Storage facade routing file persistence through StorageFactory."""
from typing import Optional
from app.services.storage.factory import StorageFactory


def save_file(
    file_name: str,
    content_bytes: bytes,
    project_id: int,
    project_name: str = "project",
    provider: Optional[str] = None,
) -> str:
    """Save file bytes via AWS S3, Azure Blob Storage, or local disk based on CLOUD_PROVIDER."""
    storage_provider = StorageFactory.get_provider(provider)
    return storage_provider.save_file(file_name, content_bytes, project_id, project_name)
