from functools import lru_cache

from app.core.config import get_settings
from app.core.storage.base import StorageBackend
from app.core.storage.local import LocalStorage


@lru_cache
def get_storage() -> StorageBackend:
    s = get_settings()
    match s.storage_backend:
        case "local":
            return LocalStorage(s.storage_local_path, s.storage_public_base_url)
        case "s3":
            # Import perezoso: aioboto3 solo se exige si se usa este backend.
            from app.core.storage.s3 import S3Storage

            assert s.s3_bucket is not None  # validado en Settings
            return S3Storage(s.s3_bucket, s.s3_region, s.s3_endpoint_url)
