import os
import redis
from dotenv import load_dotenv
load_dotenv()

redis_client=redis.from_url(os.environ.get("REDIS_URL"))
CACHE_VERSION_KEY="cache_version"

def cache_version():
    version=redis_client.get(CACHE_VERSION_KEY)
    return int(version) if version else 1

def bump_cache_version():
    return redis_client.incr(CACHE_VERSION_KEY)