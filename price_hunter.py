
import os
import re
import time
import requests
import statistics
from difflib import SequenceMatcher

DATAGURU_KEY = os.environ["DATAGURU_KEY"]

HEADERS = {
    "Authorization": f"Api-Key {DATAGURU_KEY}",
    "Content-Type": "application/json"
}

CATEGORIES = ["electronics clearance"]

DEAL_THRESHOLD = 95
MAX_PRODUCTS_PER_CATEGORY = 1
MIN_COMPETITORS = 3

print("AI PRICE HUNTER STARTING")


def get_price(value):
    if value is None:
        return None

    if isinstance(value, dict):
        value = value.get("price")

    match = re.search(r"\d[\d,]*(?:\.\d{1,2})?", str(value))

    if not match:
        return None

    return float(match.group().replace(",", ""))


def normalize(value):
    return re.sub(r"[^a-z0-9]", "", str(value).lower())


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


def shopping_search(title):
    for attempt in range(3):
        try:
            response = requests.post(
                "https://api.dataguru.cc/api/v1/public/google/shopping",
                headers=HEADERS,
                json={
                    "query": title,
                    "country": "us",
                    "language": "en",
                    "num_results": 20
                },
                timeout=60
            )

            response.raise_for_status()
            data = response.json()

            return data.get("data", [])

        except requests.RequestException as error:
            print(
                "Google Shopping attempt",
                attempt + 1,
                "failed:",
                error
            )

            if attempt == 2:
                raise

            time.sleep(5)


def compare_prices(title, walmart_price):
    results = shopping_search(title)
    competitor_prices = []

    for result in results:
        feed = result.get("product_feed", {})

        retailer = str(
            feed.get("seller_store_name", "")
        ).lower()

        if "amazon" in retailer or "walmart" in retailer:
            continue

        other_title = feed.get("product_title", "")

        similarity = SequenceMatcher(
            None,
            normalize(title),
            normalize(other_title)
        ).ratio()

        if similarity < 0.85:
            continue

        price = get_price(feed.get("base_price"))

        if price is not None and price > 0:
            competitor_prices.append(price)

    if len(competitor_prices) < MIN_COMPETITORS:
        print("Not enough matching retailers. Skipping.")
        return False

    average = statistics.mean(competitor_prices)
    discount = ((average - walmart_price) / average) * 100

    print("COMPETITOR PRICES:", competitor_prices)
    print("COMPETITOR AVERAGE: $", round(average, 2))
    print("DISCOUNT:", round(discount, 2), "%")

    if discount >= DEAL_THRESHOLD:
        print("\nEXTREME DEAL FOUND!")
        print("PRODUCT:", title)
        print("WALMART PRICE: $", walmart_price)

        if walmart_price <= 0.05:
            print("PENNY DEAL ALERT!")

        return True

    print("Not a qualifying deal.")
    return False


total_deals = 0

for category in CATEGORIES:
    print("\nSEARCHING CATEGORY:", category)

    try:
        products = walmart_search(category)
        print("Products returned:", len(products))

        if products:
            print(
                "FIRST PRODUCT CURRENT PRICE:",
                products[0].get("current_price")
            )

        checked = 0

        for product in products:
            if checked >= MAX_PRODUCTS_PER_CATEGORY:
                break

            title = product.get("title", "")
            price = get_price(product.get("current_price"))

            if not title or price is None or price <= 0:
                continue

            checked += 1

            print("\nChecking:", title)
            print("Walmart price:", price)

            try:
                if compare_prices(title, price):
                    total_deals += 1

                    link = product.get("canonicalUrl", "")

                    if link.startswith("/"):
                        link = "https://www.walmart.com" + link

                    print("PRODUCT LINK:", link)

            except requests.RequestException as error:
                print("Comparison failed:", error)

    except requests.RequestException as error:
        print("Walmart search failed:", error)


print("\nAI PRICE HUNTER FINISHED")
print("QUALIFYING DEALS:", total_deals)
