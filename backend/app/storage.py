import logging
import time
from pathlib import Path

import boto3
from botocore.config import Config
from botocore.exceptions import ClientError

from app.config import settings

logger = logging.getLogger(__name__)


def store_artifact(path: Path, object_name: str) -> str | None:
    """Upload a rendered artifact to the configured S3-compatible bucket, if enabled."""
    if not settings.storage_endpoint:
        return None
    client = boto3.client(
        "s3",
        endpoint_url=settings.storage_endpoint,
        aws_access_key_id=settings.storage_access_key,
        aws_secret_access_key=settings.storage_secret_key,
        region_name="us-east-1",
        config=Config(connect_timeout=5, read_timeout=30, retries={"max_attempts": 3}),
    )
    for attempt in range(5):
        try:
            try:
                client.head_bucket(Bucket=settings.storage_bucket)
            except ClientError as exc:
                code = str(exc.response.get("Error", {}).get("Code", ""))
                if code not in {"404", "NoSuchBucket", "NotFound"}:
                    raise
                client.create_bucket(Bucket=settings.storage_bucket)
            client.upload_file(str(path), settings.storage_bucket, object_name,
                               ExtraArgs={"ContentType": "video/mp4"})
            return object_name
        except Exception:
            if attempt == 4:
                logger.exception("Could not store %s in S3-compatible storage", object_name)
                raise
            time.sleep(2 ** attempt)
    return None
