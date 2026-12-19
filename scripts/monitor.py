#!/usr/bin/env python3
"""Draudu monitors: checks official news feeds and the assessment, writes news.json,
and sends urgent items and level changes to an ntfy topic (env NTFY_TOPIC).

Runs in GitHub Actions every ~15 minutes. Standard library only."""
import email.utils
import html
import json
import os
import re
import sys
import time
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STATE = os.path.join(ROOT, "state")
PAGE = "https://19jp87.github.io/draudu-monitors/"

FEEDS = [
    ("LSM", "https://www.lsm.lv/rss/"),
    ("LSM English", "https://eng.lsm.lv/rss/"),
    ("ERR News", "https://news.err.ee/rss"),
]

# Public Telegram channels read through their web preview (t.me/s/<name>). Unverified sources.
TELEGRAM = [
    ("Ateo Breaking", "ateobreaking"),
    ("NEXTA Live", "nexta_live"),
]

I = re.IGNORECASE
PLACE = re.compile(
    r"(latvij|latgal|baltij|igaunij|lietuv|rīg|narv|daugavpil|rēzekn|ludz|krāslav|balv|alūksn|kaļiņingrad|"
    r"latvia|estonia|lithuania|baltic|riga|narva|kaliningrad|tallinn|vilnius|ida-viru)", I)
THREAT = re.compile(
    r"(dron|gaisa telp|apdraudēj|uzbruk|iebruk|trauksm|sirēn|šūnu apraid|izņēmuma stāvok|mobilizāc|sabotāž|"
    r"diversij|evakuāc|militār|karaspēk|robežsardz|pierobež|robežincident|kiberuzbr|gps|"
    r"drone|airspace|attack|incursion|invasion|air raid|siren|mobiliz|sabotage|evacuat|state of emergency|"
    r"troops|military|border|cyberattack|jamming)", I)
URGENT = re.compile(
    r"(šūnu apraid|gaisa telpas (apdraud|pārkāp)|trauksmes sirēn|izņēmuma stāvok|mobilizāc|iebruk|ielidoj|"
    r"dron[su]? (ielid|nokrit|notriek|iekrit|eksplod|uzbruk)|(nokrit|notriek|ielid|iekrit|eksplod)\w* dron|"
    r"robežincident|evakuāc|"
    r"airspace (violation|threat|incursion)|violated .{0,30}airspace|incursion|invasion|state of emergency|"
    r"mobiliz|drones? (crash|enter|shot|explod|spotted|attack)|evacuat|air raid|siren)", I)
ACTOR = re.compile(r"(krievij|baltkrievij|nato|kreml|putin|russia|belarus|kremlin)", I)

PLACE_RU = re.compile(
    r"(латви|латві|прибалт|балти[йк]|балті|эстони|естоні|литв|литов|рига|риге|ригу|ризьк|нарв|даугавпилс|"
    r"резекне|латгал|калининград|калінінград|балтийск|балтійськ)", I)
THREAT_RU = re.compile(
    r"(дрон|беспилотник|бпла|безпілотник|атак|удар|вторж|вторгл|вторгн|вторгненн|воздушн|повітрян|тревог|тривог|"
    r"мобилизац|мобілізац|чрезвычайн|надзвичайн|эвакуац|евакуац|взрыв|вибух|сирен|сабот|диверс|войск|військ|"
    r"граница|кордон|учени|навчанн|нато|провокац)", I)
URGENT_RU = re.compile(
    r"(дрон\w* (упал|сбит|залетел|влетел|атак)|(упал|сбит|залетел|залетевш|влетел)\w* (дрон|беспилотник|бпла)|залетевш\w* (из|с) (росси|беларус|белорусс)|беспилотник\w* (упал|сбит|залетел|влетел)|"
    r"безпілотник\w* (впав|збит|залетів)|вторж|вторгл|вторгн|нарушил\w* воздушн|порушив\w* повітрян|"
    r"воздушн\w* тревог|повітрян\w* тривог|мобилизац|мобілізац|чрезвычайн\w* положени|надзвичайн\w* стан|"
    r"эвакуац|евакуац|взрыв|вибух|сирен|атак\w* на (латви|эстони|литв|прибалт|балти))", I)

