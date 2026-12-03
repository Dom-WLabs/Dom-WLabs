import json
import os
import re
import time
import urllib.request

USERNAME = "Dom0"
OUTPUT_PATH = "thm-card.svg"
TEMPLATE_CANDIDATES = ["TemplateSVG.svg", "template.svg", "Assets/TemplateSVG.svg"]

# Wpisz swoje aktualne statystyki z tryhackme.com/p/Dom0
# Używane jako baza, gdy TryHackMe zwróci HTTP 429 (Too Many Requests) dla IP GitHuba
MY_STATS = {
    "rank": "ACTIVE",              # np. "#45,120"
    "top_pct": "TRYHACKME MEMBER", # np. "TOP 5% WORLDWIDE"
    "level": "THM OPERATOR",       # np. "[0x06] HACKER"
    "league": "ACTIVE LEAGUE",     # np. "GOLD LEAGUE"
    "rooms": "—",                  # np. "42"
    "badges": "—",                 # np. "12"
    "points": "—",                 # np. "8.4K"
    "capability": "—",             # np. "48"
}

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Accept": "application/json, text/html, */*",
    "Accept-Language": "en-US,en;q=0.9",
}


def find_template() -> str:
    for path in TEMPLATE_CANDIDATES:
        if os.path.exists(path):
            return path
    raise FileNotFoundError(f"Brak szablonu SVG w: {TEMPLATE_CANDIDATES}")


def fetch_text(url: str) -> str:
    try:
        from curl_cffi import requests as curl_requests

        resp = curl_requests.get(url, impersonate="chrome", headers=HEADERS, timeout=20)
        print(f"[curl_cffi] {url} -> HTTP {resp.status_code}")
        if resp.status_code == 200:
            return resp.text
    except ImportError:
        pass
    except Exception as exc:
        print(f"[curl_cffi] Info dla {url}: {exc}")

    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=20) as resp:
        return resp.read().decode("utf-8", errors="ignore")


def format_points(points: int) -> str:
    if points >= 1000:
        return f"{points / 1000:.1f}K"
    return str(points)


def format_league(raw_league) -> str:
    if isinstance(raw_league, dict):
        raw_league = raw_league.get("name") or raw_league.get("league") or ""
    text = str(raw_league).strip().upper()
    if not text:
        return MY_STATS["league"]
    return text if "LEAGUE" in text else f"{text} LEAGUE"


def find_values(obj, target_keys: set) -> dict:
    found = {}
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k in target_keys and v is not None and v != "":
                if k not in found:
                    found[k] = v
            if isinstance(v, (dict, list)):
                nested = find_values(v, target_keys)
                for nk, nv in nested.items():
                    if nk not in found:
                        found[nk] = nv
    elif isinstance(obj, list):
        for item in obj:
            nested = find_values(item, target_keys)
            for nk, nv in nested.items():
                if nk not in found:
                    found[nk] = nv
    return found


def extract_from_payload(payload: dict, stats: dict) -> None:
    keys = {
        "rank",
        "globalRank",
        "points",
        "completedRoomsNumber",
        "roomsCompleted",
        "badgesNumber",
        "badges",
        "topPercentage",
        "capability",
        "capabilityScore",
        "totalCapability",
        "league",
        "currentLeague",
        "rankTitle",
        "levelTitle",
        "level",
    }
    u = find_values(payload, keys)

    rank = u.get("rank") or u.get("globalRank")
    if isinstance(rank, (int, float)) and rank > 0:
        stats["rank"] = f"#{int(rank):,}"

    top_pct = u.get("topPercentage")
    if isinstance(top_pct, (int, float)) and top_pct > 0:
        stats["top_pct"] = f"TOP {top_pct}% WORLDWIDE"

    rooms = u.get("completedRoomsNumber") or u.get("roomsCompleted")
    if isinstance(rooms, (int, float)):
        stats["rooms"] = str(int(rooms))

    badges_num = u.get("badgesNumber")
    badges_list = u.get("badges")
    if isinstance(badges_num, (int, float)):
        stats["badges"] = str(int(badges_num))
    elif isinstance(badges_list, list) and len(badges_list) > 0:
        stats["badges"] = str(len(badges_list))

    points = u.get("points")
    if isinstance(points, (int, float)):
        stats["points"] = format_points(int(points))

    cap = u.get("capability") or u.get("capabilityScore") or u.get("totalCapability")
    if isinstance(cap, dict):
        cap = cap.get("score") or cap.get("total") or cap.get("value")
    if isinstance(cap, (int, float)):
        stats["capability"] = str(int(cap))

    league = u.get("league") or u.get("currentLeague")
    if league:
        stats["league"] = format_league(league)

    rank_title = u.get("rankTitle") or u.get("levelTitle")
    level_num = u.get("level")
    if isinstance(rank_title, str) and rank_title.strip():
        stats["level"] = rank_title.strip().upper()
    elif isinstance(level_num, (int, float)):
        stats["level"] = f"[0x{int(level_num):02X}] LEVEL {int(level_num)}"


def get_thm_stats(username: str) -> dict:
    stats = dict(MY_STATS)

    api_urls = [
        f"https://tryhackme.com/api/v2/public-profile?username={username}",
        f"https://tryhackme.com/api/user/{username}",
    ]
    for url in api_urls:
        try:
            raw = fetch_text(url)
            if raw.lstrip().startswith("{"):
                extract_from_payload(json.loads(raw), stats)
                if stats["points"] != MY_STATS["points"]:
                    return stats
        except Exception as exc:
            print(f"API warning ({url}): {exc}")
        time.sleep(2)

    try:
        html = fetch_text(f"https://tryhackme.com/p/{username}")
        next_data_match = re.search(
            r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', html, re.DOTALL
        )
        if next_data_match:
            extract_from_payload(json.loads(next_data_match.group(1)), stats)

        m = re.search(r'(\[0x[0-9a-fA-F]+\]\s*[A-Za-z0-9 _-]+)', html)
        if m:
            stats["level"] = m.group(1).strip().upper()
    except Exception as exc:
        print(f"HTML fallback warning: {exc}")

    return stats


def main() -> None:
    template_path = find_template()
    stats = get_thm_stats(USERNAME)
    print("Zapisywane statystyki:", stats)

    with open(template_path, "r", encoding="utf-8") as f:
        svg = f.read()

    for key, val in stats.items():
        svg = svg.replace("{{" + key.upper() + "}}", val)

    with open(OUTPUT_PATH, "w", encoding="utf-8") as f:
        f.write(svg)


if __name__ == "__main__":
    main()
