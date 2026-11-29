
import os
import re
import requests
import statistics
from difflib import SequenceMatcher

DATAGURU_KEY = os.environ["DATAGURU_KEY"]

WALMART_QUERY = "Nintendo Switch"
MAX_PRODUCTS_TO_COMPARE = 5
DEAL_THRESHOLD = 95

print("AI Price Hunter is starting...")

headers = {
    "Authorization": f"Api-Key {DATAGURU_KEY}",
    "Content-Type": "application/json"
}


def get_price(value):
    if value is None:
        return None

    match = re.search(r"\d[\d,]*(?:\.\d{1,2})?", str(value))

    if not match:
        return None

    try:
        return float(match.group().replace(",", ""))
    except ValueError:
        return None


def normalize(text):
    return re.sub(r"[^a-z0-9]", "", str(text).lower())


# Search Walmart
print("Searching Walmart...")

walmart_response = requests.post(
    "https://api.dataguru.cc/api/v1/walmart/search",
    headers=headers,
    json={
        "query": WALMART_QUERY,
        "location": "US",
        "page": 1
    },
    timeout=60
)

walmart_response.raise_for_status()
walmart_data = walmart_response.json()

products = []

for group in walmart_data.get("search_results", []):
    for item in group.get("item", []):
        products.append(item)

print(f"Walmart products found: {len(products)}")

# Compare only a limited number to control API costs
deals_found = 0

for product in products[:MAX_PRODUCTS_TO_COMPARE]:

    title = product.get("title", "")
    walmart_price = get_price(
        product.get("priceInfo", {}).get("itemPrice")
    )

    if not title or walmart_price is None or walmart_price <= 0:
        continue

    print(f"\nChecking: {title}")

    # Search Google Shopping
    shopping_response = requests.post(
        "https://api.dataguru.cc/api/v1/google/shopping",
        headers=headers,
        json={
            "query": title,
            "country": "us",
            "language": "en",
            "num_results": 20
        },
        timeout=60
    )

    shopping_response.raise_for_status()
    shopping_data = shopping_response.json()

    competitor_prices = []

    for result in shopping_data.get("data", []):

        feed = result.get("product_feed", {})

        retailer = str(
            feed.get("seller_store_name", "")
        ).lower()

        # Exclude Amazon and Walmart
        if "amazon" in retailer or "walmart" in retailer:
            continue

        other_title = feed.get("product_title", "")

        similarity = SequenceMatcher(
            None,
            normalize(title),
            normalize(other_title)
        ).ratio()

        # Avoid comparing obviously different products
        if similarity < 0.50:
            continue

        price = get_price(feed.get("base_price"))

        if price is not None and price > 0:
            competitor_prices.append(price)

    if not competitor_prices:
        print("Not enough matching retailer prices. Skipping.")
        continue

    average_price = statistics.mean(competitor_prices)

    discount = (
        (average_price - walmart_price) / average_price
    ) * 100

    # Only flag deals 95% or more below average
    if discount >= DEAL_THRESHOLD:

        deals_found += 1

        print("\n*** EXTREME DEAL FOUND! ***")
        print("Product:", title)
        print("Walmart price: $", round(walmart_price, 2))
        print("Average other retailers: $", round(average_price, 2))
        print("Discount:", round(discount, 2), "%")
        print("Walmart link:",
              "https://www.walmart.com" +
              product.get("canonicalUrl", ""))

        if walmart_price <= 0.05:
            print("*** PENNY DEAL ALERT! ***")

    else:
        print("Not a 95% deal. Ignored.")

print("\nAI Price Hunter finished.")
print("Qualifying deals found:", deals_found)
