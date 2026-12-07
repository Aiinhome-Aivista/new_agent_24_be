"""Unit and integration tests for Dynamic Storage & Database Providers."""
import json
import os
import subprocess
import sys
from pathlib import Path
from unittest.mock import MagicMock
import pytest

from app.config import Config
from app.extensions import db as db_ext
from app.services.storage_service import save_file
from app.services.storage import (
    BaseStorageProvider,
    StorageFactory,
    LocalStorageProvider,
    AWSStorageProvider,
    AzureStorageProvider,
)
from app.services.storage import aws_storage as aws_storage_mod
from app.services.storage import azure_storage as azure_storage_mod
from app.services.db import (
    BaseDBProvider,
    DBFactory,
    DefaultDBProvider,
    AWSRDSDBProvider,
    AzureDBProvider,
)
from app.services.db import base as db_base_mod


@pytest.fixture(autouse=True)
def restore_db_pool_state():
    """Preserve the real MySQL pool state across tests that swap DB_PROVIDER or mock pools."""
    prev_pool = db_ext._pool
    prev_provider = db_ext._pool_provider
    yield
    db_ext._pool = prev_pool
    db_ext._pool_provider = prev_provider


# ---------------------------------------------------------------------------
# Storage Factory & Providers
# ---------------------------------------------------------------------------

def test_storage_factory_resolution(monkeypatch):
    monkeypatch.setattr(Config, "CLOUD_PROVIDER", "DEFAULT")
    assert isinstance(StorageFactory.get_provider(), LocalStorageProvider)
    assert isinstance(StorageFactory.get_provider("aws"), AWSStorageProvider)
    assert isinstance(StorageFactory.get_provider("  AzUrE "), AzureStorageProvider)
    assert isinstance(StorageFactory.get_provider(""), LocalStorageProvider)

    with pytest.raises(ValueError, match="Unsupported CLOUD_PROVIDER"):
        StorageFactory.get_provider("GCP_UNKNOWN")


def test_storage_factory_custom_registration():
    class CustomStorage(BaseStorageProvider):
        def save_file(self, file_name, content_bytes, project_id, project_name="project"):
            return f"custom://{project_id}/{file_name}"

    try:
        StorageFactory.register_provider("CUSTOM", CustomStorage)
        provider = StorageFactory.get_provider("custom")
        assert isinstance(provider, CustomStorage)
        assert save_file("notes.txt", b"hi", 5, provider="CUSTOM") == "custom://5/notes.txt"
    finally:
        StorageFactory._PROVIDERS.pop("CUSTOM", None)


def test_local_storage_save_and_path_sanitization(tmp_path, monkeypatch):
    monkeypatch.setattr(Config, "CLOUD_PROVIDER", "DEFAULT")
    monkeypatch.setattr(Config, "UPLOAD_PATH", str(tmp_path))

    uri = save_file(
        file_name="../../nested/dir/spec.json",
        content_bytes=b'{"openapi":"3.0.0"}',
        project_id=42,
        project_name="Demo Project!",
    )

    expected_dir = tmp_path / "project_42_Demo_Project_"
    expected_file = expected_dir / "spec.json"
    assert uri == str(expected_file)
    assert expected_file.read_bytes() == b'{"openapi":"3.0.0"}'


def test_aws_storage_save_file(monkeypatch):
    monkeypatch.setattr(Config, "CLOUD_PROVIDER", "AWS")
    monkeypatch.setattr(Config, "AWS_S3_BUCKET_NAME", "my-test-bucket")
    monkeypatch.setattr(Config, "AWS_S3_BASE_FOLDER", "/Agents_Doc/")
    monkeypatch.setattr(Config, "AWS_S3_AGENT_FOLDER", "Agent_24")
    monkeypatch.setattr(Config, "AWS_DEFAULT_REGION", "us-west-2")
    monkeypatch.setattr(Config, "AWS_ACCESS_KEY_ID", "AKIAEXAMPLE")
    monkeypatch.setattr(Config, "AWS_SECRET_ACCESS_KEY", "secret-key")

    mock_s3 = MagicMock()
    mock_boto3 = MagicMock()
    mock_boto3.client.return_value = mock_s3
    monkeypatch.setattr(aws_storage_mod, "boto3", mock_boto3)

    uri = save_file("contract.json", b"payload", 7, "Order Service")

    assert uri == "s3://my-test-bucket/Agents_Doc/Agent_24/project_7_Order_Service/contract.json"
    mock_boto3.client.assert_called_once_with(
        "s3",
        region_name="us-west-2",
        aws_access_key_id="AKIAEXAMPLE",
        aws_secret_access_key="secret-key",
    )
    mock_s3.put_object.assert_called_once_with(
        Bucket="my-test-bucket",
        Key="Agents_Doc/Agent_24/project_7_Order_Service/contract.json",
        Body=b"payload",
    )


