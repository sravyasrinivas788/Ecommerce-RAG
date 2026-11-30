from app.session_store import create_session, append_turn, get_session

s = create_session("u_42")
append_turn(s["session_id"], "user", "where's my order?")
print(get_session(s["session_id"]))