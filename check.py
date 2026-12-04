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

def extract_price(price_obj):
    if not isinstance(price_obj, dict):
        return None
    # Uniqlo MY v5 wraps prices inside "guest" (and optionally "member")
    tier = price_obj.get("guest") if isinstance(price_obj.get("guest"), dict) else price_obj
    promo = tier.get("promo")
    base = tier.get("base")
    for candidate in (promo, base):
        if isinstance(candidate, dict) and candidate.get("value") is not None:
            return float(candidate["value"])
        if isinstance(candidate, (int, float)):
            return float(candidate)
    return None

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
        print(f"API Error {response.status_code}: {response.text[:500]}")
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
        size_code = str(size_info.get("displayCode", "")).strip()

        if size_code != TARGET_SIZE:
            continue
        if TARGET_COLORS and color_code not in TARGET_COLORS:
            continue

        stock_obj = stocks.get(l2_id, {}) if isinstance(stocks, dict) else item.get("stock", {})
        stock_status = stock_obj.get("statusCode", "")
        qty = stock_obj.get("quantity", "?")
        in_stock = stock_status in ("IN_STOCK", "LOW_STOCK")

        price_obj = prices.get(l2_id, {}) if isinstance(prices, dict) else item.get("price", {})
        current_price = extract_price(price_obj)

        price_str = f"{current_price:.2f}" if current_price is not None else "N/A"
        summary_lines.append(price_str)

        print(f"Checked Color {color_code} (Size {size_code}): RM{price_str} | {stock_status} (qty: {qty})")

        if in_stock and current_price is not None and current_price <= MAX_PRICE:
            direct_url = (
                f"https://www.uniqlo.com/my/en/products/{PRODUCT_ID}/{PRICE_GROUP}"
                f"?colorDisplayCode={color_code}&sizeDisplayCode={size_code}"
            )
            matches.append(
                f"- **Color {color_code}** (Size XS / `{size_code}`): **RM{price_str}** (`{stock_status}`, qty: {qty}) — [Buy Direct]({direct_url})"
            )

    if not summary_lines:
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
