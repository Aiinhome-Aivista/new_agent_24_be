"""Azure Blob Storage provider (CLOUD_PROVIDER=AZURE)."""
from app.config.settings import Config
from app.services.storage.base import BaseStorageProvider

try:
    from azure.storage.blob import BlobServiceClient
except ImportError:  # pragma: no cover - optional dependency unless CLOUD_PROVIDER=AZURE
    BlobServiceClient = None


class AzureStorageProvider(BaseStorageProvider):
    """Persists uploaded files to an Azure Blob Storage container."""

    def save_file(
        self,
        file_name: str,
        content_bytes: bytes,
        project_id: int,
        project_name: str = "project",
    ) -> str:
        if BlobServiceClient is None:
            raise RuntimeError(
                "azure-storage-blob is required when CLOUD_PROVIDER=AZURE. "
                "Install it with: pip install azure-storage-blob"
            )

        conn_str = (getattr(Config, "AZURE_STORAGE_CONNECTION_STRING", "") or "").strip()
        container_name = (getattr(Config, "AZURE_CONTAINER_NAME", "") or "").strip()
        if not conn_str:
            raise ValueError(
                "AZURE_STORAGE_CONNECTION_STRING is required when CLOUD_PROVIDER=AZURE."
            )
        if not container_name:
            raise ValueError(
                "AZURE_CONTAINER_NAME is required when CLOUD_PROVIDER=AZURE."
            )

        folder_name = self.build_folder_name(project_id, project_name)
        safe_name = self.sanitize_file_name(file_name)
        blob_name = f"{folder_name}/{safe_name}"

        try:
            blob_service_client = BlobServiceClient.from_connection_string(conn_str)
            blob_client = blob_service_client.get_blob_client(
                container=container_name,
                blob=blob_name,
            )
            blob_client.upload_blob(content_bytes, overwrite=True)
            return f"azure://{container_name}/{blob_name}"
        except Exception as e:
            print(f"[Storage:Azure] Failed to upload blob: {e}")
            raise
