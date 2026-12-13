"""Asynchronous MongoDB connection manager targeting the mongos router."""

from typing import Optional
from pymongo import AsyncMongoClient
from pymongo.asynchronous.collection import AsyncCollection
from pymongo.errors import PyMongoError

from app.config import COLLECTION_NAME, DATABASE_NAME, MONGODB_URI

_client: Optional[AsyncMongoClient] = None


async def connect_db() -> None:
    """Initialize the singleton AsyncMongoClient."""
    global _client
    if _client is None:
        _client = AsyncMongoClient(
            MONGODB_URI,
            serverSelectionTimeoutMS=3000,
            connectTimeoutMS=3000,
            socketTimeoutMS=5000,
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
    except PyMongoError:
        return False