NAMES = ["Normāls", "Paaugstināta modrība", "Saspīlējums", "Augsts risks", "Akūts"]


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "DrauduMonitors/1.0 (GitHub Actions)"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return r.read(3_000_000).decode("utf-8", "replace")


def tag(item, name):
    m = re.search(r"<%s(?:\s[^>]*)?>(.*?)</%s>" % (name, name), item, re.S)
    if not m:
        return ""
    s = m.group(1).strip()
    if s.startswith("<![CDATA["):
        s = s[9:-3] if s.endswith("]]>") else s[9:]
    s = re.sub(r"<[^>]+>", " ", s)
    return re.sub(r"\s+", " ", html.unescape(s)).strip()


def when(s):
    try:
        return int(email.utils.parsedate_to_datetime(s).timestamp() * 1000)
    except Exception:
        return 0


def telegram_posts(name):
    """Posts from a public channel preview: (id, text, url, time_ms)."""
    page = get("https://t.me/s/" + name)
    out = []
    for b in re.findall(r'<div class="tgme_widget_message_wrap.*?(?=<div class="tgme_widget_message_wrap|\Z)', page, re.S):
        post = re.search(r'data-post="([^"]+)"', b)
        m = re.search(r'<div class="tgme_widget_message_text[^"]*"[^>]*>(.*?)</div>', b, re.S)
        if not post or not m:
            continue
        text = re.sub(r"\s+", " ", html.unescape(re.sub(r"<br\s*/?>", " ", re.sub(r"<(?!br)[^>]+>", "", m.group(1))))).strip()
        tm = re.search(r'<time[^>]*datetime="([^"]+)"', b)
        t = 0
        if tm:
            try:
                import datetime
                t = int(datetime.datetime.fromisoformat(tm.group(1)).timestamp() * 1000)
            except Exception:
                t = 0
        out.append((post.group(1), text, "https://t.me/" + post.group(1), t))
    return out


