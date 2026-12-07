import os
import psycopg2
from dotenv import load_dotenv

load_dotenv()


def get_order_status(customer_unique_id, order_id):
    conn = psycopg2.connect(os.environ["DATABASE_URL"])
    cur = conn.cursor()
    cur.execute("""
        SELECT o.order_id, o.order_status, o.order_purchase_timestamp,
               o.order_delivered_customer_date, o.order_estimated_delivery_date
        FROM olist_orders o
        JOIN olist_customers c ON c.customer_id = o.customer_id
        WHERE o.order_id = %s AND c.customer_unique_id = %s
    """, (order_id, customer_unique_id))
    row = cur.fetchone()
    cur.close()
    conn.close()
    if not row:
        return {"error": "order_not_found_or_not_yours"}
    order_id, status, purchased_at, delivered_at, estimated_at = row
    return {
        "order_id": order_id,
        "status": status,
        "purchased_at": str(purchased_at),
        "delivered_at": str(delivered_at) if delivered_at else None,
        "estimated_delivery": str(estimated_at) if estimated_at else None,
    }


def get_order_history(customer_unique_id, limit=10):
    conn = psycopg2.connect(os.environ["DATABASE_URL"])
    cur = conn.cursor()
    cur.execute("""
        SELECT o.order_id, o.order_status, o.order_purchase_timestamp
        FROM olist_orders o
        JOIN olist_customers c ON c.customer_id = o.customer_id
        WHERE c.customer_unique_id = %s
        ORDER BY o.order_purchase_timestamp DESC
        LIMIT %s
    """, (customer_unique_id, limit))
    rows = cur.fetchall()
    cur.close()
    conn.close()
    return [
        {"order_id": order_id, "status": status, "purchased_at": str(purchased_at)}
        for order_id, status, purchased_at in rows
    ]


def get_order_items(customer_unique_id, order_id):
    conn = psycopg2.connect(os.environ["DATABASE_URL"])
    cur = conn.cursor()
    cur.execute("""
        SELECT oi.product_id, oi.price, oi.freight_value
        FROM olist_order_items oi
        JOIN olist_orders o ON o.order_id = oi.order_id
        JOIN olist_customers c ON c.customer_id = o.customer_id
        WHERE oi.order_id = %s AND c.customer_unique_id = %s
    """, (order_id, customer_unique_id))
    rows = cur.fetchall()
    cur.close()
    conn.close()
    if not rows:
        return {"error": "order_not_found_or_not_yours"}
    return [
        {"product_id": product_id, "price": float(price), "freight_value": float(freight_value)}
        for product_id, price, freight_value in rows
    ]


def get_payment_info(customer_unique_id, order_id):
    conn = psycopg2.connect(os.environ["DATABASE_URL"])
    cur = conn.cursor()
    cur.execute("""
        SELECT p.payment_type, p.payment_installments, p.payment_value
        FROM olist_order_payments p
        JOIN olist_orders o ON o.order_id = p.order_id
        JOIN olist_customers c ON c.customer_id = o.customer_id
        WHERE p.order_id = %s AND c.customer_unique_id = %s
    """, (order_id, customer_unique_id))
    rows = cur.fetchall()
    cur.close()
    conn.close()
    if not rows:
        return {"error": "order_not_found_or_not_yours"}
    return [
        {"payment_type": payment_type, "installments": installments, "amount": float(amount)}
        for payment_type, installments, amount in rows
    ]