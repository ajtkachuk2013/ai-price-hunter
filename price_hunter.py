
import os
import re
import json
import smtplib
import requests
from datetime import datetime, timezone
from email.message import EmailMessage

# ACCOUNT SETTINGS
DATAGURU_KEY = os.environ["DATAGURU_KEY"]
ALERT_EMAIL = os.environ["ALERT_EMAIL"]
GMAIL_APP_PASSWORD = os.environ["GMAIL_APP_PASSWORD"]

# WALMART CATEGORIES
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

MAX_PRODUCTS_PER_CATEGORY = 100
DEAL_THRESHOLD = 90

# DAILY API REQUEST PROTECTION
DAILY_REQUEST_LIMIT = 20
REQUESTS_FILE = "daily_requests.json"

today = datetime.now(timezone.utc).date().isoformat()

try:
    with open(REQUESTS_FILE, "r") as file:
        request_data = json.load(file)

    if request_data.get("date") == today:
        daily_requests = int(request_data.get("count", 0))
    else:
        daily_requests = 0

except (FileNotFoundError, json.JSONDecodeError, TypeError, ValueError):
    daily_requests = 0


def save_daily_requests():
    with open(REQUESTS_FILE, "w") as file:
        json.dump({
            "date": today,
            "count": daily_requests
        }, file)


save_daily_requests()

# DEAL MEMORY
SEEN_FILE = "seen_deals.json"

try:
    with open(SEEN_FILE, "r") as file:
        seen_deals = set(json.load(file))
except (FileNotFoundError, json.JSONDecodeError):
    seen_deals = set()


def save_seen_deals():
    with open(SEEN_FILE, "w") as file:
        json.dump(sorted(seen_deals), file)


save_seen_deals()

# API SETTINGS
HEADERS = {
    "Authorization": f"Api-Key {DATAGURU_KEY}",
    "Content-Type": "application/json"
}


def get_price(value):
    if value is None:
        return None

    if isinstance(value, dict):
        value = value.get("price")

    match = re.search(r"\d[\d,]*(?:\.\d{1,2})?", str(value))

    if not match:
        return None

    return float(match.group().replace(",", ""))


# SEARCH WALMART
def walmart_search(query):
    global daily_requests

    if daily_requests >= DAILY_REQUEST_LIMIT:
        print("DAILY API LIMIT REACHED - STOPPING SEARCH")
        return []

    # Count the request before sending it.
    daily_requests += 1
    save_daily_requests()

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


# SEND EMAIL ALERT
def send_alert(title, price, reason, link):
    message = EmailMessage()

    message["Subject"] = f"Walmart Deal Alert: {reason}"
    message["From"] = ALERT_EMAIL
    message["To"] = ALERT_EMAIL

    message.set_content(
        f"""WALMART DEAL FOUND!

Product: {title}
Price: ${price:.2f}
Deal: {reason}
Link: {link}

AI Price Hunter found this deal.
"""
    )

    with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
        server.login(ALERT_EMAIL, GMAIL_APP_PASSWORD)
        server.send_message(message)

    print("EMAIL ALERT SENT:", title)


# START THE BOT
print("AI PRICE HUNTER STARTING")
print("DAILY REQUESTS USED:", daily_requests, "/", DAILY_REQUEST_LIMIT)

total_deals = 0

for category in CATEGORIES:

    if daily_requests >= DAILY_REQUEST_LIMIT:
        print("DAILY API LIMIT REACHED - STOPPING ALL SEARCHES")
        break

    print("\nSEARCHING WALMART:", category)

    try:
        products = walmart_search(category)

        print("Products returned:", len(products))

        for product in products[:MAX_PRODUCTS_PER_CATEGORY]:

            title = product.get("title", "")
            price = get_price(product.get("current_price"))

            if not title or price is None or price < 0:
                continue

            link = product.get("canonicalUrl", "")

            if link.startswith("/"):
                link = "https://www.walmart.com" + link

            print("\nChecking:", title)
            print("Walmart price:", price)

            reason = None

            # PENNY DEAL DETECTION
            if 0 < price <= 0.01:
                reason = "PENNY DEAL"

            # ORIGINAL PRICE CHECK
            original = None

            for field in (
                "before_price",
                "original_price",
                "list_price",
                "was_price",
                "regular_price"
            ):
                original = get_price(product.get(field))

                if original is not None and original > 0:
                    break

            # DISCOUNT CALCULATION
            if original and price > 0:
                discount = ((original - price) / original) * 100

                print("Original price:", original)
                print("Discount:", round(discount, 2), "%")

                if discount >= DEAL_THRESHOLD and reason is None:
                    reason = "90% OR MORE BELOW ORIGINAL PRICE"

            # CHECK FOR QUALIFYING DEAL
            if reason:

                deal_id = str(
                    product.get("id") or link or title
                ).strip()

                if deal_id in seen_deals:
                    print("ALREADY ALERTED - SKIPPING:", title)

                else:
                    print("\nDEAL FOUND:", reason)

                    try:
                        send_alert(title, price, reason, link)

                        seen_deals.add(deal_id)
                        save_seen_deals()

                        total_deals += 1

                    except Exception as error:
                        print("EMAIL FAILED:", error)

    except Exception as error:
        print("WALMART SEARCH FAILED:", error)


print("\nAI PRICE HUNTER FINISHED")
print("DAILY REQUESTS USED:", daily_requests, "/", DAILY_REQUEST_LIMIT)
print("QUALIFYING DEALS:", total_deals)
