"""Use the running app like a person would, check it works, and take a screenshot.

    docker compose up --build -d
    pip install playwright && playwright install chromium
    python scripts/smoke_screenshot.py docs/dashboard.png

Creates a throwaway account with a random password and adds invented transactions.
"""
import json
import secrets
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta

from playwright.sync_api import sync_playwright

API, APP = "http://localhost:8080", "http://localhost:3000"
USUAL = [
    ("Green Basket", "Groceries", 42.10), ("City Metro", "Travel", 12.50),
    ("Corner Cafe", "Food", 9.80), ("Green Basket", "Groceries", 38.65),
    ("PowerGrid", "Utilities", 61.20), ("Book Nook", "Education", 24.00),
    ("Green Basket", "Groceries", 45.30), ("Corner Cafe", "Food", 11.40),
]


def post(path, body, token=None):
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    request = urllib.request.Request(API + path, json.dumps(body).encode(), headers)
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else "dashboard.png"
    name = "demo" + secrets.token_hex(3)
    account = {"username": name, "email": f"{name}@example.com", "password": secrets.token_urlsafe(16)}
    for attempt in range(60):
        try:
            auth = post("/api/auth/register", account)
            break
        except (urllib.error.URLError, ConnectionError):
            if attempt == 59:
                raise
            time.sleep(3)

    start = datetime.now().replace(hour=13, minute=0, second=0, microsecond=0) - timedelta(days=len(USUAL))
    for day, (merchant, category, amount) in enumerate(USUAL):
        post("/api/transactions", {"merchant": merchant, "category": category, "amount": amount,
             "transactionTime": (start + timedelta(days=day)).isoformat()}, auth["token"])

    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1400, "height": 1250})
        page.goto(APP)
        page.get_by_label("Username or email").fill(account["username"])
        page.get_by_label("Password").fill(account["password"])
        page.locator("form.auth-form button[type=submit]").click()
        page.get_by_text(f"{len(USUAL)} rows").wait_for()
        # Add an unusual payment through the form itself: large, and at 3 in the morning.
        page.get_by_label("Amount").fill("1850")
        page.locator("form.transaction-form select").select_option("Shopping")
        page.get_by_label("Merchant").fill("Unknown Electronics")
        page.locator("input[type=datetime-local]").fill(datetime.now().strftime("%Y-%m-%dT03:12"))
        page.locator("form.transaction-form button[type=submit]").click()
        page.get_by_text(f"{len(USUAL) + 1} rows").wait_for()
        page.wait_for_timeout(800)
        page.screenshot(path=out)
        row = page.locator("tbody tr", has_text="Unknown Electronics").inner_text()
        rows = page.locator("tbody").inner_text()
        browser.close()
    print(rows)
    assert "Review" in row, f"the unusual payment was not flagged: {row}"


if __name__ == "__main__":
    main()
