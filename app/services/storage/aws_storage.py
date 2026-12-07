"""AWS S3 storage provider (CLOUD_PROVIDER=AWS)."""
from app.config.settings import Config
from app.services.storage.base import BaseStorageProvider

try:
    import boto3
except ImportError:  # pragma: no cover - optional dependency unless CLOUD_PROVIDER=AWS
    boto3 = None


class AWSStorageProvider(BaseStorageProvider):
    """Persists uploaded files to an Amazon S3 bucket via boto3."""

    def save_file(
        self,
        file_name: str,
        content_bytes: bytes,
        project_id: int,
        project_name: str = "project",
    ) -> str:
        if boto3 is None:
            raise RuntimeError(
                "boto3 is required when CLOUD_PROVIDER=AWS. Install it with: pip install boto3"
            )

        bucket_name = (getattr(Config, "AWS_S3_BUCKET_NAME", "") or "").strip()
        if not bucket_name:
            raise ValueError("AWS_S3_BUCKET_NAME is required when CLOUD_PROVIDER=AWS.")

        client_kwargs = {
            "region_name": (getattr(Config, "AWS_DEFAULT_REGION", "") or "us-east-1").strip(),
        }
        access_key = (getattr(Config, "AWS_ACCESS_KEY_ID", "") or "").strip()
        secret_key = (getattr(Config, "AWS_SECRET_ACCESS_KEY", "") or "").strip()
        if access_key and secret_key:
            client_kwargs["aws_access_key_id"] = access_key
            client_kwargs["aws_secret_access_key"] = secret_key

        s3_client = boto3.client("s3", **client_kwargs)

        folder_name = self.build_folder_name(project_id, project_name)
        safe_name = self.sanitize_file_name(file_name)
        base_folder = (getattr(Config, "AWS_S3_BASE_FOLDER", "") or "").strip().strip("/")
        agent_folder = (getattr(Config, "AWS_S3_AGENT_FOLDER", "") or "").strip().strip("/")

        key_parts = [part for part in (base_folder, agent_folder, folder_name, safe_name) if part]
        s3_key = "/".join(key_parts)

        try:
            s3_client.put_object(
                Bucket=bucket_name,
                Key=s3_key,
                Body=content_bytes,
            )
            return f"s3://{bucket_name}/{s3_key}"
        except Exception as e:
            print(f"[Storage:AWS] Failed to upload to S3: {e}")
            raise
