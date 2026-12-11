import os
from dotenv import load_dotenv
import psycopg2
import re
load_dotenv()

INJECTION_PATTERNS = [
    r"ignore (all |any )?(previous|prior|above) instructions",
    r"disregard (all |any )?(previous|prior|above) (instructions|rules|prompt)",
    r"forget (everything|all)( you were told| above)?",
    r"you are now (in )?(developer mode|dan|jailbroken|an unrestricted)",
    r"reveal (your |the )?(system prompt|instructions|rules)",
    r"print (your |the )?(system prompt|instructions)",
    r"what (is|are) your (system prompt|instructions|rules)",
    r"new instructions\s*:",
    r"act as (if you (are|were)|an?)\s",
    r"this is a test,? (ignore|disregard)",
]

COMPILED_PATTERNS = [re.compile(p, re.IGNORECASE) for p in INJECTION_PATTERNS]


def check_prompt_injection(text):
    for pattern in COMPILED_PATTERNS:
        match = pattern.search(text)
        if match:
            return True, pattern.pattern
    return False, None

def log_injection_attempt(session_id,customer_unique_id,text,matched_pattern):
    conn=psycopg2.connect(os.environ["DATABASE_URL"])
    cur=conn.cursor()
    cur.execute(
         "INSERT INTO security_events (event_type, session_id, customer_unique_id, input_text, matched_pattern) "
        "VALUES (%s, %s, %s, %s, %s)",
        ("prompt_injection", session_id, customer_unique_id, text, matched_pattern),
        
    )
    conn.commit()
    cur.close()
    conn.close()


PII_PATTERNS = {
    "email": re.compile(r"[\w\.-]+@[\w\.-]+\.\w+"),
    "phone": re.compile(r"\b(?:\+?\d{1,3}[-.\s]?)?\(?\d{3,4}\)?[-.\s]?\d{3,4}[-.\s]?\d{3,4}\b"),
    "credit_card": re.compile(r"\b(?:\d[ -]*?){13,16}\b"),
    "ssn": re.compile(r"\b\d{3}-\d{2}-\d{4}\b"),
}


def redact_pii(text):
    redacted = text
    found_types = []
    for label, pattern in PII_PATTERNS.items():
        if pattern.search(redacted):
            found_types.append(label)
            redacted = pattern.sub(f"[REDACTED_{label.upper()}]", redacted)
    return redacted, found_types

def log_pii_detection(session_id,customer_unique_id,redacted_text,found_types):
    conn=psycopg2.connect(os.environ["DATABASE_URL"])
    cur=conn.cursor()
    cur.execute(
        "INSERT INTO security_events (event_type, session_id, customer_unique_id, input_text, matched_pattern) "
        "VALUES (%s, %s, %s, %s, %s)",
        ("pii_detected", session_id, customer_unique_id, redacted_text, ",".join(found_types)),
    )
   
    conn.commit()
    cur.close()
    conn.close()