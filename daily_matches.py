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

# Optional exact overrides for noisy API series names
SERIES_OVERRIDES = {
    "big bash league": "BIG BASH LEAGUE 2026-27",
    "bbl": "BIG BASH LEAGUE 2026-27",
}

FRAKTUR_MAP = str.maketrans(
    "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz",
    "𝔄𝔅ℭ𝔇𝔈𝔉𝔊ℌℑ𝔍𝔎𝔏𝔐𝔑𝔒𝔓𝔔ℜ𝔖𝔗𝔘𝔙𝔚𝔛𝔜ℨ"
    "𝔞𝔟𝔠𝔡𝔢𝔣𝔤𝔥𝔦𝔧𝔨𝔩𝔪𝔫𝔬𝔭𝔮𝔯𝔰𝔱𝔲𝔳𝔴𝔵𝔶𝔷",
)
DOUBLE_STRUCK_DIGITS = str.maketrans("0123456789", "𝟘𝟙𝟚𝟛𝟜𝟝𝟞𝟟𝟠𝟡")
SCRIPT_BOLD_MAP = str.maketrans(
    "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz",
    "𝓐𝓑𝓒𝓓𝓔𝓕𝓖𝓗𝓘𝓙𝓚𝓛𝓜𝓝𝓞𝓟𝓠𝓡𝓢𝓣𝓤𝓥𝓦𝓧𝓨𝓩"
    "𝓪𝓫𝓬𝓭𝓮𝓯𝓰𝓱𝓲𝓳𝓴𝓵𝓶𝓷𝓸𝓹𝓺𝓻𝓼𝓽𝓾𝓿𝔀𝔁𝔂𝔃",
)
SANS_MAP = str.maketrans(
    "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz",
    "𝖠𝖡𝖢𝖣𝖤𝖥𝖦𝖧𝖨𝖩𝖪𝖫𝖬𝖭𝖮𝖯𝖰𝖱𝖲𝖳𝖴𝖵𝖶𝖷𝖸𝖹"
    "𝖺𝖻𝖼𝖽𝖾𝖿𝗀𝗁𝗂𝗃𝗄𝗅𝗆𝗇𝗈𝗉𝗊𝗋𝗌𝗍𝗎𝗏𝗐𝗑𝗒𝗓",
)


def to_fraktur(text: str) -> str:
    return text.translate(FRAKTUR_MAP)


def to_double_digits(text: str) -> str:
    return text.translate(DOUBLE_STRUCK_DIGITS)


def to_script_bold(text: str) -> str:
    return text.translate(SCRIPT_BOLD_MAP)


def to_sans(text: str) -> str:
    return text.translate(SANS_MAP)


def is_allowed_match(series: str, match_type: str) -> bool:
    s = (series or "").lower()
    mt = (match_type or "").lower()
    return any(k in s for k in ALLOWED_LEAGUES) or mt in MAJOR_INTL_FORMATS


def normalize_league_label(series: str) -> str:
    clean = " ".join((series or "Other").split())
    lower = clean.lower()
    for key, label in SERIES_OVERRIDES.items():
        if key in lower:
            return label
    return clean.upper()


def main() -> None:
    cric_key = os.environ["CRIC_API_KEY"]
    tg_token = os.environ["TG_BOT_TOKEN"]
    tg_chat = os.environ["TG_CHANNEL_ID"]

    now_ist = datetime.now(IST)
    today_str = now_ist.strftime("%Y-%m-%d")
    day_num = to_double_digits(now_ist.strftime("%d"))
    mon_txt = to_fraktur(now_ist.strftime("%b").upper())
    header_title = to_fraktur("TODAY'S CRICKET")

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
            hm = dt.strftime("%I:%M")
            ampm = to_script_bold(dt.strftime("%p"))
            time_styled = f"{hm} {ampm}"
            sort_key = dt.timestamp()
        except ValueError:
            continue

        series = (m.get("series") or m.get("name") or "Other").strip()
        match_type = (m.get("matchType") or "").strip()
        if not is_allowed_match(series, match_type):
            continue

        t1 = (m.get("t1") or "").strip()
        t2 = (m.get("t2") or "").strip()
        if t1 and t2:
            match_line = f"{to_sans(t1)} vs {to_sans(t2)}"
        else:
            match_line = to_sans((m.get("name") or "Match").strip())

        grouped[series].append((sort_key, time_styled, html.escape(match_line)))

    header = f"• 🏏 {header_title} • {day_num} {mon_txt}"

    if not grouped:
        msg = f"{header}\n\n<blockquote><b>NO MAJOR MATCHES TODAY</b></blockquote>"
    else:
        blocks = []
        for series, items in grouped.items():
            items.sort(key=lambda x: x[0])
            card_title = f"<b>{html.escape(normalize_league_label(series))}</b>"
            match_chunks = [
                f"- {time_styled}   ♡\n{match_line}"
                for _, time_styled, match_line in items
            ]
            blocks.append(
                f"<blockquote>{card_title}\n\n"
                + "\n\n".join(match_chunks)
                + "</blockquote>"
            )

        msg = f"{header}\n\n" + "\n\n".join(blocks)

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
