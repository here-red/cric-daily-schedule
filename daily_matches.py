import html
import json
import os
import urllib.request
from collections import defaultdict
from datetime import datetime, timedelta, timezone

IST = timezone(timedelta(hours=5, minutes=30))

ALLOWED_LEAGUES = [
    # Men's Major Franchise Leagues
    "indian premier league", "ipl",
    "big bash league", "bbl",
    "pakistan super league", "psl",
    "sa20",
    "the hundred",
    "caribbean premier league", "cpl",
    "ilt20", "international league t20",
    "major league cricket", "mlc",
    "bangladesh premier league", "bpl",
    "lanka premier league", "lpl",
    # Women's Popular Franchise Leagues
    "women's premier league", "womens premier league", "wpl",
    "women's big bash league", "womens big bash league", "wbbl",
    "women's caribbean premier league", "wcpl",
    "women's super smash", "super smash",
]

MAJOR_INTL_FORMATS = {"test", "odi", "t20i"}


def is_allowed_match(series: str, match_type: str) -> bool:
    s = (series or "").lower()
    mt = (match_type or "").lower()
    return any(k in s for k in ALLOWED_LEAGUES) or mt in MAJOR_INTL_FORMATS


def get_header_emoji(series: str, match_type: str) -> str:
    s = series.lower()
    mt = match_type.lower()
    if any(k in s for k in ("women", "wbbl", "wpl", "wcpl")):
        return "💜"
    if any(k in s for k in ALLOWED_LEAGUES):
        return "🏆"
    if mt in MAJOR_INTL_FORMATS:
        return "🌍"
    return "🏏"


def main() -> None:
    cric_key = os.environ["CRIC_API_KEY"]
    tg_token = os.environ["TG_BOT_TOKEN"]
    tg_chat = os.environ["TG_CHANNEL_ID"]

    now_ist = datetime.now(IST)
    today_str = now_ist.strftime("%Y-%m-%d")
    display_date = now_ist.strftime("%A, %d %b %Y")

    url = f"https://api.cricapi.com/v1/cricScore?apikey={cric_key}"
    with urllib.request.urlopen(url, timeout=15) as resp:
        data = json.loads(resp.read().decode("utf-8"))

    if data.get("status") != "success":
        raise RuntimeError(f"API error: {data}")

    grouped = defaultdict(list)
    for m in data.get("data", []):
        dt_utc = m.get("dateTimeGMT", "")
        if not dt_utc:
            continue
        try:
            dt = datetime.fromisoformat(dt_utc.replace("Z", "+00:00")).astimezone(IST)
            if dt.strftime("%Y-%m-%d") != today_str:
                continue
            time_ist = dt.strftime("%I:%M %p IST")
            sort_key = dt.timestamp()
        except ValueError:
            continue

        series = (m.get("series") or m.get("name") or "Other").strip()
        match_type = (m.get("matchType") or "").strip()
        if not is_allowed_match(series, match_type):
            continue

        t1 = html.escape((m.get("t1") or "").strip())
        t2 = html.escape((m.get("t2") or "").strip())
        name = (
            f"<b>{t1}</b> vs <b>{t2}</b>"
            if t1 and t2
            else f"<b>{html.escape((m.get('name') or 'Match').strip())}</b>"
        )
        grouped[(get_header_emoji(series, match_type), html.escape(series))].append(
            (sort_key, name, time_ist)
        )

    divider = "━━━━━━━━━━━━━━━"
    header = (
        f"🏏 <b>TODAY'S CRICKET SCHEDULE</b>\n"
        f"📅 <i>{display_date}</i>\n"
        f"{divider}"
    )

    if not grouped:
        msg = (
            f"{header}\n\n"
            f"😴 <i>No major league or international matches scheduled today.</i>\n\n"
            f"{divider}\n"
            f"🔔 <i>Daily updates • All times in IST</i>"
        )
    else:
        sections = []
        for (emoji, series), items in grouped.items():
            items.sort(key=lambda x: x[0])
            lines = [f"{emoji} <b>{series.upper()}</b>"]
            for _, name, time_ist in items:
                lines.append(f"▸ {name}\n   ⏰ <code>{time_ist}</code>")
            sections.append("\n".join(lines))
        msg = (
            f"{header}\n\n"
            + "\n\n".join(sections)
            + f"\n\n{divider}\n🔔 <i>Daily updates • All times in IST</i>"
        )

    tg_url = f"https://api.telegram.org/bot{tg_token}/sendMessage"
    payload = json.dumps(
        {
            "chat_id": tg_chat,
            "text": msg,
            "parse_mode": "HTML",
            "disable_web_page_preview": True,
        }
    ).encode("utf-8")
    req = urllib.request.Request(
        tg_url, data=payload, headers={"Content-Type": "application/json"}
    )
    with urllib.request.urlopen(req, timeout=15) as tg_resp:
        tg_result = json.loads(tg_resp.read().decode("utf-8"))

    if not tg_result.get("ok"):
        raise RuntimeError(f"Telegram error: {tg_result}")


if __name__ == "__main__":
    main()
