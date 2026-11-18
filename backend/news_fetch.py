"""Fetch the economic calendar and RSS headlines."""
import datetime as dt
import math
import time

import feedparser
import requests

NEWS_FEEDS = [
    "https://news.google.com/rss/search?q=gold+price+fed+dollar&hl=en-US&gl=US&ceid=US:en",
    "https://www.fxstreet.com/rss/news",
]
CALENDAR_URL = "https://nfs.faireconomy.media/ff_calendar_thisweek.json"
RESULTS_URL = "https://api.fxmacrodata.com/v1/announcements/usd/latest"

# Only map an event when the release, measurement and units are equivalent.
RESULT_SERIES = {
    "CPI y/y": ("inflation", "%YoY", 1, "%"),
    "CPI m/m": ("inflation_mom", "%MoM", 1, "%"),
    "Core CPI y/y": ("core_inflation", "%YoY", 1, "%"),
    "Core CPI m/m": ("core_inflation_mom", "%MoM", 1, "%"),
    "Core PCE Price Index m/m": ("core_pce_mom", "%MoM", 1, "%"),
    "Retail Sales m/m": ("retail_sales", "%MoM", 1, "%"),
    "Core Retail Sales m/m": ("retail_sales_ex_autos", "%MoM", 1, "%"),
    "Unemployment Rate": ("unemployment", "%", 1, "%"),
    "Unemployment Claims": ("initial_jobless_claims", "Persons", 0.001, "K"),
    "Non-Farm Employment Change": ("non_farm_payrolls_change", "Thousands", 1, "K"),
    "Federal Funds Rate": ("policy_rate", "%", 1, "%"),
}


def fetch_usd_results():
    response = requests.get(RESULTS_URL, timeout=15, headers={"User-Agent": "Autolytic/1.0"})
    response.raise_for_status()
    payload = response.json()
    if not isinstance(payload.get("data"), list):
        raise ValueError("Resposta inválida da fonte de resultados USD")
    return {row["indicator"]: row for row in payload["data"] if isinstance(row, dict) and row.get("indicator")}


def attach_usd_results(events, results, now=None):
    """Match a whitelisted indicator and release timestamp, never an older observation."""
    now = time.time() if now is None else now
    enriched = []
    for event in events:
        event = dict(event)
        mapping = RESULT_SERIES.get(event["title"])
        if mapping and event["ts"] <= now * 1000:
            indicator, expected_unit, scale, suffix = mapping
            series = results.get(indicator, {})
            latest = series.get("latest") or {}
            release_time = latest.get("announcement_datetime")
            value = latest.get("val")
            if (series.get("unit") == expected_unit and series.get("is_proxy") is False
                    and isinstance(release_time, (float, int)) and not isinstance(release_time, bool)
                    and abs(release_time * 1000 - event["ts"]) <= 60000
                    and isinstance(value, (int, float)) and not isinstance(value, bool)
                    and math.isfinite(value) and release_time <= now):
                event["actual"] = f"{value * scale:g}{suffix}"
                event["actual_source"] = "FXMacroData"
                event["actual_source_url"] = latest.get("source_url") or series.get("source_url")
                event["actual_release_time"] = release_time
        enriched.append(event)
    return enriched


def fetch_calendar_events():
    response = requests.get(CALENDAR_URL, timeout=15, headers={"User-Agent": "Mozilla/5.0"})
    response.raise_for_status()
    events = response.json()
    return sorted(
                [{"title": e["title"], "impact": e["impact"], "forecast": e.get("forecast"),
                  "previous": e.get("previous"), "actual": e.get("actual"),
                  "ts": int(dt.datetime.fromisoformat(e["date"]).timestamp() * 1000)}
                 for e in events if e["country"] == "USD" and e["impact"] in ("High", "Medium")],
                key=lambda e: e["ts"])


def fetch_news():
    articles = []
    for url in NEWS_FEEDS:
        for entry in feedparser.parse(url).entries[:12]:
            articles.append({"title": entry.title, "link": entry.link, "src": url.split("/")[2]})
    return articles[:20]
