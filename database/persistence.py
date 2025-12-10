import json
import os

ORDERS_FILE = "database/orders.json"


def save_orders(order_books_data: dict):
    os.makedirs("database", exist_ok=True)
    with open(ORDERS_FILE, "w") as f:
        json.dump(order_books_data, f, indent=4)


def load_orders():
    if not os.path.exists(ORDERS_FILE):
        return {}
    with open(ORDERS_FILE, "r") as f:
        return json.load(f)