def test_aws_storage_iam_fallback_and_validation(monkeypatch):
    monkeypatch.setattr(Config, "CLOUD_PROVIDER", "AWS")
    monkeypatch.setattr(Config, "AWS_S3_BUCKET_NAME", "iam-bucket")
    monkeypatch.setattr(Config, "AWS_ACCESS_KEY_ID", "")
    monkeypatch.setattr(Config, "AWS_SECRET_ACCESS_KEY", "")
    monkeypatch.setattr(Config, "AWS_DEFAULT_REGION", "eu-west-1")

    mock_boto3 = MagicMock()
    monkeypatch.setattr(aws_storage_mod, "boto3", mock_boto3)
    save_file("f.txt", b"x", 1, "P")
    mock_boto3.client.assert_called_once_with("s3", region_name="eu-west-1")

    monkeypatch.setattr(Config, "AWS_S3_BUCKET_NAME", "")
    with pytest.raises(ValueError, match="AWS_S3_BUCKET_NAME"):
        save_file("f.txt", b"x", 1, "P")

    monkeypatch.setattr(aws_storage_mod, "boto3", None)
    with pytest.raises(RuntimeError, match="boto3 is required"):
        save_file("f.txt", b"x", 1, "P")


def test_azure_storage_save_file_and_validation(monkeypatch):
    monkeypatch.setattr(Config, "CLOUD_PROVIDER", "AZURE")
    monkeypatch.setattr(Config, "AZURE_STORAGE_CONNECTION_STRING", "DefaultEndpointsProtocol=https;AccountName=dev;")
    monkeypatch.setattr(Config, "AZURE_CONTAINER_NAME", "agent-docs")

    mock_blob_client = MagicMock()
    mock_service_client = MagicMock()
    mock_service_client.get_blob_client.return_value = mock_blob_client
    mock_blob_cls = MagicMock()
    mock_blob_cls.from_connection_string.return_value = mock_service_client
    monkeypatch.setattr(azure_storage_mod, "BlobServiceClient", mock_blob_cls)

    uri = save_file("story.md", b"# AC-1", 9, "Billing Core")

    assert uri == "azure://agent-docs/project_9_Billing_Core/story.md"
    mock_blob_cls.from_connection_string.assert_called_once_with(
        "DefaultEndpointsProtocol=https;AccountName=dev;"
    )
    mock_service_client.get_blob_client.assert_called_once_with(
        container="agent-docs",
        blob="project_9_Billing_Core/story.md",
    )
    mock_blob_client.upload_blob.assert_called_once_with(b"# AC-1", overwrite=True)

    monkeypatch.setattr(Config, "AZURE_CONTAINER_NAME", "")
    with pytest.raises(ValueError, match="AZURE_CONTAINER_NAME"):
        save_file("story.md", b"# AC-1", 9, "Billing Core")

    monkeypatch.setattr(Config, "AZURE_STORAGE_CONNECTION_STRING", "")
    with pytest.raises(ValueError, match="AZURE_STORAGE_CONNECTION_STRING"):
        save_file("story.md", b"# AC-1", 9, "Billing Core")

    monkeypatch.setattr(azure_storage_mod, "BlobServiceClient", None)
    with pytest.raises(RuntimeError, match="azure-storage-blob is required"):
        save_file("story.md", b"# AC-1", 9, "Billing Core")


# ---------------------------------------------------------------------------
# Database Factory & Providers
# ---------------------------------------------------------------------------

def test_db_factory_resolution(monkeypatch):
    monkeypatch.setattr(Config, "DB_PROVIDER", "DEFAULT")
    assert isinstance(DBFactory.get_provider(), DefaultDBProvider)
    assert isinstance(DBFactory.get_provider("aws"), AWSRDSDBProvider)
    assert isinstance(DBFactory.get_provider(" azure "), AzureDBProvider)
    assert isinstance(DBFactory.get_provider(""), DefaultDBProvider)

    with pytest.raises(ValueError, match="Unsupported DB_PROVIDER"):
        DBFactory.get_provider("ORACLE")


def test_db_factory_custom_registration():
    class CustomDB(BaseDBProvider):
        def init_pool(self):
            return "custom_pool"

    try:
        DBFactory.register_provider("GCP", CustomDB)
        provider = DBFactory.get_provider("gcp")
        assert provider.init_pool() == "custom_pool"
    finally:
        DBFactory._PROVIDERS.pop("GCP", None)


