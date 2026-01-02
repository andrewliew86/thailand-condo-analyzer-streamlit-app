import time
from urllib.parse import urljoin

import altair as alt
import pandas as pd
import requests
import streamlit as st
from bs4 import BeautifulSoup

# -----------------------------
# Config
# -----------------------------
BASE_URL = "https://propertyhub.in.th"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0 Safari/537.36"
    )
}

# Altair renders better with a higher row limit
alt.data_transformers.disable_max_rows()

# -----------------------------
# Scraper
# -----------------------------
def scrape_page(start_path: str, page: int, timeout: int = 30) -> list[dict]:
    url = f"{BASE_URL}{start_path}?page={page}"
    r = requests.get(url, headers=HEADERS, timeout=timeout)
    r.raise_for_status()
    soup = BeautifulSoup(r.text, "html.parser")

    containers = soup.select(".hwrlNi")
    rows = []

    for container in containers:
        details = {"page": page, "search_url": url}

        # title + listing url
        a = container.select_one('a[href*="/en/listings/"]')
        if a:
            details["title"] = a.get_text(strip=True)
            details["listing_url"] = urljoin(BASE_URL, a.get("href"))

        # project
        proj = container.select_one('a[href*="/en/condo-for-rent/project-"]')
        if proj:
            details["project"] = proj.get_text(strip=True)
            details["project_url"] = urljoin(BASE_URL, proj.get("href"))

        # key-value extraction
        for div in container.select("div"):
            desc = div.select_one("span.desc")
            if desc:
                key = desc.get_text(strip=True).lower().replace(" ", "_")
                value = div.get_text(" ", strip=True).replace(desc.get_text(strip=True), "").strip()
                details[key] = value

        rows.append(details)

    return rows


