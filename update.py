"""MiRO daily data updater.

Fetches weather (Open-Meteo), currency rates (open.er-api.com) and
sports scores/news (ESPN public endpoints) and stores them in data/*.json.
"""
import json
import pathlib
import urllib.request
from datetime import datetime, timezone

ROOT = pathlib.Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
DATA.mkdir(exist_ok=True)
CFG = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
HEADERS = {"User-Agent": "MiRO-site/1.0"}


def get(url):
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode("utf-8"))


def save(name, payload):
    payload["updated_at"] = datetime.now(timezone.utc).isoformat()
    (DATA / name).write_text(
        json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"saved {name}")


def update_weather():
    result = {}
    for c in CFG["weather_cities"]:
        url = (
            "https://api.open-meteo.com/v1/forecast"
            f"?latitude={c['lat']}&longitude={c['lon']}"
            "&current=temperature_2m,relative_humidity_2m,wind_speed_10m,weather_code"
            "&daily=weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max"
            "&timezone=Asia%2FBaghdad&forecast_days=7"
        )
        result[c["name"]] = get(url)
    save("weather.json", {"cities": result})


def update_currency():
    d = get("https://open.er-api.com/v6/latest/USD")
    rates = {}
    for c in CFG["currencies"]:
        rates[c["code"]] = d["rates"].get(c["code"])
    rates["IQD"] = d["rates"]["IQD"]
    save("currency.json", {"base": "USD", "rates": rates, "source": "open.er-api.com"})


def update_sports():
    leagues = []
    for lg in CFG["leagues"]:
        base = f"https://site.api.espn.com/apis/site/v2/sports/{lg['path']}"
        entry = {"name": lg["name"], "matches": [], "news": []}
        try:
            sb = get(f"{base}/scoreboard")
            for ev in sb.get("events", []):
                comp = ev["competitions"][0]
                teams = {t["homeAway"]: t for t in comp["competitors"]}
                entry["matches"].append({
                    "home": teams["home"]["team"]["displayName"],
                    "away": teams["away"]["team"]["displayName"],
                    "home_score": teams["home"].get("score", ""),
                    "away_score": teams["away"].get("score", ""),
                    "status": ev["status"]["type"].get("shortDetail", ""),
                    "date": ev["date"],
                })
        except Exception as e:
            entry["error"] = f"matches: {e}"
        try:
            news = get(f"{base}/news")
            for a in news.get("articles", [])[:4]:
                entry["news"].append({
                    "headline": a.get("headline", ""),
                    "url": a.get("links", {}).get("web", {}).get("href", ""),
                })
        except Exception as e:
            entry["error"] = (entry.get("error", "") + f" news: {e}").strip()
        leagues.append(entry)
    save("sports.json", {"leagues": leagues})


if __name__ == "__main__":
    for fn in (update_weather, update_currency, update_sports):
        try:
            fn()
        except Exception as e:
            print(f"ERROR in {fn.__name__}: {e}")
            raise