@pytest.mark.parametrize(
    "provider_key,cfg_updates,expected",
    [
        (
            "DEFAULT",
            {
                "MYSQL_HOST": "127.0.0.1",
                "MYSQL_PORT": 3306,
                "MYSQL_DATABASE": "local_db",
                "MYSQL_USER": "local_user",
                "MYSQL_PASSWORD": "pw1",
                "MYSQL_POOL_SIZE": 10,
            },
            ("tdd_pool", "127.0.0.1", 3306, "local_db", "local_user", "pw1", 10),
        ),
        (
            "AWS",
            {
                "AWS_RDS_HOST": "rds.example.amazonaws.com",
                "AWS_RDS_PORT": 3307,
                "AWS_RDS_DATABASE": "rds_db",
                "AWS_RDS_USER": "rds_user",
                "AWS_RDS_PASSWORD": "pw2",
                "AWS_RDS_POOL_SIZE": 64,  # should clamp to 32
            },
            ("tdd_aws_rds_pool", "rds.example.amazonaws.com", 3307, "rds_db", "rds_user", "pw2", 32),
        ),
        (
            "AZURE",
            {
                "AZURE_DB_HOST": "myserver.mysql.database.azure.com",
                "AZURE_DB_PORT": 3306,
                "AZURE_DB_DATABASE": "az_db",
                "AZURE_DB_USER": "az_admin",
                "AZURE_DB_PASSWORD": "pw3",
                "AZURE_DB_POOL_SIZE": 16,
            },
            ("tdd_azure_mysql_pool", "myserver.mysql.database.azure.com", 3306, "az_db", "az_admin", "pw3", 16),
        ),
    ],
)
def test_db_providers_init_pool(monkeypatch, provider_key, cfg_updates, expected):
    for k, v in cfg_updates.items():
        monkeypatch.setattr(Config, k, v)

    fake_pool = MagicMock()
    mock_pool_cls = MagicMock(return_value=fake_pool)
    monkeypatch.setattr(db_base_mod.pooling, "MySQLConnectionPool", mock_pool_cls)

    pool = DBFactory.get_provider(provider_key).init_pool()
    assert pool is fake_pool

    pool_name, host, port, database, user, password, pool_size = expected
    mock_pool_cls.assert_called_once_with(
        pool_name=pool_name,
        pool_size=pool_size,
        pool_reset_session=True,
        host=host,
        port=port,
        database=database,
        user=user,
        password=password,
        autocommit=False,
        connection_timeout=15,
    )


def test_db_provider_missing_config_raises(monkeypatch):
    monkeypatch.setattr(Config, "AWS_RDS_HOST", "")
    monkeypatch.setattr(Config, "AWS_RDS_DATABASE", "db")
    monkeypatch.setattr(Config, "AWS_RDS_USER", "user")

    with pytest.raises(ValueError, match="AWS_RDS.*host"):
        DBFactory.get_provider("AWS").init_pool()


def test_db_extension_routes_and_switches_provider(monkeypatch):
    aws_conn = MagicMock()
    aws_conn.is_connected.return_value = True
    aws_cursor = MagicMock()
    aws_cursor.fetchall.return_value = [{"id": 1, "source": "aws"}]
    aws_conn.cursor.return_value = aws_cursor
    aws_pool = MagicMock()
    aws_pool.get_connection.return_value = aws_conn

    az_conn = MagicMock()
    az_conn.is_connected.return_value = True
    az_cursor = MagicMock()
    az_cursor.fetchall.return_value = [{"id": 2, "source": "azure"}]
    az_conn.cursor.return_value = az_cursor
    az_pool = MagicMock()
    az_pool.get_connection.return_value = az_conn

    aws_provider = MagicMock()
    aws_provider.init_pool.return_value = aws_pool
    az_provider = MagicMock()
    az_provider.init_pool.return_value = az_pool

    def fake_get_provider(name=None):
        return aws_provider if name == "AWS" else az_provider

    monkeypatch.setattr(db_ext.DBFactory, "get_provider", fake_get_provider)

    db_ext.reset_pool()
    monkeypatch.setattr(Config, "DB_PROVIDER", "AWS")
    assert db_ext.query("SELECT 1") == [{"id": 1, "source": "aws"}]
    # Cached pool should not re-initialize on second call with same provider
    db_ext.query("SELECT 2")
    assert aws_provider.init_pool.call_count == 1

    # Switching DB_PROVIDER triggers new pool initialization automatically
    monkeypatch.setattr(Config, "DB_PROVIDER", "AZURE")
    assert db_ext.query("SELECT 3") == [{"id": 2, "source": "azure"}]
    assert az_provider.init_pool.call_count == 1


# ---------------------------------------------------------------------------
# Config Env Parsing & RAG Indexer Integration
# ---------------------------------------------------------------------------

