import os
import pickle
import re

from sentence_transformers import SentenceTransformer
from qdrant_client import QdrantClient
from dotenv import load_dotenv
from qdrant_client.models import Filter, FieldCondition, MatchValue
load_dotenv()

MODEL_NAME="BAAI/bge-small-en-v1.5"
COLLECTION_NAME="ecommerce_rag"
QUERY_PREFIX="Represent this sentence for retrieving relevant passages:"

SOURCE_LABELS={
    "products":{"qdrant":"products","chunk":"abo"},
    "reviews":{"qdrant":"reviews","chunk":"amazon_reviews"},
    "policies":{"qdrant":"policies","chunk":"policy"}

}

model=SentenceTransformer(MODEL_NAME)
qdrant_client=QdrantClient(url=os.getenv("QDRANT_URL"))

with open("bm25_index.pkl", "rb") as f:
    bm25,bm25_doc_ids,chunks=pickle.load(f)

chunks_by_doc_id = {c["doc_id"]: c for c in chunks}


def tokenize(text):
    return re.findall(r"\w+", text.lower())

def dense_search(query,top_k=20,source_filter=None):
    vector=model.encode(QUERY_PREFIX+query,normalize_embeddings=True).tolist()
    query_filter=None
    if source_filter:
        query_filter=Filter(
            must=[FieldCondition(key="source",match=MatchValue(value=source_filter))]
        )

    result=qdrant_client.query_points(collection_name=COLLECTION_NAME,query=vector,limit=top_k,query_filter=query_filter)
    return [point.payload["doc_id"] for point in result.points]

def keyword_search(query,top_k=20,source_filter=None):
    scores=bm25.get_scores(tokenize(query))
    ranked=sorted(range(len(scores)),key=lambda i:scores[i],reverse=True)
    if source_filter:
        ranked = [i for i in ranked if chunks[i]["source"] == source_filter]
    return [bm25_doc_ids[i] for i in ranked[:top_k]]

def reciprocal_rank_fusion(rankings,k=60):
    fused_scores={}
    for ranking in rankings:
        for rank,doc_id in enumerate(ranking):
            fused_scores[doc_id]=fused_scores.get(doc_id,0)+1/(k+rank+1)
    return sorted(fused_scores.items(),key=lambda x:x[1],reverse=True)

def hybrid_search(query,top_k=5,source_filter=None):
    qdrant_source = SOURCE_LABELS[source_filter]["qdrant"] if source_filter else None
    chunk_source = SOURCE_LABELS[source_filter]["chunk"] if source_filter else None

    dense_ids=dense_search(query, source_filter=qdrant_source)
    keyword_ids=keyword_search(query, source_filter=chunk_source)
    fused=reciprocal_rank_fusion([dense_ids,keyword_ids])

    results=[]
    for doc_id,score in fused[:top_k]:
        chunk=chunks_by_doc_id[doc_id]
        if chunk:
            results.append({
                "doc_id": doc_id,
                "text": chunk["text"],
                "metadata": chunk["metadata"],
                "source": chunk["source"],
                "score": score
            })
    return results

if __name__ == "__main__":
    import sys
    query = " ".join(sys.argv[1:]) or "What is the return policy for electronics?"
    source_filter = sys.argv[2] if len(sys.argv) > 2 else None
    for r in hybrid_search(query, source_filter=source_filter):
        print(f"{r['score']:.4f} [{r['source']}] {r['doc_id']} — {r['text']}")
        
