import os
import psycopg2
from dotenv import load_dotenv
from retrieval.hybrid_search import hybrid_search
from langchain_core.tools import tool

load_dotenv()

conn = psycopg2.connect(os.environ["DATABASE_URL"])

def reslove_product(product_name, top_k=5):
    return hybrid_search(product_name,top_k=top_k,source_filter="products")


def get_reviews_by_item_id(item_id,top_k=10):
    cur=conn.cursor()
    cur.execute(
        "SELECT rating,title,review_text,verified_purchase FROM reviews WHERE matched_item_id=%s ORDER BY rating DESC LIMIT %s",
        (item_id,top_k),
    )
    rows=cur.fetchall()
    cur.close()
    conn.close()
    return[
        {
            "rating":float(rating),
            "title":title,
            "review_text":review_text,
            "verified_purchase":verified_purchase
        }
        for rating,title,review_text,verified_purchase in rows
    ]

def get_reviews_for_product(product_name,limit=10):
    matches=reslove_product(product_name,top_k=1)
    if not matches:
        return {"error":"No matching product found."}
    item_id=matches[0]["metadata"]["item_id"]
    return{
        "item_id":item_id,
        "product_name":matches[0]["text"],
        "reviews":get_reviews_by_item_id(item_id,top_k=limit)
    }

@tool
def get_reviews_for_product_tool(product_name:str)->dict:
    """Look up customer reviews for a product by name. Resolves the product
    name to its catalog item, then returns that item's reviews (rating, title,
    review text, verified purchase) from the database."""
    return get_reviews_for_product(product_name)


if __name__ == "__main__":
    import sys
    product_name = " ".join(sys.argv[1:]) or "gold bracelet"
    result = get_reviews_for_product(product_name)
    if "error" in result:
        print(result)
    else:
        print(result["item_id"], "-", result["product_name"][:80])
        for r in result["reviews"]:
            print(f"  {r['rating']} - {r['title']}")
