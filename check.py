import os
import sys
import requests

# ==========================================
# CONFIGURATION — EDIT THESE VALUES
# ==========================================
PRODUCT_ID = "E470187-000"   # From URL: .../products/E470187-000/
MAX_PRICE = 999.00           # Temporarily high for testing; change to your target price (e.g., 79.90)
TARGET_SIZE = "XS"
TARGET_COLORS = None         # None = check ALL colors automatically (or e.g. {"38", "01", "07", "15"})
PRICE_GROUP = "00"
# ==========================================

API_URL = f"https://www.uniqlo.com/my/api/commerce/v5/en/products/{PRODUCT_ID}/price-groups/{PRICE_GROUP}/l2s"
PRODUCT_URL = f"https://www.uniqlo.com/my/en/products/{PRODUCT_ID}/"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Accept": "application/json",
    "Referer": PRODUCT_URL,
}


def set_github_output(name: str, value: str):
    output_file = os.environ.get("GITHUB_OUTPUT")
    if output_file:
        with open(output_file, "a", encoding="utf-8") as f:
            if "\n" in value:
                delimiter = "EOF_DELIM"
                f.write(f"{name}<<{delimiter}\n{value}\n{delimiter}\n")
            else:
                f.write(f"{name}={value}\n")


def write_job_summary(prices_only: list[str]):
    summary_file = os.environ.get("GITHUB_STEP_SUMMARY")
    if not summary_file:
        return

    with open(summary_file, "a", encoding="utf-8") as f:
        if prices_only:
            f.write("\n".join(prices_only) + "\n")
        else:
            f.write("N/A\n")


def check_variants():
    response = requests.get(API_URL, headers=HEADERS, timeout=15)
    response.raise_for_status()
    data = response.json()

    result = data.get("result", {})
    l2s = result.get("l2s", [])
    prices = result.get("prices", {})
    stocks = result.get("stocks", {})

    matches = []
    prices_only = []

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
        raw_price = (promo or base).get("value")

        if raw_price is not None:
            price_val = float(raw_price)
            price_num = f"{price_val:.2f}"
            is_match = in_stock and price_val <= MAX_PRICE
        else:
            price_num = "N/A"
            is_match = False

        print(f"Checked {color_code} {color_name} ({size_name}): RM{price_num} | {stock_status}")
        prices_only.append(price_num)

        if is_match:
            matches.append(
                f"- **{color_code} {color_name}** (Size `{size_name}`): **RM{price_num}** (`{stock_status}`)"
            )

    write_job_summary(prices_only)
    return matches


if __name__ == "__main__":
    deals = check_variants()
    if deals:
        print("\n=== PRICE DROP & IN STOCK ===")
        print("\n".join(deals))
        issue_body = (
            f"The following `{TARGET_SIZE}` variants for **{PRODUCT_ID}** are in stock at or below **RM{MAX_PRICE:.2f}**:\n\n"
            + "\n".join(deals)
            + f"\n\n[Open on Uniqlo Malaysia]({PRODUCT_URL})"
        )
        set_github_output("deal_found", "true")
        set_github_output("issue_title", f"Uniqlo Price Drop: {PRODUCT_ID} ({TARGET_SIZE}) <= RM{MAX_PRICE:.2f}")
        set_github_output("issue_body", issue_body)
    else:
        print(f"\nNo matching {TARGET_SIZE} variants in stock under target price.")
        set_github_output("deal_found", "false")

    sys.exit(0)
