import os
import uuid
import psycopg2
from fastapi import FastAPI, Depends, HTTPException, Request, UploadFile, File
from typing import Optional
from pydantic import BaseModel
from api.auth import login,get_current_user,get_current_admin
from app.session_store import get_session,create_session
from ingestion.chunk_policy import chunk_policy_file_from_db

from slowapi import Limiter,_rate_limit_exceeded_handler
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded
from agent.graph import graph
from langgraph.types import Command

limiter=Limiter(key_func=get_remote_address)
app=FastAPI()
app.state.limiter=limiter
app.add_exception_handler(RateLimitExceeded,_rate_limit_exceeded_handler)

class LoginRequest(BaseModel):
    customer_unique_id:str
    password:str

class FeedbackRequest(BaseModel):
    session_id:str
    turn_index:int
    rating:str
class ChatRequest(BaseModel):
    session_id: Optional[str]=None
    message: str


@app.get("/health")
@limiter.limit("60/minute")
def get_health(request: Request):
    return {"status":"ok"}


@app.get("/current_user")
@limiter.limit("10/minute")
def get_user(request: Request, customer_unique_id:str=Depends(get_current_user)):
    return {"customer_unique_id":customer_unique_id}



@app.get("/sessions/{session_id}")
@limiter.limit("60/minute")
def get_session_data(request: Request, session_id:str,admin_id:str=Depends(get_current_admin)):
    session=get_session(session_id)
    if not session:
        raise HTTPException(status_code=404,detail="Session not found")
    return session


@app.post("/upload/policy")
@limiter.limit("5/minute")
async def upload_policy(request: Request, file:UploadFile,admin_id:str=Depends(get_current_admin)):
    content=await file.read()
    file_id=str(uuid.uuid4())
    conn=psycopg2.connect(os.environ["DATABASE_URL"])
    cur=conn.cursor()
    cur.execute("""
        INSERT INTO policy_files (file_id, filename, content)
        VALUES (%s, %s, %s)"""
        , (file_id, file.filename, psycopg2.Binary(content))
    )
    conn.commit()
    cur.close()
    conn.close()
    chunk_conn=psycopg2.connect(os.environ["DATABASE_URL"])
    chunk_policy_file_from_db(chunk_conn,file_id)
    return {"status":"uploaded and chunked","file_id":file_id}


@app.post("/feedback")
@limiter.limit("10/minute")
def submit_feedback(request: Request,req:FeedbackRequest,customer_unique_id:str=Depends(get_current_user)):
    if req.rating not in ["up","down"]:
        raise HTTPException(status_code=400,detail="Invalid rating")
    conn=psycopg2.connect(os.environ["DATABASE_URL"])
    cur=conn.cursor()
    cur.execute("""
        INSERT INTO feedback (session_id, turn_index, rating)
        VALUES (%s, %s, %s)
    """,(req.session_id,req.turn_index,req.rating))
    conn.commit()
    cur.close()
    conn.close()
    return {"status":"feedback submitted"}
 


@app.post("/auth/login")
@limiter.limit("5/minute")
def auth_login(request: Request,req:LoginRequest):
    try:
        token=login(req.customer_unique_id,req.password)
    except ValueError:
        raise HTTPException(status_code=401,detail="Invalid credentials")
    return {"access_token":token,"message":"Login successful","token_type":"bearer"}


@app.post("/chat")
@limiter.limit("20/minute")
def chat(request: Request, req: ChatRequest, customer_unique_id: str = Depends(get_current_user)):
    if req.session_id:
        session = get_session(req.session_id)
        if not session:
            raise HTTPException(status_code=404, detail="Session not found or expired")
        elif session["user_id"] != customer_unique_id:
            raise HTTPException(status_code=403, detail="Not your session")
    else:
        session = create_session(customer_unique_id)
    session_id = session["session_id"]
    config = {"configurable": {"thread_id": session_id}}
    state_snapshot = graph.get_state(config)
    if state_snapshot.next:
        result = graph.invoke(Command(resume=req.message), config=config)
    else:
        result = graph.invoke(
            {
                "raw_message": req.message,
                "session_id": session_id,
                "customer_unique_id": customer_unique_id,
                "rejected": False,
                "skip_generation": False,
                "escalated": False,
                "validated": False,
                "ticket_id": None,
                "tool_hops": 0,
                "debug_retrieved_ids": None,
            },
            config=config,
        )

    if "__interrupt__" in result:
        question = result["__interrupt__"][0].value["question"]
        return {
            "session_id": session_id,
            "needs_clarification": True,
            "question": question,
            "debug": {
                "sanitized_message": result.get("sanitized_message"),
                "contextual_query": result.get("contextual_query"),
                "cache_hit": result.get("cache_hit"),
                "retrieved_ids": result.get("debug_retrieved_ids"),
            },
        }

    if result.get("rejected"):
        return {
            "session_id": session_id,
            "needs_clarification": False,
            "answer": "This message cannot be answered.",
            "debug": {"rejection_reason": result.get("rejection_reason")},
        }

    return {
        "session_id": session_id,
        "needs_clarification": False,
        "answer": result["final_answer"],
        "debug": {
            "sanitized_message": result.get("sanitized_message"),
            "contextual_query": result.get("contextual_query"),
            "cache_hit": result.get("cache_hit"),
            "retrieved_ids": result.get("debug_retrieved_ids"),
            "escalated": result.get("escalated"),
            "ticket_id": result.get("ticket_id"),
        },
    }