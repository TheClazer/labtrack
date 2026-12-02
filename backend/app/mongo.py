"""MongoDB document store (NoSQL side).

Collections, all linked to MySQL rows through equipment_id / failure_id / repair_id:
  failure_nlp       NLP-extracted tags for each failure report (one doc per failure_id)
  technician_notes  free-text notes written during a repair, with their own NLP tags
  diagnostic_logs   schemaless readings / error codes captured while diagnosing
  photos (GridFS)   photographs of faulty equipment; metadata carries the ids

If MongoDB is unreachable the relational features keep working and the
document features answer 503.
"""
from functools import lru_cache

import gridfs
from fastapi import HTTPException
from pymongo import ASCENDING, DESCENDING, MongoClient
from pymongo.errors import PyMongoError

from . import config


@lru_cache(maxsize=1)
def _client() -> MongoClient:
    return MongoClient(config.MONGO_URI, serverSelectionTimeoutMS=2500, tz_aware=True)


def mdb():
    return _client()[config.MONGO_DB]


def available() -> bool:
    try:
        _client().admin.command("ping")
        return True
    except PyMongoError:
        return False


def require_mongo():
    if not available():
        raise HTTPException(503, "Document store (MongoDB) is not reachable right now")
    return mdb()


def fs() -> gridfs.GridFS:
    return gridfs.GridFS(require_mongo(), collection="photos")


def ensure_indexes() -> None:
    if not available():
        return
    db = mdb()
    db.failure_nlp.create_index([("failure_id", ASCENDING)], unique=True)
    db.failure_nlp.create_index([("equipment_id", ASCENDING)])
    db.failure_nlp.create_index([("fault_category", ASCENDING)])
    db.failure_nlp.create_index([("components", ASCENDING)])
    db.technician_notes.create_index([("failure_id", ASCENDING), ("created_at", DESCENDING)])
    db.technician_notes.create_index([("equipment_id", ASCENDING)])
    db.diagnostic_logs.create_index([("failure_id", ASCENDING), ("logged_at", DESCENDING)])
    db.diagnostic_logs.create_index([("equipment_id", ASCENDING)])
    db["photos.files"].create_index([("metadata.failure_id", ASCENDING)])
    db.sql_traces.create_index([("created_at", ASCENDING)], expireAfterSeconds=3600)   # TTL index
