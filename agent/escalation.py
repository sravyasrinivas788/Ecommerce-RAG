import os
import json
import psycopg2
from dotenv import load_dotenv
load_dotenv()

CONFIDENCE_TRESHOLD=0.015

def should_escalate(results,treshold=CONFIDENCE_TRESHOLD):
    if not results:
        return True
    return results[0]["score"]<treshold

def build_escalation_ticket(session_id,conversation,retrieved_docs,reason):
    conn=psycopg2.connect(os.environ["DATABASE_URL"])
    cur=conn.cursor()
    cur.execute(
        "INSERT INTO escalation_tickets (session_id, conversation, retrieved_docs, reason) "
        "VALUES (%s, %s, %s, %s) RETURNING ticket_id",
        (session_id, json.dumps(conversation), json.dumps(retrieved_docs), reason),
    )
    ticket_id = cur.fetchone()[0]
    conn.commit()
    cur.close()
    conn.close()
    return ticket_id
