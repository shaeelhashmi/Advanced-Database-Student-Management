"""Asynchronous MongoDB connection manager targeting the mongos router."""

import logging
from typing import Optional
from pymongo import AsyncMongoClient
from pymongo.asynchronous.collection import AsyncCollection
from pymongo.errors import PyMongoError

from app.config import COLLECTION_NAME, DATABASE_NAME, MONGODB_URI

logger = logging.getLogger(__name__)
_client: Optional[AsyncMongoClient] = None


async def connect_db() -> None:
    """Initialize the singleton AsyncMongoClient."""
    global _client
    if _client is None:
        _client = AsyncMongoClient(
            MONGODB_URI,
            serverSelectionTimeoutMS=10000,
            connectTimeoutMS=10000,
            socketTimeoutMS=15000,
        )


async def close_db() -> None:
    """Close the AsyncMongoClient on application shutdown."""
    global _client
    if _client is not None:
        await _client.close()
        _client = None


def get_collection() -> AsyncCollection:
    """Return the configured students AsyncCollection."""
    if _client is None:
        raise RuntimeError("Database client is not initialized.")
    return _client[DATABASE_NAME][COLLECTION_NAME]


async def ping_db() -> bool:
    """Return True if mongos responds to a ping command, else False."""
    if _client is None:
        return False
    try:
        await _client.admin.command("ping")
        return True
    except PyMongoError as exc:
        logger.warning("MongoDB ping failed: %s", exc)
        return False

