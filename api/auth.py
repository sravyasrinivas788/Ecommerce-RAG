import os
from datetime import datetime,timedelta, timezone
import jwt
from dotenv import load_dotenv
from fastapi import Header,HTTPException,Depends
from passlib.hash import bcrypt
import psycopg2
from fastapi.security import HTTPBearer,HTTPAuthorizationCredentials
security=HTTPBearer()

load_dotenv()

JWT_SECRET=os.environ["JWT_SECRET"]
JWT_ALGORITHM="HS256"
JWT_EXPIRY_MINUTES=60

def login(customer_unique_id,password):
    conn=psycopg2.connect(os.environ["DATABASE_URL"])
    cur=conn.cursor()
    cur.execute(
        "SELECT password_hash,is_admin FROM customer_creds WHERE customer_unique_id = %s",
        (customer_unique_id,),
    )
    row=cur.fetchone()
    cur.close()
    conn.close()
    if not row or not bcrypt.verify(password,row[0]):
        raise HTTPException(status_code=401,detail="Invalid credentials")
    password_hash,is_admin=row
    payload={
        "customer_unique_id":customer_unique_id,
        "exp":datetime.now(timezone.utc)+timedelta(minutes=JWT_EXPIRY_MINUTES),
        "is_admin":is_admin
    }
    return jwt.encode(payload,JWT_SECRET,algorithm=JWT_ALGORITHM)





def decode(credentials: HTTPAuthorizationCredentials = Depends(security)):
    token = credentials.credentials
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Token expired")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="Invalid token")
    return payload
    
def get_current_user(payload: dict = Depends(decode)):
    return payload["customer_unique_id"]

def get_current_admin(payload: dict = Depends(decode)):
    if not payload["is_admin"]:
        raise HTTPException(status_code=403, detail="Admin access required")
    return payload["customer_unique_id"]
    