def test_settings_env_parsing_for_providers():
    backend_dir = str(Path(__file__).resolve().parent.parent)
    env = os.environ.copy()
    env.update({
        "CLOUD_PROVIDER": "azure",
        "DB_PROVIDER": "aws",
        "AZURE_STORAGE_CONNECTION_STRING": "conn-str",
        "AZURE_CONTAINER_NAME": "docs",
        "AWS_RDS_HOST": "rds-host",
        "AWS_RDS_PORT": "3308",
        "AWS_RDS_DATABASE": "prod_tdd",
        "AWS_RDS_USER": "admin",
        "AWS_RDS_PASSWORD": "secret",
    })
    code = (
        "import json; from app.config.settings import Config; "
        "print(json.dumps({"
        "'CLOUD_PROVIDER': Config.CLOUD_PROVIDER, "
        "'DB_PROVIDER': Config.DB_PROVIDER, "
        "'AZURE_STORAGE_CONNECTION_STRING': Config.AZURE_STORAGE_CONNECTION_STRING, "
        "'AZURE_CONTAINER_NAME': Config.AZURE_CONTAINER_NAME, "
        "'AWS_RDS_HOST': Config.AWS_RDS_HOST, "
        "'AWS_RDS_PORT': Config.AWS_RDS_PORT, "
        "'AWS_RDS_DATABASE': Config.AWS_RDS_DATABASE, "
        "'AWS_RDS_USER': Config.AWS_RDS_USER, "
        "'AWS_RDS_PASSWORD': Config.AWS_RDS_PASSWORD"
        "}))"
    )
    proc = subprocess.run(
        [sys.executable, "-c", code],
        cwd=backend_dir,
        env=env,
        capture_output=True,
        text=True,
        check=True,
    )
    parsed = json.loads(proc.stdout.strip().splitlines()[-1])
    assert parsed["CLOUD_PROVIDER"] == "AZURE"
    assert parsed["DB_PROVIDER"] == "AWS"
    assert parsed["AZURE_STORAGE_CONNECTION_STRING"] == "conn-str"
    assert parsed["AZURE_CONTAINER_NAME"] == "docs"
    assert parsed["AWS_RDS_HOST"] == "rds-host"
    assert parsed["AWS_RDS_PORT"] == 3308
    assert parsed["AWS_RDS_DATABASE"] == "prod_tdd"
    assert parsed["AWS_RDS_USER"] == "admin"
    assert parsed["AWS_RDS_PASSWORD"] == "secret"


def test_settings_legacy_deploy_fallback():
    backend_dir = str(Path(__file__).resolve().parent.parent)
    env = os.environ.copy()
    env["CLOUD_PROVIDER"] = ""
    env["deploy"] = "true"
    env["AWS_S3_BUCKET_NAME"] = "legacy-bucket"
    code = "from app.config.settings import Config; print(Config.CLOUD_PROVIDER)"
    proc = subprocess.run(
        [sys.executable, "-c", code],
        cwd=backend_dir,
        env=env,
        capture_output=True,
        text=True,
        check=True,
    )
    assert proc.stdout.strip().splitlines()[-1] == "AWS"


def test_ingest_document_persists_cloud_uri(monkeypatch):
    import app.rag.ingestion.indexer as indexer_mod

    monkeypatch.setattr(Config, "CLOUD_PROVIDER", "AZURE")
    monkeypatch.setattr(Config, "AZURE_STORAGE_CONNECTION_STRING", "conn-str")
    monkeypatch.setattr(Config, "AZURE_CONTAINER_NAME", "kb-bucket")
    monkeypatch.setattr(Config, "VECTOR_STORE", "mock")

    mock_blob_client = MagicMock()
    mock_svc = MagicMock()
    mock_svc.get_blob_client.return_value = mock_blob_client
    mock_cls = MagicMock()
    mock_cls.from_connection_string.return_value = mock_svc
    monkeypatch.setattr(azure_storage_mod, "BlobServiceClient", mock_cls)

    captured_calls = []

    def fake_execute(sql, params=(), return_id=False):
        captured_calls.append((sql, params))
        return 101 if return_id else None

    monkeypatch.setattr(indexer_mod, "execute", fake_execute)

    res = indexer_mod.ingest_document(
        project_id=12,
        file_name="rules.txt",
        content_bytes=b"All endpoints must require JWT.",
        doc_type="coding_standard",
        project_name="Auth Service",
    )

    assert res["status"] == "indexed"
    assert res["document_id"] == 101
    insert_doc_sql, insert_doc_params = captured_calls[0]
    assert "INSERT INTO knowledge_documents" in insert_doc_sql
    assert "azure://kb-bucket/project_12_Auth_Service/rules.txt" in insert_doc_params
