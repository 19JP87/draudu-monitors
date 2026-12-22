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

# (label, publisher, url). The publisher groups feeds of one newsroom for corroboration.
FEEDS = [
    ("LSM", "LSM", "https://www.lsm.lv/rss/"),
    ("LSM English", "LSM", "https://eng.lsm.lv/rss/"),
    ("Delfi", "Delfi", "https://www.delfi.lv/rss/index.xml"),
    ("TVNET", "TVNET", "https://www.tvnet.lv/rss"),
    ("TVNET RUS", "TVNET", "https://rus.tvnet.lv/rss"),
    ("ERR News", "ERR", "https://news.err.ee/rss"),
    ("Postimees", "Postimees", "https://news.postimees.ee/rss"),
    ("LRT English", "LRT", "https://www.lrt.lt/en/news-in-english?rss"),
    ("Baltic Times", "Baltic Times", "https://www.baltictimes.com/rss/"),
    ("Meduza", "Meduza", "https://meduza.io/rss/en/all"),
    ("Yle News", "Yle", "https://feeds.yle.fi/uutiset/v1/recent.rss?publisherIds=YLE_NEWS"),
    ("Igaunijas Aizsardzības spēki", "EDF", "https://mil.ee/en/feed/"),
    # Reuters has no public RSS; its headlines come through a Google News search limited to reuters.com.
    ("Reuters", "Reuters", "https://news.google.com/rss/search?q=site:reuters.com+(Latvia+OR+Baltic+OR+Estonia+OR+Lithuania"
     "+OR+Kaliningrad+OR+Belarus+OR+NATO+OR+Finland)+when:2d&hl=en-US&gl=US&ceid=US:en"),
    # TV3 blocks automated readers; its headlines also come through Google News.
    ("TV3", "TV3", "https://news.google.com/rss/search?q=site:tv3.lv+when:2d&hl=lv&gl=LV&ceid=LV:lv"),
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

# Event signature: (place, event) keys recognised in Latvian, English, Russian and Ukrainian,
# used to tell when different publishers report the same event.
SIG_PLACES = {
    "latgale": r"latgal|латгал",
    "rezekne": r"rēzekn|rezekne|резекне",
    "daugavpils": r"daugavpil|даугавпилс",
    "kraslava": r"krāslav|kraslava|краслав",
    "ludza": r"ludz|лудз",
    "balvi": r"balv|балв",
    "aluksne": r"alūksn|aluksne|алуксн",
    "riga": r"rīg|\briga|рига|риге|ригу|ризьк",
    "latvia": r"latvij|latvia|латви|латві",
    "estonia": r"igaunij|estonia|эстони|естоні",
    "finland": r"somij|finland|финлянд|фінлянд",
    "narva": r"narv|нарв",
    "lithuania": r"lietuv|lithuania|литв|литов",
    "kaliningrad": r"kaļiņingrad|kaliningrad|калининград|калінінград|exclave|eksklāv|эксклав|ексклав",
    "poland": r"polij|poland|polish|польш|польск|польщ",
    "belarus": r"baltkrievij|belarus|беларус|белорус|білорус",
    "baltic": r"baltij|baltic|прибалт|балти|балті",
}
SIG_EVENTS = {
    "drone": r"dron|drone|дрон|беспилот|бпла|безпілот",
    "airspace": r"gaisa telp|airspace|воздушн\w* пространств|повітрян\w* простір",
    "alert": r"šūnu apraid|sirēn|trauksm|cell broadcast|siren|air raid|тревог|тривог|сирен",
    "mobilization": r"mobilizāc|mobiliz|мобилизац|мобілізац",
    "emergency": r"izņēmuma stāvok|ārkārtas stāvok|state of emergency|чрезвычайн|надзвичайн",
    "invasion": r"iebruk|invasion|incursion|вторж|вторгл|вторгн",
    "sabotage": r"sabotāž|diversij|dedzināšan|sabotage|arson|сабот|диверс|поджог|підпал",
    "explosion": r"sprādzien|explosion|взрыв|вибух",
    "evacuation": r"evakuāc|evacuat|эвакуац|евакуац",
    "gps": r"gps|jamming|глушени|глушіння",
    "border": r"robež|border|frontier|границ|кордон|мин(ир|н)|заминир|landmine|minefield",
    "missile": r"raķet|missile|ракет",
}
SIG_PLACES = {k: re.compile(v, re.I) for k, v in SIG_PLACES.items()}
SIG_EVENTS = {k: re.compile(v, re.I) for k, v in SIG_EVENTS.items()}
# Telegram round-up posts ("the main news of the day") repeat earlier posts and are skipped.
DIGEST = re.compile(r"о главном за (день|сутки|неделю)|главное за (день|сутки|неделю)|итоги (дня|суток|недели)"
                    r"|головне за (день|добу|тиждень)|підсумки (дня|доби|тижня)|дайджест", re.I)
GENERIC = {"latvia", "baltic", "estonia", "lithuania", "poland", "belarus"}


def signatures(text):
    places = {k for k, r in SIG_PLACES.items() if r.search(text)}
    events = {k for k, r in SIG_EVENTS.items() if r.search(text)}
    specific = places - GENERIC
    return {f"{p}/{e}" for p in (specific or places) for e in events}


def is_place(text):
    return bool(PLACE.search(text) or PLACE_RU.search(text))


def is_threat(text):
    return bool(THREAT.search(text) or THREAT_RU.search(text))


def is_urgent(text):
    return bool(URGENT.search(text) or URGENT_RU.search(text))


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


def risk_index(status):
    """0-100, the same formula the apps show: weighted indicator statuses against the maximum."""
    num = den = 0.0
    for x in status.get("indicators") or []:
        try:
            v, w = int(x.get("status")), float(x.get("weight") or 1)
        except (TypeError, ValueError):
            continue
        if v >= 0:
            num, den = num + v * w, den + 3 * w
    return round(num / den * 100) if den else None


def update_trend(status):
    """Keeps one point per assessment in state/trend.json; returns the list."""
    path = os.path.join(STATE, "trend.json")
    trend = load(path, [])
    if not isinstance(trend, list):
        trend = []
    at, level = status.get("updated"), status.get("level")
    if isinstance(at, str) and isinstance(level, int) and 1 <= level <= 5 and all(x.get("at") != at for x in trend):
        trend.append({"at": at, "level": level, "index": risk_index(status)})
        trend = sorted(trend, key=lambda x: x.get("at", ""))[-60:]
        save(path, trend)
    return trend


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
    try:
        trend = update_trend(status)[-28:]  # about 7 days of assessments, 4 a day
    except Exception as ex:  # the trend chart must never stop the news check
        trend = None
        print("error: trend:", ex, file=sys.stderr)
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

    # 2. News: collect every relevant item first, then corroborate across publishers
    relevant, errors, cands = [], [], []
    for src, pub, url in FEEDS:
        try:
            xml = get(url)
        except Exception as e:
            errors.append(f"{src}: {e}")
            continue
        for it in re.findall(r"<item>(.*?)</item>", xml, re.S):
            title, desc, link = tag(it, "title"), tag(it, "description"), tag(it, "link")
            if "news.google.com" in url:  # Google News: "Headline - Source", description repeats the headline
                title, desc = re.sub(r"\s+-\s+[^-]{2,40}$", "", title), ""
            guid = src + ":" + (tag(it, "guid") or link)
            t = when(tag(it, "pubDate"))
            text = title + " " + desc
            if not (is_threat(text) and (is_place(text) or ACTOR.search(text))):
                continue
            urgent = bool(is_place(title) and is_urgent(title))
            item = {"t": title, "d": desc[:237] + "…" if len(desc) > 240 else desc,
                    "u": link if link.startswith("https://") else "", "src": src, "pub": pub, "at": t,
                    "urgent": urgent, "sig": sorted(signatures(title + " " + desc[:300]))}
            relevant.append(item)
            if urgent and guid not in seen_set and t and now - t < 6 * 3600 * 1000:
                cands.append((item, guid, False))
            if guid not in seen_set:
                seen.append(guid)
                seen_set.add(guid)

    for src, name in TELEGRAM:
        try:
            posts = telegram_posts(name)
        except Exception as e:
            errors.append(f"Telegram {src}: {e}")
            continue
        for pid, text, link, t in posts:
            guid = "tg:" + pid
            if not (is_place(text) and is_threat(text)):
                continue
            if DIGEST.search(text[:400]):  # daily round-ups repeat earlier posts
                continue
            urgent = is_urgent(text)
            title = text if len(text) <= 160 else text[:157] + "…"
            item = {"t": title, "d": "", "u": link, "src": "Telegram: " + src + " (nepārbaudīts)",
                    "pub": "Telegram: " + src, "at": t, "urgent": urgent, "sig": sorted(signatures(text[:400]))}
            relevant.append(item)
            if urgent and guid not in seen_set and t and now - t < 3 * 3600 * 1000:
                cands.append((item, guid, True))
            if guid not in seen_set:
                seen.append(guid)
                seen_set.add(guid)

    # Corroboration: other publishers with the same event signature within 12 hours
    def backers(item):
        pubs = []
        for o in relevant:
            if o is item or not o["sig"] or not item["sig"]:
                continue
            if set(o["sig"]) & set(item["sig"]) and abs((o["at"] or now) - (item["at"] or now)) < 12 * 3600 * 1000:
                if o["pub"] != item["pub"] and o["pub"] not in pubs:
                    pubs.append(o["pub"])
        return pubs

    for it in relevant:
        b = backers(it)
        it["conf"] = 1 + len(b)
        it["by"] = b[:6]
        media = [x for x in b if not x.startswith("Telegram")]
        if it["pub"].startswith("Telegram") and media:  # a Telegram post that media also report is no longer unverified
            it["src"] = it["pub"] + " (apstiprina " + ", ".join(media[:2]) + ")"

    sig_sent = load(os.path.join(STATE, "sig_sent.json"), {})
    sig_sent = {k: v for k, v in sig_sent.items() if now - v.get("at", 0) < 24 * 3600 * 1000}
    sent = 0
    for item, guid, unverified in cands:
        if first_run or sent >= 4:
            break
        b = item["by"]
        media = [x for x in b if not x.startswith("Telegram")]
        sigs = item["sig"]
        known = [sig_sent[k] for k in sigs if k in sig_sent]
        if known:
            # same event already notified: only send a confirmation if it was unverified and now has media backing
            if any(k.get("unverified") for k in known) and (media or not unverified) and not any(k.get("confirmed") for k in known):
                names = ([item["pub"]] if not unverified else []) + media
                ntfy("Apstiprināts: " + item["t"][:150], "Par šo notikumu ziņo arī: " + ", ".join(names[:5]) + ".",
                     item["u"] or PAGE, 4, ["white_check_mark"])
                for k in sigs:
                    if k in sig_sent:
                        sig_sent[k]["confirmed"] = True
                sent += 1
            continue
        weak = unverified and not media
        if unverified:
            head = "Telegram (nepārbaudīts): " + item["pub"].replace("Telegram: ", "") if weak else \
                   "Telegram, apstiprina " + ", ".join(media[:3])
        else:
            head = item["src"]
        line = ("Avoti: " + ", ".join([item["pub"]] + b[:4]) + ".") if b else \
               ("Vēl neapstiprināts citos avotos." if weak else "Pagaidām viens avots.")
        body = (item["d"] or item["t"])[:500] + "\n" + line
        ntfy(head + ": " + item["t"][:150] if not unverified else head, body if not unverified else item["t"][:500] + "\n" + line,
             item["u"] or PAGE, 4 if weak else 5, ["warning"] if weak else ["rotating_light"])
        for k in sigs:
            sig_sent[k] = {"at": now, "unverified": weak, "confirmed": not weak}
        sent += 1
    save(os.path.join(STATE, "sig_sent.json"), sig_sent)
    tg_sent = sum(1 for c in cands if c[2])

    relevant.sort(key=lambda x: x["at"], reverse=True)
    items = [{k: v for k, v in x.items() if k not in ("sig", "pub")} for x in relevant[:40]]
    news_path = os.path.join(ROOT, "news.json")
    old = load(news_path, {})
    new_items = bool(items) and items != old.get("items")
    if trend is None:
        trend = old.get("trend") or []
    if new_items or trend != old.get("trend", []):
        save(news_path, {"updated": now if new_items else old.get("updated", now),
                         "items": items if new_items else old.get("items", items), "trend": trend})
    save(seen_path, seen[-600:])
    save(last_path, last)
    for e in errors:
        print("error:", e, file=sys.stderr)
    print(f"relevant={len(relevant)} sent={sent} tg_sent={tg_sent} first_run={first_run}")


if __name__ == "__main__":
    main()