def clean_df(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()

    # rental -> rental_price_thb
    if "rental" in df.columns:
        df["rental_price_thb"] = (
            df["rental"].astype(str)
            .str.extract(r"([\d,]+)")[0]
            .str.replace(",", "", regex=False)
        )
        df["rental_price_thb"] = pd.to_numeric(df["rental_price_thb"], errors="coerce")

    # room_size -> room_size_sqm
    if "room_size" in df.columns:
        df["room_size_sqm"] = df["room_size"].astype(str).str.extract(r"([\d.]+)")[0]
        df["room_size_sqm"] = pd.to_numeric(df["room_size_sqm"], errors="coerce")

    # unit_type -> bedrooms
    if "unit_type" in df.columns:
        df["bedrooms"] = df["unit_type"].astype(str).str.extract(r"(\d+)")[0]
        df["bedrooms"] = pd.to_numeric(df["bedrooms"], errors="coerce")

    # price_per_sqm
    if {"rental_price_thb", "room_size_sqm"} <= set(df.columns):
        df["price_per_sqm"] = df["rental_price_thb"] / df["room_size_sqm"]

    # de-dupe if possible
    if "listing_url" in df.columns:
        df = df.drop_duplicates(subset=["listing_url"])

    return df


def safe_median(series: pd.Series):
    s = series.dropna()
    if s.empty:
        return None
    return float(s.median())


# -----------------------------
# Altair chart helpers
# -----------------------------
def boxplot_bedrooms_vs_price(df: pd.DataFrame) -> alt.Chart:
    plot_df = df.dropna(subset=["bedrooms", "rental_price_thb"]).copy()
    plot_df["bedrooms_cat"] = plot_df["bedrooms"].astype(int).astype(str)

    chart = (
        alt.Chart(plot_df)
        .mark_boxplot(extent=1.5)
        .encode(
            x=alt.X("bedrooms_cat:O", title="Bedrooms"),
            y=alt.Y("rental_price_thb:Q", title="Rental price (THB/month)"),
            tooltip=[
                alt.Tooltip("bedrooms:Q", title="Bedrooms"),
                alt.Tooltip("rental_price_thb:Q", title="Price (THB)", format=",.0f"),
            ],
        )
        .properties(height=380)
    )
    return chart


def scatter_size_vs_price(df: pd.DataFrame, add_trendline: bool = True) -> alt.Chart:
    plot_df = df.dropna(subset=["room_size_sqm", "rental_price_thb"]).copy()

    base = (
        alt.Chart(plot_df)
        .mark_circle(opacity=0.55)
        .encode(
            x=alt.X("room_size_sqm:Q", title="Room size (sqm)"),
            y=alt.Y("rental_price_thb:Q", title="Rental price (THB/month)"),
            tooltip=[
                alt.Tooltip("room_size_sqm:Q", title="Size (sqm)", format=",.1f"),
                alt.Tooltip("rental_price_thb:Q", title="Price (THB)", format=",.0f"),
                alt.Tooltip("unit_type:N", title="Unit type"),
                alt.Tooltip("project:N", title="Project"),
            ],
        )
        .properties(height=380)
    )

    if add_trendline and len(plot_df) >= 3:
        trend = base.transform_regression("room_size_sqm", "rental_price_thb").mark_line()
        return base + trend

    return base


def hist_numeric(df: pd.DataFrame, col: str, title: str, bin_max_quantile: float = 0.95, bins: int = 30) -> alt.Chart:
    s = df[col].dropna()
    if s.empty:
        return alt.Chart(pd.DataFrame({"x": [], "count": []})).mark_bar()

    cap = s.quantile(bin_max_quantile)
    plot_df = df[[col]].dropna().copy()
    plot_df[col] = plot_df[col].clip(upper=cap)

    chart = (
        alt.Chart(plot_df)
        .mark_bar()
        .encode(
            x=alt.X(f"{col}:Q", bin=alt.Bin(maxbins=bins), title=title),
            y=alt.Y("count():Q", title="Count"),
            tooltip=[alt.Tooltip("count():Q", title="Count")],
        )
        .properties(height=320)
    )
    return chart


def bar_counts(df: pd.DataFrame, col: str, title: str, top_n: int = 15) -> alt.Chart:
    plot_df = (
        df[col]
        .fillna("Unknown")
        .astype(str)
        .value_counts()
        .head(top_n)
        .reset_index()
    )
    plot_df.columns = [col, "count"]

    chart = (
        alt.Chart(plot_df)
        .mark_bar()
        .encode(
            y=alt.Y(f"{col}:N", sort="-x", title=None),
            x=alt.X("count:Q", title="Count"),
            tooltip=[alt.Tooltip(col, title=title), alt.Tooltip("count:Q", title="Count")],
        )
        .properties(height=380, title=title)
    )
    return chart


# -----------------------------
# Streamlit UI
# -----------------------------
st.set_page_config(page_title="Thailand condo analysis", layout="wide")
st.title("🏙️ Thailand condo data analyer and scraper")
st.write(
    "This app allows you to scrape and analyze condo rental listings in Thailand using data from PropertyHub."
    " You can customize scraping settings, visualize data, and download the results."
)
with st.sidebar:
    st.header("Scraping settings")

    station_slug = st.text_input(
        "Nearest BTS station (get code from PropertyHub website)",
        value="bts-phaya-thai",
        help="Examples: bts-phaya-thai, bts-sanam-pao",
    )

    start_path = f"/en/condo-for-rent/{station_slug.strip()}"
    max_pages = st.number_input("Max pages", 1, 200, 10, 1)
    delay_s = st.slider("Delay between pages (sec)", 0.0, 5.0, 1.0, 0.5)
    timeout = st.number_input("Request timeout (sec)", 5, 120, 30, 5)
    csv_name = st.text_input("CSV filename", "scraped_condos.csv")

    st.divider()
    st.header("Chart options")
    add_trend = st.checkbox("Add trendline (size vs price)", value=True)
    cap_quantile = st.slider("Cap outliers for histograms (quantile)", 0.80, 1.00, 0.95, 0.01)

run = st.button("▶️ Scrape listings", type="primary")

if "df" not in st.session_state:
    st.session_state.df = None

if run:
    rows = []
    progress = st.progress(0.0)
    status = st.empty()

    for page in range(1, int(max_pages) + 1):
        try:
            status.write(f"Scraping page {page} …")
            page_rows = scrape_page(start_path, page, timeout=int(timeout))
            if not page_rows:
                status.warning(f"No listings found on page {page}. Stopping.")
                break

            rows.extend(page_rows)
            progress.progress(min(page / int(max_pages), 1.0))

            if delay_s > 0:
                time.sleep(delay_s)

        except requests.RequestException as e:
            status.error(f"Request error on page {page}: {e}")
            break
        except Exception as e:
            status.error(f"Unexpected error on page {page}: {e}")
            break

    if rows:
        df = pd.DataFrame(rows)
        df = clean_df(df)
        df.to_csv(csv_name, index=False, encoding="utf-8-sig")

        st.session_state.df = df
        status.success(f"Done. Scraped {len(df)} listings. Saved to `{csv_name}`")
    else:
        st.session_state.df = pd.DataFrame()
        status.warning("No rows scraped. (Possible selector change or empty results.)")

# -----------------------------
# Results
# -----------------------------
df = st.session_state.df

if df is None:
    st.info("Click **Scrape listings** to fetch data.")
    st.stop()

if df.empty:
    st.warning("No data available.")
    st.stop()

# Filters (simple + practical)
with st.expander("🔎 Filters", expanded=True):
    fcols = st.columns(4)

    # price range
    if "rental_price_thb" in df.columns and df["rental_price_thb"].notna().any():
        min_p = int(df["rental_price_thb"].dropna().min())
        max_p = int(df["rental_price_thb"].dropna().max())
        price_range = fcols[0].slider("Price range (THB)", min_p, max_p, (min_p, max_p))
    else:
        price_range = None
        fcols[0].info("No price column.")

    # bedrooms
    if "bedrooms" in df.columns and df["bedrooms"].notna().any():
        bed_vals = sorted(df["bedrooms"].dropna().unique().astype(int).tolist())
        bed_sel = fcols[1].multiselect("Bedrooms", bed_vals, default=bed_vals)
    else:
        bed_sel = None
        fcols[1].info("No bedrooms column.")

    # size
    if "room_size_sqm" in df.columns and df["room_size_sqm"].notna().any():
        min_s = float(df["room_size_sqm"].dropna().min())
        max_s = float(df["room_size_sqm"].dropna().max())
        size_range = fcols[2].slider("Size range (sqm)", float(min_s), float(max_s), (float(min_s), float(max_s)))
    else:
        size_range = None
        fcols[2].info("No size column.")

    # unit types
    if "unit_type" in df.columns:
        types = sorted(df["unit_type"].fillna("Unknown").astype(str).unique().tolist())
        type_sel = fcols[3].multiselect("Unit types", types, default=types)
    else:
        type_sel = None
        fcols[3].info("No unit_type column.")

fdf = df.copy()
if price_range and "rental_price_thb" in fdf.columns:
    fdf = fdf[fdf["rental_price_thb"].between(price_range[0], price_range[1], inclusive="both")]

if bed_sel is not None and "bedrooms" in fdf.columns:
    fdf = fdf[fdf["bedrooms"].isin(bed_sel)]

if size_range and "room_size_sqm" in fdf.columns:
    fdf = fdf[fdf["room_size_sqm"].between(size_range[0], size_range[1], inclusive="both")]

if type_sel is not None and "unit_type" in fdf.columns:
    fdf = fdf[fdf["unit_type"].fillna("Unknown").astype(str).isin(type_sel)]

# Summary metrics
st.subheader("📈 Summary")
m1, m2, m3, m4 = st.columns(4)
m1.metric("Listings (filtered)", len(fdf))
m2.metric(
    "Median price (THB/mo)",
    "-" if safe_median(fdf.get("rental_price_thb", pd.Series(dtype=float))) is None else f"{safe_median(fdf['rental_price_thb']):,.0f}",
)
m3.metric(
    "Median bedrooms",
    "-" if safe_median(fdf.get("bedrooms", pd.Series(dtype=float))) is None else f"{safe_median(fdf['bedrooms']):.0f}",
)
m4.metric(
    "Median size (sqm)",
    "-" if safe_median(fdf.get("room_size_sqm", pd.Series(dtype=float))) is None else f"{safe_median(fdf['room_size_sqm']):.1f}",
)

st.divider()

# Charts
st.subheader("📊 Visual analysis")

c1, c2 = st.columns(2)

with c1:
    st.write("**Bedrooms vs Rental Price (Boxplot)**")
    if {"bedrooms", "rental_price_thb"} <= set(fdf.columns) and fdf[["bedrooms", "rental_price_thb"]].dropna().shape[0] > 0:
        st.altair_chart(boxplot_bedrooms_vs_price(fdf), use_container_width=True)
    else:
        st.info("Not enough data for bedrooms vs price.")

with c2:
    st.write("**Room Size vs Rental Price (Scatter)**")
    if {"room_size_sqm", "rental_price_thb"} <= set(fdf.columns) and fdf[["room_size_sqm", "rental_price_thb"]].dropna().shape[0] > 0:
        st.altair_chart(scatter_size_vs_price(fdf, add_trendline=add_trend), use_container_width=True)
    else:
        st.info("Not enough data for size vs price.")

c3, c4 = st.columns(2)

with c3:
    st.write("**Rental Price Distribution (capped)**")
    if "rental_price_thb" in fdf.columns and fdf["rental_price_thb"].notna().any():
        st.altair_chart(hist_numeric(fdf, "rental_price_thb", "Rental price (THB/mo)", bin_max_quantile=cap_quantile), use_container_width=True)
    else:
        st.info("No price data.")

with c4:
    st.write("**Room Size Distribution (capped)**")
    if "room_size_sqm" in fdf.columns and fdf["room_size_sqm"].notna().any():
        st.altair_chart(hist_numeric(fdf, "room_size_sqm", "Room size (sqm)", bin_max_quantile=cap_quantile), use_container_width=True)
    else:
        st.info("No size data.")

c5, c6 = st.columns(2)

with c5:
    st.write("**Unit Type Counts (Top 15)**")
    if "unit_type" in fdf.columns:
        st.altair_chart(bar_counts(fdf, "unit_type", "Unit type", top_n=15), use_container_width=True)
    else:
        st.info("No unit_type column.")

with c6:
    st.write("**Top Projects (Top 15)**")
    if "project" in fdf.columns:
        st.altair_chart(bar_counts(fdf, "project", "Project", top_n=15), use_container_width=True)
    else:
        st.info("No project column.")

if "price_per_sqm" in fdf.columns and fdf["price_per_sqm"].notna().any():
    st.write("**Price per sqm (THB/sqm) Distribution (capped)**")
    st.altair_chart(hist_numeric(fdf, "price_per_sqm", "THB per sqm", bin_max_quantile=cap_quantile), use_container_width=True)

st.divider()

# Data preview + CSV download
st.subheader("📋 Data")
st.dataframe(fdf, use_container_width=True)

st.download_button(
    "⬇️ Download filtered CSV",
    data=fdf.to_csv(index=False, encoding="utf-8-sig").encode("utf-8-sig"),
    file_name=csv_name.replace(".csv", "") + "_filtered.csv",
    mime="text/csv",
)

st.caption(f"Saved full scrape to: `{csv_name}` (in your working directory)")
