"""Almacenamiento en S3 o compatibles (MinIO, Cloudflare R2, DigitalOcean Spaces).

Requiere el extra opcional: `uv sync --extra s3`. Las credenciales se leen de la
cadena estándar de AWS (variables `AWS_*`, perfil o rol IAM), no de `Settings`.
"""

import tempfile
from collections.abc import AsyncIterable, AsyncIterator

import aioboto3
from botocore.exceptions import ClientError

from app.core.storage.base import StoredFile, validate_key

CHUNK_SIZE = 64 * 1024


class S3Storage:
    def __init__(self, bucket: str, region: str | None = None, endpoint_url: str | None = None) -> None:
        self.bucket = bucket
        self.region = region
        self.endpoint_url = endpoint_url
        self._session = aioboto3.Session()

    def _client(self):
        return self._session.client("s3", region_name=self.region, endpoint_url=self.endpoint_url)

    async def save(self, key: str, data: bytes | AsyncIterable[bytes], content_type: str) -> StoredFile:
        validate_key(key)
        # Archivo temporal en memoria hasta 8 MB, en disco si es mayor.
        with tempfile.SpooledTemporaryFile(max_size=8 * 1024 * 1024) as buffer:
            if isinstance(data, bytes):
                buffer.write(data)
            else:
                async for chunk in data:
                    buffer.write(chunk)
            size = buffer.tell()
            buffer.seek(0)
            async with self._client() as s3:
                await s3.upload_fileobj(buffer, self.bucket, key, ExtraArgs={"ContentType": content_type})
        return StoredFile(key=key, size=size, content_type=content_type)

    async def delete(self, key: str) -> None:
        validate_key(key)
        async with self._client() as s3:
            await s3.delete_object(Bucket=self.bucket, Key=key)

    async def exists(self, key: str) -> bool:
        validate_key(key)
        async with self._client() as s3:
            try:
                await s3.head_object(Bucket=self.bucket, Key=key)
            except ClientError as exc:
                if exc.response.get("Error", {}).get("Code") in ("404", "NoSuchKey", "NotFound"):
                    return False
                raise
        return True

    async def get_url(self, key: str, expires_in: int = 3600) -> str:
        validate_key(key)
        async with self._client() as s3:
            return await s3.generate_presigned_url(
                "get_object", Params={"Bucket": self.bucket, "Key": key}, ExpiresIn=expires_in
            )

    async def open(self, key: str) -> AsyncIterator[bytes]:
        validate_key(key)
        async with self._client() as s3:
            response = await s3.get_object(Bucket=self.bucket, Key=key)
            stream = response["Body"]
            while chunk := await stream.read(CHUNK_SIZE):
                yield chunk