def load(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


def save(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
        f.write("\n")


def ntfy(title, message, click=None, priority=4, tags=None):
    topic = os.environ.get("NTFY_TOPIC", "").strip()
    if not topic:
        print("ntfy: no topic, skipped:", title)
        return
    body = {"topic": topic, "title": title[:200], "message": message[:1500] or title, "priority": priority}
    if click and click.startswith("https://"):
        body["click"] = click
    if tags:
        body["tags"] = tags
    req = urllib.request.Request("https://ntfy.sh/", data=json.dumps(body).encode("utf-8"),
                                 headers={"Content-Type": "application/json"}, method="POST")
    try:
        urllib.request.urlopen(req, timeout=15).read()
        print("ntfy sent:", title)
    except Exception as e:
        print("ntfy failed:", e, file=sys.stderr)


def main():
    now = int(time.time() * 1000)
    seen_path = os.path.join(STATE, "seen.json")
    last_path = os.path.join(STATE, "last.json")
    first_run = not os.path.exists(seen_path)
    if os.environ.get("TEST_NTFY") == "1":
        ntfy("Draudu monitors: pārbaude", "Paziņojumi strādā. Šis ir tikai tests.", PAGE, 3, ["white_check_mark"])
    seen = load(seen_path, [])
    seen_set = set(seen)
    last = load(last_path, {})

    # 1. Assessment level change (status.json is written by the scheduled Claude task)
    status = load(os.path.join(ROOT, "status.json"), {})
    level = status.get("level")
    if isinstance(level, int) and 1 <= level <= 5:
        prev = last.get("level")
        if not first_run and isinstance(prev, int) and prev != level:
            up = level > prev
            ntfy(("Draudu līmenis paaugstināts: " if up else "Draudu līmenis pazemināts: ")
                 + f"{level} – {NAMES[level - 1]}",
                 status.get("headline", ""), PAGE, 5 if up and level >= 3 else 4,
                 ["warning"] if up else ["information_source"])
        crit = sorted(x.get("id", x.get("name", "")) for x in status.get("indicators", [])
                      if isinstance(x, dict) and x.get("status", 0) >= 3)
        if not first_run:
            for x in status.get("indicators", []):
                xid = x.get("id", x.get("name", ""))
                if x.get("status", 0) >= 3 and xid not in last.get("crit", []):
                    ntfy("Kritisks indikators: " + x.get("name", ""), x.get("note", ""), PAGE, 5, ["rotating_light"])
        last["level"] = level
        last["crit"] = crit

    # 1b. Alerts written by the scheduled Claude task (alerts.json), sent once each
    sent_path = os.path.join(STATE, "alerts_sent.json")
    sent_ids = load(sent_path, [])
    alerts = load(os.path.join(ROOT, "alerts.json"), [])
    for a in alerts if isinstance(alerts, list) else []:
        aid = str(a.get("id", ""))
        if not aid or aid in sent_ids:
            continue
        try:
            import datetime
            at = int(datetime.datetime.fromisoformat(str(a.get("at", "")).replace("Z", "+00:00")).timestamp() * 1000)
        except Exception:
            at = 0
        if at and now - at < 24 * 3600 * 1000:
            ntfy(str(a.get("title", "Draudu monitors"))[:200], str(a.get("message", ""))[:1000], PAGE, 4, ["warning"])
        sent_ids.append(aid)
    save(sent_path, sent_ids[-200:])

    # 2. News
    relevant, errors, sent = [], [], 0
    for src, url in FEEDS:
        try:
            xml = get(url)
        except Exception as e:
            errors.append(f"{src}: {e}")
            continue
        for it in re.findall(r"<item>(.*?)</item>", xml, re.S):
            title, desc, link = tag(it, "title"), tag(it, "description"), tag(it, "link")
            guid = src + ":" + (tag(it, "guid") or link)
            t = when(tag(it, "pubDate"))
            text = title + " " + desc
            place, threat, actor = bool(PLACE.search(text)), bool(THREAT.search(text)), bool(ACTOR.search(text))
            if not (threat and (place or actor)):
                continue
            urgent = bool(PLACE.search(title) and URGENT.search(title))
            relevant.append({"t": title, "d": desc[:237] + "…" if len(desc) > 240 else desc,
                             "u": link if link.startswith("https://") else "", "src": src, "at": t, "urgent": urgent})
            if urgent and guid not in seen_set:
                fresh = t == 0 or now - t < 6 * 3600 * 1000
                if not first_run and fresh and sent < 3:
                    ntfy(f"{src}: {title}", desc, link if link.startswith("https://") else PAGE, 5, ["rotating_light"])
                    sent += 1
            if guid not in seen_set:
                seen.append(guid)
                seen_set.add(guid)

    tg_sent = 0
    for src, name in TELEGRAM:
        try:
            posts = telegram_posts(name)
        except Exception as e:
            errors.append(f"Telegram {src}: {e}")
            continue
        for pid, text, link, t in posts:
            guid = "tg:" + pid
            place = bool(PLACE_RU.search(text) or PLACE.search(text))
            if not (place and (THREAT_RU.search(text) or THREAT.search(text))):
                continue
            urgent = bool(URGENT_RU.search(text) or URGENT.search(text))
            title = text if len(text) <= 160 else text[:157] + "…"
            label = "Telegram: " + src
            relevant.append({"t": title, "d": "", "u": link, "src": label + " (nepārbaudīts)", "at": t, "urgent": urgent})
            if urgent and guid not in seen_set:
                fresh = t != 0 and now - t < 3 * 3600 * 1000
                if not first_run and fresh and tg_sent < 2:
                    ntfy("Telegram (nepārbaudīts): " + src, text[:600], link, 4, ["warning"])
                    tg_sent += 1
            if guid not in seen_set:
                seen.append(guid)
                seen_set.add(guid)

    relevant.sort(key=lambda x: x["at"], reverse=True)
    items = relevant[:40]
    news_path = os.path.join(ROOT, "news.json")
    old = load(news_path, {})
    if items and items != old.get("items"):
        save(news_path, {"updated": now, "items": items})
    save(seen_path, seen[-600:])
    save(last_path, last)
    for e in errors:
        print("error:", e, file=sys.stderr)
    print(f"relevant={len(relevant)} sent={sent} tg_sent={tg_sent} first_run={first_run}")


if __name__ == "__main__":
    main()
