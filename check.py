import sys
import requests

# ==========================================
# CONFIGURATION — EDIT THESE VALUES
# ==========================================
PRODUCT_ID = "E470187-000"   # From URL: .../products/E470187-000/
MAX_PRICE = 999.00           # Temporarily set high for testing (change to your target RM price after)
TARGET_SIZE = "XS"
TARGET_COLORS = None         # None = check ALL colors automatically (or use {"38", "01", "07", "15"})
PRICE_GROUP = "00"
# ==========================================

API_URL = f"https://www.uniqlo.com/my/api/commerce/v5/en/products/{PRODUCT_ID}/price-groups/{PRICE_GROUP}/l2s"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Accept": "application/json",
    "Referer": f"https://www.uniqlo.com/my/en/products/{PRODUCT_ID}/",
}

def check_variants():
    response = requests.get(API_URL, headers=HEADERS, timeout=15)
    response.raise_for_status()
    data = response.json()

    result = data.get("result", {})
    l2s = result.get("l2s", [])
    prices = result.get("prices", {})
    stocks = result.get("stocks", {})

    matches = []

    for item in l2s:
        l2_id = item.get("l2Id")
        color_info = item.get("color", {})
        size_info = item.get("size", {})

        color_code = str(color_info.get("displayCode", ""))
        color_name = color_info.get("name", "Unknown")
        size_name = size_info.get("name", "")

        if size_name != TARGET_SIZE:
            continue
        if TARGET_COLORS and color_code not in TARGET_COLORS:
            continue

        stock_status = stocks.get(l2_id, {}).get("statusCode", "")
        in_stock = stock_status in ("IN_STOCK", "LOW_STOCK")

        price_obj = prices.get(l2_id, {})
        promo = price_obj.get("promo")
        base = price_obj.get("base", {})
        current_price = (promo or base).get("value")

        print(f"Checked {color_code} {color_name} ({size_name}): RM{current_price} | {stock_status}")

        if in_stock and current_price is not None and float(current_price) <= MAX_PRICE:
            matches.append(
                f"• {color_code} {color_name} ({size_name}): RM{float(current_price):.2f} [{stock_status}]"
            )

    return matches

if __name__ == "__main__":
    deals = check_variants()
    if deals:
        print("\n=== PRICE DROP & IN STOCK ===")
        print("\n".join(deals))
        print(f"Link: https://www.uniqlo.com/my/en/products/{PRODUCT_ID}/")
        sys.exit(1)
    else:
        print("\nNo matching XS variants in stock under target price.")
        sys.exit(0)
