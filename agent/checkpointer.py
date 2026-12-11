import os
from dotenv import load_dotenv
from langgraph.checkpoint.postgres import PostgresSaver

load_dotenv()

_checkpointer_cm = None
_checkpointer = None


def get_checkpointer():
    global _checkpointer_cm, _checkpointer
    if _checkpointer is None:
        conn_string = os.environ["DATABASE_URL"]
        _checkpointer_cm = PostgresSaver.from_conn_string(conn_string)
        _checkpointer = _checkpointer_cm.__enter__()
        _checkpointer.setup()
    return _checkpointer