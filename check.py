import os
import json
import requests

# ==========================================
# CONFIGURATION — EDIT THESE VALUES
# ==========================================
PRODUCT_ID = "E470187-000"   # Paste any Uniqlo MY product code from the URL
MAX_PRICE = 999.00           # Set your target price in RM (currently 999.00 for testing)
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
    "Referer": f"https://www.uniqlo.com/my/en/products/{PRODUCT_ID}/{PRICE_GROUP}",
    "x-fr-clientid": "uq.my.web-spa",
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


def check_variants():
    response = requests.get(API_URL, headers=HEADERS, timeout=15)
    if not response.ok:
        print(f"API Error {response.status_code}: {response.text}")
        response.raise_for_status()

    data = response.json()
    result = data.get("result", {})
    l2s = result.get("l2s", [])
    prices = result.get("prices", {})
    stocks = result.get("stocks", {})

    matches = []
    summary_lines = []

    for item in l2s:
        l2_id = str(item.get("l2Id", ""))
        color_info = item.get("color", {})
        size_info = item.get("size", {})

        color_code = str(color_info.get("displayCode", "")).strip()
        color_name = color_info.get("name", "Unknown")
        size_code = str(size_info.get("displayCode", "")).strip()
        size_name = size_info.get("name", TARGET_SIZE)

        if size_code != TARGET_SIZE:
            continue
        if TARGET_COLORS and color_code not in TARGET_COLORS:
            continue

        # Extract stock status
        stock_obj = stocks.get(l2_id, {}) if isinstance(stocks, dict) else item.get("stock", {})
        stock_status = stock_obj.get("statusCode", "")
        in_stock = stock_status in ("IN_STOCK", "LOW_STOCK")

        # Extract active price (promo price if available, otherwise base price)
        price_obj = prices.get(l2_id, {}) if isinstance(prices, dict) else item.get("price", {})
        promo = price_obj.get("promo")
        base = price_obj.get("base", {})
        current_price = (promo or base).get("value")

        price_str = f"{float(current_price):.2f}" if current_price is not None else "N/A"
        summary_lines.append(price_str)

        print(f"Checked {color_code} {color_name} ({size_name}/{size_code}): RM{price_str} | {stock_status}")

        if in_stock and current_price is not None and float(current_price) <= MAX_PRICE:
            direct_url = (
                f"https://www.uniqlo.com/my/en/products/{PRODUCT_ID}/{PRICE_GROUP}"
                f"?colorDisplayCode={color_code}&sizeDisplayCode={size_code}"
            )
            matches.append(
                f"- **{color_code} {color_name}** (Size {size_name}): **RM{price_str}** (`{stock_status}`) — [Buy Direct]({direct_url})"
            )

    if not summary_lines:
        print("DEBUG — No items matched. Sample API keys:", list(result.keys()))
        if l2s:
            print("DEBUG — First l2 item:", json.dumps(l2s[0], indent=2))
        summary_lines.append("N/A")

    write_job_summary(summary_lines)
    return matches


if __name__ == "__main__":
    deals = check_variants()
    if deals:
        deal_text = (
            f"### Uniqlo Price Drop Alert!\n\n"
            f"The following variants for **{PRODUCT_ID}** (Size **XS / {TARGET_SIZE}**) are in stock at or below **RM{MAX_PRICE:.2f}**:\n\n"
            + "\n".join(deals)
        )
        set_github_output("deal_found", "true")
        set_github_output("deal_title", f"Uniqlo Price Drop: {PRODUCT_ID} (XS) under RM{MAX_PRICE:.2f}")
        set_github_output("deal_body", deal_text)
    else:
        set_github_output("deal_found", "false")
