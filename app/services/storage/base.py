"""Base interface and shared path helpers for dynamic storage providers."""
import os
from abc import ABC, abstractmethod


class BaseStorageProvider(ABC):
    """Strategy interface implemented by every storage provider."""

    @staticmethod
    def build_folder_name(project_id: int, project_name: str = "project") -> str:
        """Return a filesystem- and object-key-safe folder prefix for a project."""
        raw_name = project_name or "project"
        safe_project_name = (
            "".join(c if c.isalnum() or c in (" ", "_", "-") else "_" for c in raw_name)
            .strip()
            .replace(" ", "_")
            or "project"
        )
        return f"project_{project_id}_{safe_project_name}"

    @staticmethod
    def sanitize_file_name(file_name: str) -> str:
        """Strip directory components so uploads cannot traverse outside the project folder."""
        normalized = (file_name or "").replace("\\", "/").strip()
        return os.path.basename(normalized) or "upload.bin"

    @abstractmethod
    def save_file(
        self,
        file_name: str,
        content_bytes: bytes,
        project_id: int,
        project_name: str = "project",
    ) -> str:
        """Persist file bytes and return a storage path or URI."""
