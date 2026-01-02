import re
import time
import requests
import pandas as pd
from bs4 import BeautifulSoup
from urllib.parse import urljoin


BASE_URL = "https://propertyhub.in.th"
START_PATH = "/en/condo-for-rent/bts-phaya-thai"  # Change the url end to closest station for property scraping e.g 'bts-phaya-thai' or 'bts-sanam-pao
MAX_PAGES = 10  # Specify max pages to scrape

headers = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/120.0 Safari/537.36"
}

def scrape_page(page: int) -> list[dict]:
    url = f"{BASE_URL}{START_PATH}?page={page}"
    r = requests.get(url, headers=headers, timeout=30)
    r.raise_for_status()
    soup = BeautifulSoup(r.text, "html.parser")

    containers = soup.select(".hwrlNi")
    print(f"Page {page}: found {len(containers)} containers")

    rows = []
    for container in containers:
        details = {"page": page}

        # Title + listing url (more stable than hashed classes)
        a = container.select_one('a[href*="/en/listings/"]')
        if a:
            details["title"] = a.get_text(strip=True)
            details["listing_url"] = urljoin(BASE_URL, a.get("href"))

        # Project name (if present)
        proj = container.select_one('a[href*="/en/condo-for-rent/project-"]')
        if proj:
            details["project"] = proj.get_text(strip=True)
            details["project_url"] = urljoin(BASE_URL, proj.get("href"))

        # Date (this class might change; keep as optional)
        dt = container.select_one("span.sc-5fg8ty-14")
        if dt:
            details["posted_at"] = dt.get_text(strip=True)

        # --- Key–value extraction loop (your strategy) ---
        for div in container.select("div"):
            desc = div.select_one("span.desc")
            if desc:
                key = desc.get_text(strip=True).lower().replace(" ", "_")
                value = div.get_text(" ", strip=True).replace(desc.get_text(strip=True), "").strip()
                details[key] = value

        rows.append(details)

    return rows

# --------- scrape multiple pages ----------
all_rows = []

for page in range(1, MAX_PAGES + 1):
    page_rows = scrape_page(page)

    # Stop if no results (likely past last page)
    if not page_rows:
        break

    all_rows.extend(page_rows)
    time.sleep(1)  # be polite

df = pd.DataFrame(all_rows)

# --------- optional: clean common fields ----------
# "rental" might look like: "25,000THB/month"
if "rental" in df.columns:
    df["rental_price_thb"] = (
        df["rental"].astype(str)
        .str.extract(r"([\d,]+)")[0]
        .str.replace(",", "", regex=False)
        .astype("Int64")
    )

# "room_size" might look like: "27.0m2" or "27.0 m²"
if "room_size" in df.columns:
    df["room_size_sqm"] = (
        df["room_size"].astype(str)
        .str.extract(r"([\d.]+)")[0]
        .astype(float)
    )

# "unit_type" might look like: "1 Bedroom"
if "unit_type" in df.columns:
    df["bedrooms"] = (
        df["unit_type"].astype(str)
        .str.extract(r"(\d+)")[0]
        .astype("Int64")
    )

# "floor" might look like: "26th"
if "floor" in df.columns:
    df["floor_num"] = (
        df["floor"].astype(str)
        .str.extract(r"(\d+)")[0]
        .astype("Int64")
    )

print("\nDone.")
print("Rows:", len(df))
print("Columns:", df.columns.tolist())
df.to_csv("scraped_condo_properties.csv", index=False)
print(df.head(5))




