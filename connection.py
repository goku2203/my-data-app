"""One lazy, bounded PyMongo pool shared by all plugins on the bot event loop."""

from pymongo import AsyncMongoClient
from info import DATABASE_URI, DATABASE_NAME

client = AsyncMongoClient(
    DATABASE_URI,
    maxPoolSize=10,
    maxIdleTimeMS=60000,
    serverSelectionTimeoutMS=10000,
    connectTimeoutMS=10000,
    socketTimeoutMS=30000,
    waitQueueTimeoutMS=10000,
)
database = client[DATABASE_NAME]
