"""Local filesystem storage provider (CLOUD_PROVIDER=DEFAULT)."""
import os
from app.config.settings import Config
from app.services.storage.base import BaseStorageProvider


class LocalStorageProvider(BaseStorageProvider):
    """Persists uploaded files to the configured local UPLOAD_PATH directory."""

    def save_file(
        self,
        file_name: str,
        content_bytes: bytes,
        project_id: int,
        project_name: str = "project",
    ) -> str:
        upload_root = (getattr(Config, "UPLOAD_PATH", "") or "data/uploads").strip()
        folder_name = self.build_folder_name(project_id, project_name)
        safe_name = self.sanitize_file_name(file_name)

        local_dir = os.path.join(upload_root, folder_name)
        os.makedirs(local_dir, exist_ok=True)

        file_path = os.path.join(local_dir, safe_name)
        with open(file_path, "wb") as f:
            f.write(content_bytes)

        return file_path
