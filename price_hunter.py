
import os
import re
import json
import smtplib
import requests
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo
from email.message import EmailMessage

ET = ZoneInfo("America/New_York")

REQUESTS_FILE = Path("daily_requests.json")
SEEN_FILE = Path("seen_deals.json")
HISTORY_FILE = Path("deal_history.json")

DAILY_LIMIT = 50
DEAL_THRESHOLD = 90
MAX_PRODUCTS_PER_CATEGORY = 100

CATEGORIES = [
    "electronics clearance",
    "toys clearance",
    "home and kitchen clearance",
    "appliances clearance",
    "clothing clearance",
    "sports and outdoors clearance",
    "automotive clearance",
    "baby clearance",
    "patio and garden clearance",
    "office supplies clearance"
]

API_KEY = os.environ["DATAGURU_KEY"]
EMAIL = os.environ["ALERT_EMAIL"]
APP_PASSWORD = os.environ["GMAIL_APP_PASSWORD"]

HEADERS = {
    "Authorization": f"Api-Key {API_KEY}",
    "Content-Type": "application/json"
}


def load_json(path, fallback):
    try:
        return json.loads(path.read_text())
    except (FileNotFoundError, json.JSONDecodeError, OSError):
        return fallback


def save_json(path, value):
    path.write_text(json.dumps(value, indent=2))


def send_email(subject, body):
    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = EMAIL
    message["To"] = EMAIL
    message.set_content(body)

    with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
        server.login(EMAIL, APP_PASSWORD)
        server.send_message(message)


def get_price(value):
    if isinstance(value, dict):
        value = value.get("price")

    if value is None:
        return None

    match = re.search(
        r"\d[\d,]*(?:\.\d{1,2})?",
        str(value)
    )

    if match:
        return float(match.group().replace(",", ""))

    return None


def walmart_search(query):
    response = requests.post(
        "https://api.dataguru.cc/api/v1/walmart/search",
        headers=HEADERS,
        json={
            "query": query,
            "location": "US",
            "page": 1
        },
        timeout=60
    )

    response.raise_for_status()
    data = response.json()

    products = []

    for group in data.get("search_results", []):
        products.extend(group.get("item", []))

    return products


def main():
    now = datetime.now(ET)
    today = now.date().isoformat()

    counter = load_json(REQUESTS_FILE, {})

    if counter.get("date") == today:
        daily_requests = int(counter.get("count", 0))
    else:
        daily_requests = 0

    seen_deals = set(load_json(SEEN_FILE, []))
    history = load_json(HISTORY_FILE, [])

    errors = []
    new_deals = []

    print("AI PRICE HUNTER STARTING")
    print("DAILY REQUESTS:", daily_requests, "/", DAILY_LIMIT)

    for category in CATEGORIES:

        if daily_requests >= DAILY_LIMIT:
            print("DAILY API LIMIT REACHED")
            break

        try:
            daily_requests += 1

            save_json(REQUESTS_FILE, {
                "date": today,
                "count": daily_requests
            })

            products = walmart_search(category)

            print("SEARCHING:", category)
            print("PRODUCTS RETURNED:", len(products))

            for product in products[:MAX_PRODUCTS_PER_CATEGORY]:

                title = str(product.get("title") or "").strip()
                current = get_price(product.get("current_price"))

                if not title or current is None or current <= 0:
                    continue

                link = (
                    product.get("canonicalUrl")
                    or product.get("product_url")
                    or ""
                )

                if link.startswith("/"):
                    link = "https://www.walmart.com" + link

                if link and not link.startswith("https://www.walmart.com/"):
                    link = ""

                reason = None
                original = None
                discount = None

                if current <= 0.01:
                    reason = "PENNY DEAL"

                for field in [
                    "before_price",
                    "original_price",
                    "list_price",
                    "was_price",
                    "regular_price"
                ]:
                    candidate = get_price(product.get(field))

                    if candidate is not None and candidate > current:
                        original = candidate
                        break

                if original:
                    discount = (
                        (original - current) / original
                    ) * 100

                    if discount >= DEAL_THRESHOLD and reason is None:
                        reason = "90% OR MORE OFF"

                if not reason:
                    continue

                deal_id = str(
                    product.get("id") or link or title
                ).strip()

                if not deal_id or deal_id in seen_deals:
                    continue

                record = {
                    "found_at_et": now.isoformat(timespec="seconds"),
                    "category": category,
                    "title": title,
                    "price": current,
                    "original_price": original,
                    "discount_percent": (
                        round(discount, 2)
                        if discount is not None else None
                    ),
                    "reason": reason,
                    "url": link
                }

                body = f"""
WALMART DEAL FOUND!

PRODUCT: {title}

CURRENT PRICE: ${current:.2f}

ORIGINAL PRICE: {
    f"${original:.2f}" if original is not None else "Not available"
}

DISCOUNT: {
    f"{discount:.2f}%" if discount is not None else "Not available"
}

DEAL TYPE: {reason}

CATEGORY: {category}

SHOP HERE:
{link or "No product link available"}

AI PRICE HUNTER found this deal!

Note: The original price is supplied by the search provider and is not independently verified against historical prices.
"""

                send_email(
                    f"Walmart Deal Alert: {reason}",
                    body
                )

                seen_deals.add(deal_id)
                history.append(record)
                new_deals.append(record)

                save_json(SEEN_FILE, sorted(seen_deals))
                save_json(HISTORY_FILE, history)

                print("EMAIL ALERT SENT:", title)

        except Exception as error:
            message = f"{category}: {type(error).__name__}: {error}"
            errors.append(message)
            print("CATEGORY ERROR:", message)

    save_json(REQUESTS_FILE, {
        "date": today,
        "count": daily_requests
    })

    save_json(SEEN_FILE, sorted(seen_deals))
    save_json(HISTORY_FILE, history)

    if errors:
        try:
            send_email(
                "AI Price Hunter Health Report: Errors",
                "Some searches had errors:\n\n"
                + "\n".join(errors)
                + f"\n\nAPI requests used: {daily_requests}/{DAILY_LIMIT}"
            )
        except Exception as error:
            print("HEALTH EMAIL FAILED:", error)

    print("AI PRICE HUNTER FINISHED")
    print("REQUESTS USED:", daily_requests, "/", DAILY_LIMIT)
    print("NEW DEALS:", len(new_deals))


if __name__ == "__main__":
    main()
