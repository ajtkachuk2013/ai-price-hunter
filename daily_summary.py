
import os
import json
import smtplib
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo
from email.message import EmailMessage

ET = ZoneInfo("America/New_York")

EMAIL = os.environ["ALERT_EMAIL"]
APP_PASSWORD = os.environ["GMAIL_APP_PASSWORD"]


def load_json(path, fallback):
    try:
        return json.loads(Path(path).read_text())
    except (FileNotFoundError, json.JSONDecodeError, OSError):
        return fallback


def send_email(subject, body):
    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = EMAIL
    message["To"] = EMAIL
    message.set_content(body)

    with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
        server.login(EMAIL, APP_PASSWORD)
        server.send_message(message)


def main():
    today = datetime.now(ET).date().isoformat()

    history = load_json("deal_history.json", [])
    requests = load_json("daily_requests.json", {})

    todays_deals = [
        deal for deal in history
        if str(deal.get("found_at_et", "")).startswith(today)
    ]

    ranked = sorted(
        [
            deal for deal in todays_deals
            if deal.get("discount_percent") is not None
        ],
        key=lambda deal: deal["discount_percent"],
        reverse=True
    )

    lines = [
        "AI PRICE HUNTER — DAILY REPORT",
        f"Date: {today} (Eastern Time)",
        f"API requests used: {requests.get('count', 0) if requests.get('date') == today else 0}/20",
        f"New deals recorded today: {len(todays_deals)}",
        ""
    ]

    if not todays_deals:
        lines.append("No qualifying Walmart deals were recorded today.")
    else:
        lines.append("TODAY'S DEALS:")

        for deal in ranked[:20]:
            discount = deal["discount_percent"]

            lines.append("")
            lines.append(deal["title"])
            lines.append(f"Price: ${deal['price']:.2f}")
            lines.append(f"Discount: {discount:.2f}%")
            lines.append(deal.get("url") or "No product link available")

        penny_deals = [
            deal for deal in todays_deals
            if deal.get("reason") == "PENNY DEAL"
        ]

        lines.append("")
        lines.append(f"Penny deals found: {len(penny_deals)}")

    lines.extend([
        "",
        "This report covers products returned by the Walmart category searches.",
        "Original prices are supplied by the search provider and are not independently verified."
    ])

    send_email(
        f"AI Price Hunter Daily Summary — {today}",
        "\n".join(lines)
    )

    print("DAILY GMAIL SUMMARY SENT")


if __name__ == "__main__":
    main()
