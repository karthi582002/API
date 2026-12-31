"""
Simple fake e-commerce orders API for Azure Data Factory practice.

Every minute has 1 to 3 orders, around the clock.
Each minute's orders are worked out from the clock itself (the minute is the
random seed), so the same minute always gives the same orders. That means:
  - nothing is lost if the server sleeps or restarts (e.g. Render free tier)
  - no database is needed

Endpoints:
- GET /orders                         -> orders from the last 60 minutes
- GET /orders?since=<time>            -> orders after that time, up to now
- GET /orders?since=<time>&until=<time>  -> orders in that time window
  Times look like 2026-12-13T00:00:00Z (UTC). Max 7 days back.

API key:
- No key (or a wrong key)    -> masked data: names, phones and emails hidden with ***
- Header  x-api-key: <key>   -> full data

Run:  uvicorn main:app --reload
Open: http://127.0.0.1:8000/docs
"""

import os
import random
from datetime import datetime, timedelta, timezone

from fastapi import FastAPI, Header, HTTPException

app = FastAPI(title="Fake Orders API")

# The secret key. Set it with an environment variable; this default is for practice only.
API_KEY = os.getenv("API_KEY", "demo-key-123")

CUSTOMERS = ["Arun", "Priya", "Karthik", "Divya", "Rahul", "Sneha", "Vijay", "Meena"]
CITIES = ["Chennai", "Bengaluru", "Coimbatore", "Madurai", "Hyderabad"]
PRODUCTS = {
    "Mobiles": 18999,
    "Laptops": 65999,
    "Televisions": 42999,
    "Accessories": 1499,
}
MAX_DAYS_BACK = 7


def orders_for_minute(minute_start):
    """All orders placed in one minute. Same minute -> same orders, every time."""
    minute_number = int(minute_start.timestamp() // 60)
    rng = random.Random(minute_number)          # the minute is the seed
    orders = []
    for i in range(rng.randint(1, 3)):
        name = rng.choice(CUSTOMERS)
        category = rng.choice(list(PRODUCTS))
        quantity = rng.randint(1, 3)
        created = minute_start + timedelta(seconds=i * 20 + rng.randint(0, 19))
        orders.append({
            "order_id": minute_number * 10 + i,
            "customer_name": name,
            "phone": f"98{rng.randint(10000000, 99999999)}",
            "email": f"{name.lower()}{rng.randint(1, 99)}@example.com",
            "city": rng.choice(CITIES),
            "category": category,
            "quantity": quantity,
            "total_amount": PRODUCTS[category] * quantity,
            "created_at": created.strftime("%Y-%m-%dT%H:%M:%SZ"),
        })
    return orders


def parse_time(text):
    try:
        return datetime.fromisoformat(text.replace("Z", "+00:00")).astimezone(timezone.utc)
    except ValueError:
        raise HTTPException(400, "Use a time like 2026-12-13T00:00:00Z")


def mask(order):
    """Hide the confidential fields: keep only the first character."""
    hidden = dict(order)
    hidden["customer_name"] = order["customer_name"][0] + "****"
    hidden["phone"] = order["phone"][:2] + "******" + order["phone"][-2:]
    hidden["email"] = order["email"][0] + "****@****.com"
    return hidden


@app.get("/")
def home():
    return {"message": "Fake Orders API is running", "orders_per_minute": "1 to 3"}

@app.get("/gopal")
def home():
    return {"message": "Hi this is Gopal From TP"}

@app.get("/orders")
def get_orders(
    since: str | None = None,
    until: str | None = None,
    x_api_key: str | None = Header(default=None),
):
    """
    Returns a JSON array of orders created after `since` and before `until`.
    Correct x-api-key header -> full data. No key or wrong key -> masked data.
    """
    now = datetime.now(timezone.utc)
    start = parse_time(since) if since else now - timedelta(minutes=60)
    end = min(parse_time(until), now) if until else now
    start = max(start, now - timedelta(days=MAX_DAYS_BACK))

    result = []
    minute = start.replace(second=0, microsecond=0)
    while minute <= end:
        for order in orders_for_minute(minute):
            created = parse_time(order["created_at"])
            if start < created <= end:
                result.append(order)
        minute += timedelta(minutes=1)

    if x_api_key == API_KEY:
        return result
    return [mask(o) for o in result]
