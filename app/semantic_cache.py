import os
import json
import redis
import numpy as np
from dotenv import load_dotenv
import time

load_dotenv()

SIMILARITY_THRESHOLD=0.93
CACHE_TTL=3600

redis_client=redis.from_url(os.environ.get("REDIS_URL"),decode_responses=True)

def get_cache_version():
    version=redis_client.get("cache_version")
    return int(version) if version else 0

def lookup_semantic_cache(query_embedding):
    current_version=get_cache_version()
    best_entry=None
    best_score=0.0

    for key in redis_client.scan_iter("semantic_cache:*"):
        entry=redis_client.hgetall(key)
        if not entry:
            continue
        if int(entry["cache_version"])!=current_version:
            redis_client.delete(key)
            continue
        cached_embedding=np.array(json.loads(entry["embedding"]))
        score=float(np.dot(query_embedding,cached_embedding))
        if score>best_score:
            best_score=score
            best_entry=entry
    if best_entry and best_score>=SIMILARITY_THRESHOLD:
        return best_entry["answer"],best_score
    return None,best_score


def write_semantic_cache(question,query_embedding,answer):
    key=f"semantic_cache:{int(time.time()*1000)}"
    embedding_list = query_embedding.tolist() if hasattr(query_embedding, "tolist") else query_embedding
    redis_client.hset(key,mapping={
        "question":question,
        "embedding": json.dumps(embedding_list),
        "answer": answer,
        "cache_version": get_cache_version(),
    })
    redis_client.expire(key, CACHE_TTL)
        




