import os
import json
import requests

# ==========================================
# CONFIGURATION — EDIT THESE VALUES
# ==========================================
PRODUCT_ID = "E470187-000"   # Paste any Uniqlo MY product code from the URL
MAX_PRICE = 999.00           # Set your target price in RM (change back to e.g. 79.90 after testing)
TARGET_SIZE = "002"          # "002" = XS, "003" = S, "004" = M, "005" = L
TARGET_COLORS = None         # None = check ALL colors automatically
PRICE_GROUP = "00"
# ==========================================

API_URL = (
    f"https://www.uniqlo.com/my/api/commerce/v5/en/products/{PRODUCT_ID}"
    f"/price-groups/{PRICE_GROUP}/l2s"
    f"?withPrices=true&withStocks=true&includePreviousPrice=false&withMemberPricing=true&httpFailure=true"
)

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Accept": "application/json",
    "Origin": "https://www.uniqlo.com",
    "Referer": f"https://www.uniqlo.com/my/en/products/{PRODUCT_ID}/",
    "x-fr-clientid": "uq.my.web-spa",
}

COLOR_NAMES = {
    "38": "DARK BROWN",
    "01": "OFF WHITE",
    "07": "GRAY",
    "15": "RED",
}


def write_job_summary(lines):
    summary_path = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary_path:
        with open(summary_path, "a", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")


def set_github_output(name, value):
    output_path = os.environ.get("GITHUB_OUTPUT")
    if output_path:
        with open(output_path, "a", encoding="utf-8") as f:
            f.write(f"{name}<<EOF\n{value}\nEOF\n")


def extract_price(price_obj):
    if not isinstance(price_obj, dict):
        return None
    guest = price_obj.get("guest") if isinstance(price_obj.get("guest"), dict) else price_obj
    promo = guest.get("promo")
    if isinstance(promo, dict) and promo.get("value") is not None:
        return promo.get("value")
    base = guest.get("base")
    if isinstance(base, dict) and base.get("value") is not None:
        return base.get("value")
    return None


def check_variants():
    response = requests.get(API_URL, headers=HEADERS, timeout=15)
    response.raise_for_status()
    data = response.json()

    result = data.get("result") or {}
    l2s = result.get("l2s") or []
    prices = result.get("prices") or {}
    stocks = result.get("stocks") or {}

    matches = []
    summary_lines = []

    for item in l2s:
        l2_id = str(item.get("l2Id", ""))
        color_info = item.get("color") or {}
        size_info = item.get("size") or {}

        color_code = str(color_info.get("displayCode", "")).strip()
        color_name = color_info.get("name") or COLOR_NAMES.get(color_code, "Unknown")
        size_code = str(size_info.get("displayCode", "")).strip()

        if size_code != TARGET_SIZE:
            continue
        if TARGET_COLORS and color_code not in TARGET_COLORS:
            continue

        stock_obj = stocks.get(l2_id, {}) if isinstance(stocks, dict) else (item.get("stock") or {})
        stock_status = stock_obj.get("statusCode", "")
        in_stock = stock_status in ("IN_STOCK", "LOW_STOCK")

        price_obj = prices.get(l2_id, {}) if isinstance(prices, dict) else (item.get("price") or {})
        current_price = extract_price(price_obj)

        price_str = f"{float(current_price):.2f}" if current_price is not None else "N/A"
        summary_lines.append(price_str)

        print(f"Checked {color_code} {color_name} (XS / {size_code}): RM{price_str} | {stock_status}")

        if in_stock and current_price is not None and float(current_price) <= MAX_PRICE:
            direct_url = (
                f"https://www.uniqlo.com/my/en/products/{PRODUCT_ID}/{PRICE_GROUP}"
                f"?colorDisplayCode={color_code}&sizeDisplayCode={size_code}"
            )
            matches.append(
                f"- **{color_code} {color_name}** (XS): **RM{price_str}** (`{stock_status}`) — [Buy Direct]({direct_url})"
            )

    if not summary_lines:
        summary_lines.append("N/A")

    write_job_summary(summary_lines)
    return matches


if __name__ == "__main__":
    deals = check_variants()
    if deals:
        title = f"Uniqlo Price Drop: {PRODUCT_ID} (XS) under RM{MAX_PRICE:.2f}"
        body = (
            f"### Uniqlo Price Drop Alert!\n\n"
            f"The following variants for **{PRODUCT_ID}** (Size **XS**) are in stock at or below **RM{MAX_PRICE:.2f}**:\n\n"
            + "\n".join(deals)
        )
        print("\n=== DEAL FOUND ===")
        print(title)
        print(body)
        set_github_output("deal_found", "true")
        set_github_output("deal_title", title)
        set_github_output("deal_body", body)
    else:
        print("\nNo matching XS variants in stock under target price.")
        set_github_output("deal_found", "false")
        set_github_output("deal_title", "")
        set_github_output("deal_body", "")
