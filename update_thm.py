import json
import os
import re
import urllib.request

USERNAME = "Dom0"
OUTPUT_PATH = "thm-card.svg"
TEMPLATE_CANDIDATES = [
    "TemplateSVG.svg",
    "template.svg",
    "Assets/TemplateSVG.svg",
    ".github/workflows/TemplateSVG.svg",
]

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    "Accept": "application/json, text/html",
}


def find_template() -> str:
    for path in TEMPLATE_CANDIDATES:
        if os.path.exists(path):
            return path
    raise FileNotFoundError(f"Nie znaleziono pliku szablonu SVG w: {TEMPLATE_CANDIDATES}")


def fetch_json(url: str) -> dict:
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=15) as resp:
        return json.loads(resp.read().decode("utf-8"))


def format_points(points: int) -> str:
    if points >= 1000:
        return f"{points / 1000:.1f}K"
    return str(points)


def format_league(raw_league) -> str:
    if isinstance(raw_league, dict):
        raw_league = raw_league.get("name") or raw_league.get("league") or ""
    text = str(raw_league).strip().upper()
    if not text:
        return "ACTIVE LEAGUE"
    return text if "LEAGUE" in text else f"{text} LEAGUE"


def get_thm_stats(username: str) -> dict:
    stats = {
        "rank": "ACTIVE",
        "top_pct": "TRYHACKME MEMBER",
        "level": "THM OPERATOR",
        "league": "ACTIVE LEAGUE",
        "rooms": "—",
        "badges": "—",
        "points": "—",
        "capability": "—",
    }

    try:
        profile_url = f"https://tryhackme.com/api/v2/public-profile?username={username}"
        data = fetch_json(profile_url)
        user_data = data.get("data", data)

        rank = user_data.get("rank") or user_data.get("globalRank")
        points = user_data.get("points")
        rooms = user_data.get("completedRoomsNumber") or user_data.get("roomsCompleted")
        badges = user_data.get("badgesNumber") or len(user_data.get("badges", []))
        top_pct = user_data.get("topPercentage")
        capability = (
            user_data.get("capability")
            or user_data.get("capabilityScore")
            or user_data.get("totalCapability")
        )
        league = user_data.get("league") or user_data.get("currentLeague")
        rank_title = (
            user_data.get("rankTitle")
            or user_data.get("levelTitle")
            or user_data.get("title")
        )
        level_num = user_data.get("level")

        if rank:
            stats["rank"] = f"#{int(rank):,}"
        if top_pct:
            stats["top_pct"] = f"TOP {top_pct}% WORLDWIDE"
        if rooms is not None:
            stats["rooms"] = str(rooms)
        if badges is not None:
            stats["badges"] = str(badges)
        if points is not None:
            stats["points"] = format_points(int(points))
        if capability is not None:
            stats["capability"] = str(capability)
        if league:
            stats["league"] = format_league(league)
        if rank_title:
            stats["level"] = str(rank_title).upper()
        elif level_num is not None:
            stats["level"] = f"[0x{int(level_num):02X}] LEVEL {level_num}"

    except Exception as exc:
        print(f"API primary fetch warning: {exc}")

    try:
        html_url = f"https://tryhackme.com/p/{username}"
        req = urllib.request.Request(html_url, headers=HEADERS)
        with urllib.request.urlopen(req, timeout=15) as resp:
            html = resp.read().decode("utf-8", errors="ignore")

        if stats["rank"] == "ACTIVE":
            m = re.search(r'"rank"\s*:\s*(\d+)', html)
            if m:
                stats["rank"] = f"#{int(m.group(1)):,}"

        if stats["points"] == "—":
            m = re.search(r'"points"\s*:\s*(\d+)', html)
            if m:
                stats["points"] = format_points(int(m.group(1)))

        if stats["rooms"] == "—":
            m = re.search(r'"completedRoomsNumber"\s*:\s*(\d+)', html)
            if m:
                stats["rooms"] = m.group(1)

        if stats["capability"] == "—":
            m = re.search(r'"capability(?:Score)?"\s*:\s*(\d+)', html)
            if m:
                stats["capability"] = m.group(1)

        if stats["league"] == "ACTIVE LEAGUE":
            m = re.search(r'"league"\s*:\s*"([^"]+)"', html)
            if m:
                stats["league"] = format_league(m.group(1))

        if stats["level"] == "THM OPERATOR" or stats["level"].startswith("[0x"):
            m = re.search(r'(\[0x[0-9a-fA-F]+\]\s*[A-Za-z0-9 _-]+)', html)
            if m:
                stats["level"] = m.group(1).strip().upper()

    except Exception as inner_exc:
        print(f"HTML fallback warning: {inner_exc}")

    return stats


def main() -> None:
    template_path = find_template()
    stats = get_thm_stats(USERNAME)

    with open(template_path, "r", encoding="utf-8") as f:
        svg = f.read()

    svg = (
        svg.replace("{{RANK}}", stats["rank"])
        .replace("{{TOP_PCT}}", stats["top_pct"])
        .replace("{{LEVEL}}", stats["level"])
        .replace("{{LEAGUE}}", stats["league"])
        .replace("{{ROOMS}}", stats["rooms"])
        .replace("{{BADGES}}", stats["badges"])
        .replace("{{POINTS}}", stats["points"])
        .replace("{{CAPABILITY}}", stats["capability"])
    )

    with open(OUTPUT_PATH, "w", encoding="utf-8") as f:
        f.write(svg)

    print(f"Generated {OUTPUT_PATH} from {template_path}:", stats)


if __name__ == "__main__":
    main()
