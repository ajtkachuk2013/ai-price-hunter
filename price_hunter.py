import os
import requests
import json

DATAGURU_KEY = os.environ["DATAGURU_KEY"]
COMPSNIPER_KEY = os.environ["COMPSNIPER_KEY"]

print("AI Price Hunter is starting...")

# Search Walmart
walmart = requests.post(
    "https://api.dataguru.cc/api/v1/walmart/search",
    headers={
        "Authorization": f"Api-Key {DATAGURU_KEY}",
        "Content-Type": "application/json"
    },
    json={"query": "Nintendo Switch"},
    timeout=60
)

walmart.raise_for_status()

# Search completed eBay sales
ebay = requests.get(
    "https://api.compsniper.com/v1/scrape",
    headers={
        "Authorization": f"Bearer {COMPSNIPER_KEY}"
    },
    params={
        "keyword": "Nintendo Switch",
        "count": 10,
        "ebaySite": "ebay.com"
    },
    timeout=60
)

ebay.raise_for_status()

print("Walmart results:")
print(json.dumps(walmart.json(), indent=2))

print("eBay sold results:")
print(json.dumps(ebay.json(), indent=2))
