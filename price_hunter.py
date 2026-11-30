SEEN_FILE = "seen_deals.json"

try:
    with open(SEEN_FILE, "r") as file:
        seen_deals = set(json.load(file))
except (FileNotFoundError, json.JSONDecodeError):
    seen_deals = set()

def save_seen_deals():
    with open(SEEN_FILE, "w") as file:
        json.dump(sorted(seen_deals), file)
import json
import os
import re
import smtplib
import requests
from email.message import EmailMessage

DATAGURU_KEY = os.environ["DATAGURU_KEY"]
ALERT_EMAIL = os.environ["ALERT_EMAIL"]
GMAIL_APP_PASSWORD = os.environ["GMAIL_APP_PASSWORD"]

CATEGORIES = [
    "electronics clearance",
    "toys clearance",
    "home and kitchen clearance",
    "appliances clearance",
    "clothing clearance"
]
MAX_PRODUCTS_PER_CATEGORY = 50
DEAL_THRESHOLD = 95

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

def walmart_search(query):
    response = requests.post(
        "https://api.dataguru.cc/api/v1/walmart/search",
        headers=HEADERS,
        json={"query": query, "location": "US", "page": 1},
        timeout=60
    )
    response.raise_for_status()
    data = response.json()

    products = []
    for group in data.get("search_results", []):
        products.extend(group.get("item", []))
    return products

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

print("AI PRICE HUNTER STARTING")

total_deals = 0

for category in CATEGORIES:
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
            print("AVAILABLE PRICE FIELDS:", list(product.keys()))
            print("BEFORE PRICE VALUE:", product.get("before_price"))
            reason = None

            if price <= 0.01:
                reason = "PENNY DEAL"

            # Check common original/list price fields when available.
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

                       if original and price > 0:
                discount = ((original - price) / original) * 100
                print("Original price:", original)
                print("Discount:", round(discount, 2), "%")

                if discount >= DEAL_THRESHOLD:
                    reason = "95% OR MORE BELOW ORIGINAL PRICE"

            if reason:
                deal_id = str(product.get("id") or link or title).strip()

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
                        print("EMAIL FAILED:", error)            if original and price > 0:
                discount = ((original - price) / original) * 100
                print("Original price:", original)
                print("Discount:", round(discount, 2), "%")

                if discount >= DEAL_THRESHOLD:
                    reason = "95% OR MORE BELOW ORIGINAL PRICE"

            if reason:
                deal_id = str(product.get("id") or link or title).strip()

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
print("QUALIFYING DEALS:", total_deals)
