import json
import os
import uuid
import redis
from dotenv import load_dotenv
from datetime import datetime,timezone

load_dotenv()

redis_client=redis.from_url(os.environ.get("REDIS_URL"))
TTL=1800

def _key(session_id):
    return f"session:{session_id}"

def create_session(user_id):
    session_id=f"sess_{uuid.uuid4().hex[:12]}"
    now=datetime.now(timezone.utc).isoformat()
    session={"session_id": session_id, "user_id": user_id, "turns":[],"last_activity":now}
    redis_client.set(_key(session_id), json.dumps(session), ex=TTL)
    return session

def get_session(session_id):
    raw=redis_client.get(_key(session_id))
    return json.loads(raw) if raw else None

def append_turn(session_id,role,content):
    session=get_session(session_id)
    if not session:
        return None
    now=datetime.now(timezone.utc).isoformat()
    turn={"role":role,"content":content,"timestamp":now}
    session["turns"].append(turn)
    session["last_activity"]=now
    redis_client.set(_key(session_id),json.dumps(session),ex=TTL)
    return session