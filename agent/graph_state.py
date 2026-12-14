from typing import TypedDict,Optional

class RouterState(TypedDict, total=False):
    customer_unique_id: Optional[str]
    session_id: str
    raw_message: str
    sanitized_message: str
    contextual_query: str
    query_embedding: str
    intent: str
    tool_hops: str
    retrieved_docs: list
    cache_hit: bool
    cached_answer: Optional[str]
    draft_answer: str
    escalated: bool
    ticket_id: Optional[str]
    final_answer: str
    rejected: bool
    rejection_reason: Optional[str]
    skip_generation: Optional[bool]
    validated: Optional[bool]
    debug_retrieved_ids: Optional[list]