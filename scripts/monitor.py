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
    r"(latvij|latgal|baltij|igaunij|lietuv|\brīg|narv|daugavpil|rēzekn|ludz|krāslav|(?-i:\bBalv)|alūksn|kaļiņingrad|"
    r"latvia|estonia|lithuania|baltic|\briga\b|narva|kaliningrad|tallinn|vilnius|ida-viru)", I)
THREAT = re.compile(
    r"(dron|gaisa telp|apdraudēj|uzbruk|iebruk|trauksm|sirēn|šūnu apraid|izņēmuma stāvok|mobilizāc|sabotāž|"
    r"diversij|evakuāc|militār|karaspēk|robežsardz|pierobež|robežincident|kiberuzbr|gps|"
    r"drone|airspace|attack|incursion|invasion|air raid|siren|mobiliz|sabotage|evacuat|state of emergency|"
    r"troops|military|border|cyberattack|jamming|"
    # espionage and false-flag operations: listed, never urgent by themselves ("Spiegel" is the magazine)
    r"\bspieg(?!el)|izlūkošan|viltus karog|sveša karog|"
    r"\bsp(y|ies|ying)\b|espionage|false[- ]flag|(gather|collect)\w* intelligence|intelligence[- ]gathering)", I)
URGENT = re.compile(
    r"(šūnu apraid|gaisa telpas (apdraud|pārkāp)|trauksmes sirēn|izņēmuma stāvok|mobilizāc|iebruk|ielidoj|"
    r"dron[su]? (ielid|nokrit|notriek|iekrit|eksplod|uzbruk)|(nokrit|notriek|ielid|iekrit|eksplod)\w* dron|"
    r"robežincident|evakuāc|"
    r"airspace (violation|threat|incursion)|violated .{0,30}airspace|incursion|invasion|state of emergency|"
    r"mobiliz|drones? (crash|enter|shot|explod|spotted|attack)|evacuat|air raid|siren)", I)
ACTOR = re.compile(r"(krievij|baltkrievij|nato|kreml|putin|russia|belarus|kremlin)", I)

PLACE_RU = re.compile(
    r"(латви|латві|прибалт|балти[йк]|балті|эстони|естоні|\bлитв|\bлитов|\bриг[аеуи]\b|\bризьк|\bнарв|даугавпилс|"
    r"резекне|латгал|калининград|калінінград|балтийск|балтійськ)", I)
THREAT_RU = re.compile(
    r"(дрон|беспилотник|бпла|безпілотник|\b(контр)?атак|\bудар|вторж|вторгл|вторгн|вторгненн|воздушн|повітрян|тревог|тривог|"
    r"мобилизац|мобілізац|чрезвычайн|надзвичайн|эвакуац|евакуац|взрыв|вибух|сирен|сабот|диверс|войск|військ|"
    r"границ|кордон|\bучени|\bнавчанн|\bнато\b|провокац|соображени\w* безопасност|шпион|шпигун|(чуж|ложн)\w* флаг|чужим прапор)", I)
URGENT_RU = re.compile(
    r"(дрон\w* (упал|сбит|залетел|влетел|атак)|(упал|сбит|залетел|залетевш|влетел)\w* (дрон|беспилотник|бпла)|залетевш\w* (из|с) (росси|беларус|белорусс)|беспилотник\w* (упал|сбит|залетел|влетел)|"
    r"безпілотник\w* (впав|збит|залетів)|вторж|вторгл|вторгн|нарушил\w* воздушн|порушив\w* повітрян|"
    r"воздушн\w* тревог|повітрян\w* тривог|мобилизац|мобілізац|чрезвычайн\w* положени|надзвичайн\w* стан|"
    r"эвакуац|евакуац|взрыв|вибух|сирен|атак\w* на (латви|эстони|литв|прибалт|балти))", I)

# Civil topics that only touch a security word ("pierobeža ... degvielas uzpildes stacijas"). Never applied to urgent items.
CIVIL = re.compile(
    r"(degviel\w* uzpild|zobārst|krāpnie|futbol|hokej|basketbol|olimpi|"
    r"dental|scammer|fraudulent call|racist|trolleybus|football|hockey|basketball|olympic|"
    r"стоматолог|мошенни|футбол|хокке|баскетбол|олимпи)", I)
STRONG = re.compile(r"(dron|gaisa telp|sabotāž|diversij|kiberuzbr|raķet|sprādz|drone|airspace|sabotage|cyberattack|missile|explosion|"
                    r"дрон|беспилот|бпла|диверс|взрыв|ракет|кибератак)", I)
CONTEXT = re.compile(r"(ukrain|украин|україн|росси|росі|беларус|білорус|путин|кремл)", I)

# Neighbouring countries (Finland, Poland): an incident there is news for the region, but it is notified
# only when at least two other media publishers report it too (see main).
NEIGHBOUR = re.compile(r"(somij|finland|finnish|polij|poland|\bpolish\b|финлянд|фінлянд|польш|польск|польщ)", I)
# a shoot-down that happened (not "urge NATO to shoot down"), or an unidentified flying object
SHOOT_RE = (r"notrie(c|ku|kt[a-zāēīū])|shot down|shoots down|сбит[ыйао]?\b|сбил|збит|збил|"
            r"lidojoš\w* objekt|flying object|aerial object|unidentified object|неопознанн\w* (объект|летающ)")
SHOOT = re.compile(SHOOT_RE, I)
# Incident words that make a headline about a neighbour relevant when Russia or Belarus is named in it
INCIDENT = re.compile(r"(dron|gaisa telp|raķet|sabotāž|diversij|drone|airspace|missile|sabotage|"
                      r"дрон|беспилот|бпла|безпілот|воздушн\w* пространств|повітрян\w* прост|ракет|сабот|диверс)", I)
ACTOR_RU = re.compile(r"(росси|росій|кремл|путин|беларус|білорус)", I)


def is_regional(title):
    """A neighbour (Finland, Poland) and an urgent incident in the headline, e.g. 'Finland shoots down flying object'."""
    return bool(NEIGHBOUR.search(title) and (is_urgent(title) or SHOOT.search(title)))


def is_relevant(title, desc):
    """A security word plus a Baltic place or a Russian/Belarusian/NATO actor, and not a civil topic."""
    text = title + " " + desc
    if NEIGHBOUR.search(title) and not CIVIL.search(title) and (
            SHOOT.search(title) or is_urgent(title)
            or (INCIDENT.search(title) and (ACTOR.search(title) or ACTOR_RU.search(title)))):
        return True  # an incident in Finland or Poland ("Finland shoots down flying object", "Russian missile")
    if not (is_threat(text) and (is_place(text) or ACTOR.search(text))):
        return False
    if is_place(title) and is_urgent(title):
        return True
    if CIVIL.search(title) and not STRONG.search(title):
        return False
    # the security word is only in the description: the headline itself must be about the region or the actors
    return is_threat(title) or is_place(title) or bool(ACTOR.search(title) or CONTEXT.search(title))


# Event signature: (place, event) keys recognised in Latvian, English, Russian and Ukrainian,
# used to tell when different publishers report the same event.
SIG_PLACES = {
    "latgale": r"latgal|латгал",
    "rezekne": r"rēzekn|rezekne|резекне",
    "daugavpils": r"daugavpil|даугавпилс",
    "kraslava": r"krāslav|kraslava|краслав",
    "ludza": r"ludz|лудз",
    "balvi": r"(?-i:\bBalv)|\bбалв",
    "aluksne": r"alūksn|aluksne|алуксн",
    "riga": r"\brīg|\briga\b|\bриг[аеуи]\b|\bризьк",
    "latvia": r"latvij|latvia|латви|латві",
    "estonia": r"igaunij|estonia|эстони|естоні",
    "finland": r"somij|finland|finnish|финлянд|фінлянд",
    "narva": r"narv|нарв",
    "lithuania": r"lietuv|lithuania|\bлитв|\bлитов",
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
    "cyber": r"kiberuzbr|cyber-?attack|кибератак|кібератак",
    "detained": r"aiztur|detain|arrest|задерж|затрим|арест",
    "shootdown": SHOOT_RE,
}
# "In <country>": an event abroad must not count as one in Latvia only because Latvian citizens are mentioned.
FOREIGN = {
    "germany": r"\bvācijā\b|\bin germany\b|\bв германии\b|\bв німеччині\b",
    "romania": r"\brumānijā\b|\b(in|to) romania\b|\bв румынии\b|\bв румунії\b",
    "czechia": r"\bčehijā\b|\bin (czechia|the czech republic)\b|\bв чехии\b",
    "serbia": r"\bserbijā\b|\bin serbia\b|\bв сербии\b",
    "france": r"\bfrancijā\b|\bin france\b|\bво франции\b",
    "uk": r"\blielbritānijā\b|\bin (britain|the uk)\b|\bв великобритании\b",
    "sweden": r"\bzviedrijā\b|\bin sweden\b|\bв швеции\b",
    "norway": r"\bnorvēģijā\b|\bin norway\b|\bв норвегии\b",
    "denmark": r"\bdānijā\b|\bin denmark\b|\bв дании\b",
}
FOREIGN = {k: re.compile(v, re.I) for k, v in FOREIGN.items()}
HOME = re.compile(r"\b(latvijā|igaunijā|lietuvā|baltijā|virs (latvijas|igaunijas|lietuvas)|(in|over|into|to) (latvia|estonia|lithuania)|"
                  r"(в|над) (латви|эстони|литв)\w*)", re.I)
SIG_PLACES = {k: re.compile(v, re.I) for k, v in SIG_PLACES.items()}
SIG_EVENTS = {k: re.compile(v, re.I) for k, v in SIG_EVENTS.items()}
# Telegram round-up posts ("the main news of the day") repeat earlier posts and are skipped.
DIGEST = re.compile(r"о главном за (день|сутки|неделю)|главное за (день|сутки|неделю)|итоги (дня|суток|недели)"
                    r"|головне за (день|добу|тиждень)|підсумки (дня|доби|тижня)|дайджест", re.I)
GENERIC = {"latvia", "baltic", "estonia", "lithuania", "poland", "belarus"}


def signatures(text):
    places = {k for k, r in SIG_PLACES.items() if r.search(text)}
    events = {k for k, r in SIG_EVENTS.items() if r.search(text)}
    abroad = {k for k, r in FOREIGN.items() if r.search(text)}
    specific = places - GENERIC
    if abroad and not specific and not HOME.search(text):
        return {f"{p}/{e}" for p in abroad for e in events}
    # "detained" alone is too common in local news to identify one event
    return {f"{p}/{e}" for p in (specific or places) for e in events - {"detained"}}


COMMON = {"latvi", "kriev", "ukrai", "russi", "putin", "lietu", "igaun", "lithu", "eston", "балти", "росси", "украи", "латви",
          "about", "after", "says", "with", "from", "that", "over", "into", "could", "would", "will", "have", "been", "their", "more",
          "than", "vairā", "tikai", "varēt", "notik", "saist", "pirmo", "reizi", "после", "перво", "также", "котор"}


def stems(title):
    return {w[:5] for w in re.findall(r"[^\W\d_]{4,}", title.lower())} - COMMON


def same_story(a, b):
    """Headlines in one language that share most of their meaningful words."""
    x, y = stems(a), stems(b)
    both = len(x & y)
    return both >= 4 and both / min(len(x), len(y)) >= 0.5


def is_place(text):
    return bool(PLACE.search(text) or PLACE_RU.search(text))


def is_threat(text):
    return bool(THREAT.search(text) or THREAT_RU.search(text))


def is_urgent(text):
    return bool(URGENT.search(text) or URGENT_RU.search(text))


# Explanations, overviews and opinions: they stay in the list, but are neither marked urgent nor notified.
BACKGROUND = re.compile(
    r"(\bgadiem\b|^kāpēc\b|analītiķ|\b(apskats|pārskats|atskats|viedoklis|komentārs|intervija)\b|\beksperts?:|\beksperti:|"
    r"\bfor years\b|^why\b|\b(analysis|analysts?|explainer|explained|opinion|interview|timeline)\b|"
    r"^почему\b|\bаналитик|\b(обзор|интервью|мнение|колонка)\b|\bгодами\b|\bэксперты?:)", I)
# An alarm that is on right now is always urgent, whatever else the headline says.
ALARM = re.compile(r"(šūnu apraid|sirēn|izņēmuma stāvok|state of emergency|air raid|siren|"
                   r"воздушн\w* тревог|повітрян\w* тривог|чрезвычайн\w* положени|надзвичайн\w* стан|сирен)", I)


def is_background(title):
    return bool(BACKGROUND.search(title) and not ALARM.search(title))


def lead_urgent(text):
    """A Telegram post is urgent when its opening names both the place and the event. A place mentioned only
    further down is usually an example or background, not where something is happening now."""
    lead = text[:200]
    if is_background(lead):
        return False
    if is_place(lead) and is_urgent(lead):
        return True
    start = 0
    for part in re.split(r"(?<=[.!?…])\s+", text):
        if start >= 350:
            break
        if is_place(part[:300]) and is_urgent(part[:300]):
            return True
        start += len(part) + 1
    return False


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
    s = re.sub(r"<!\[CDATA\[(.*?)(\]\]>|\Z)", lambda c: c.group(1), s, flags=re.S)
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


SENT_LOG = []  # what was sent in this run; the apps show the last 7 days, for phones that were off


def ntfy(title, message, click=None, priority=4, tags=None, log=True):
    if log:
        SENT_LOG.append({"at": int(time.time() * 1000), "title": title[:200], "message": (message or "")[:600],
                         "u": click if click and click.startswith("https://") and click != PAGE else ""})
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
    for attempt in range(3):
        try:
            urllib.request.urlopen(req, timeout=15).read()
            print("ntfy sent:", title)
            return
        except Exception as e:
            print("ntfy failed:", e, file=sys.stderr)
            time.sleep(5 * (attempt + 1))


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


def history_entry(status, prev_ind):
    """What the apps show for a past assessment: its text and the indicators whose status changed."""
    ind = {x["id"]: x.get("status") for x in status.get("indicators") or [] if x.get("id")}
    changes = [{"name": x.get("name", ""), "from": prev_ind[x["id"]], "to": x.get("status"), "note": str(x.get("note", ""))[:600]}
               for x in status.get("indicators") or [] if x.get("id") in prev_ind and prev_ind[x["id"]] != x.get("status")]
    return {"at": status["updated"], "level": status["level"], "trend": status.get("trend", ""), "index": risk_index(status),
            "headline": str(status.get("headline", ""))[:400], "summary": str(status.get("summary", ""))[:2000],
            "changes": changes, "ind": ind}


def update_history(status):
    """Keeps the assessments of the last 14 days in state/history.json, newest last."""
    path = os.path.join(STATE, "history.json")
    hist = load(path, [])
    if not isinstance(hist, list):
        hist = []
    at, level = status.get("updated"), status.get("level")
    if not (isinstance(at, str) and isinstance(level, int) and 1 <= level <= 5) or any(x.get("at") == at for x in hist):
        return
    hist.append(history_entry(status, hist[-1].get("ind", {}) if hist else {}))
    save(path, sorted(hist, key=lambda x: x.get("at", ""))[-56:])


HOUR = 3600 * 1000
MAX_AGE = 96 * HOUR  # feed items older than 4 days are not shown
SIG_KEEP = {False: 24 * HOUR, True: 72 * HOUR}  # how long a notified event signature blocks repeats (regional: longer)


def merge_cache(cache, src, fresh, now, keep_ms):
    """Adds recent items the feed no longer shows (or could not show this time), so one refused request loses nothing."""
    have = {x["guid"] for x in fresh}
    old = [x for x in cache.get(src, {}).get("items", []) if x["guid"] not in have and x["at"] and now - x["at"] < keep_ms]
    items = fresh + old
    cache.setdefault(src, {})["items"] = [x for x in items if x["at"] and now - x["at"] < keep_ms]
    return items


def guard(status, cache, last, now):
    """Problems for the maintainer only: the workflow run fails once, and GitHub tells the repository owner."""
    found = {}
    try:
        import datetime
        age = now / 1000 - datetime.datetime.fromisoformat(str(status.get("updated")).replace("Z", "+00:00")).timestamp()
        if age > 8 * 3600:
            found["status"] = f"Novērtējums nav atjaunots {age / 3600:.0f} h (jābūt ik 6 h). Pārbaudi plānoto uzdevumu claude.ai."
    except Exception:
        found["status"] = "Novērtējuma fails status.json nav nolasāms."
    for src, c in cache.items():
        if c.get("fail_since") and now - c["fail_since"] > 24 * HOUR:
            found["feed:" + src] = f"Avots {src} nav nolasāms jau {(now - c['fail_since']) / HOUR:.0f} h."
    told = {k: t for k, t in last.get("guard", {}).items() if k in found}
    new = [k for k in found if k not in told or now - told[k] > (24 if k == "status" else 168) * HOUR]
    for k in new:
        told[k] = now
    last["guard"] = told
    if new and os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as f:
            f.write("problem=" + " ".join(found[k] for k in new).replace("\n", " ") + "\n")
    return [found[k] for k in new]


def main():
    now = int(time.time() * 1000)
    seen_path = os.path.join(STATE, "seen.json")
    last_path = os.path.join(STATE, "last.json")
    first_run = not os.path.exists(seen_path)
    if os.environ.get("TEST_NTFY") == "1":
        ntfy("Draudu monitors: pārbaude", "Paziņojumi strādā. Šis ir tikai tests.", PAGE, 3, ["white_check_mark"], log=False)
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
    try:
        update_history(status)
    except Exception as ex:  # nor may the history
        print("error: history:", ex, file=sys.stderr)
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
    cache_path = os.path.join(STATE, "feed_cache.json")
    cache = load(cache_path, {})
    if not isinstance(cache, dict):
        cache = {}
    for src, pub, url in FEEDS:
        try:
            xml = get(url)
        except Exception as e:
            errors.append(f"{src}: {e}")
            cache.setdefault(src, {}).setdefault("fail_since", now)
            relevant.extend(merge_cache(cache, src, [], now, 36 * HOUR))
            continue
        cache.setdefault(src, {}).pop("fail_since", None)
        fresh, dates, known_dates = [], {}, cache[src].get("dates")
        for it in re.findall(r"<item>(.*?)</item>", xml, re.S):
            title, desc, link = tag(it, "title"), tag(it, "description"), tag(it, "link")
            if "news.google.com" in url:  # Google News: "Headline - Source", description repeats the headline
                title, desc = re.sub(r"\s+-\s+[^-]{2,40}$", "", title), ""
            if pub == "Baltic Times":
                title, link = re.sub(r"\s+-\s+The Baltic Times$", "", title), link.replace("http://", "https://", 1)
            guid = src + ":" + (tag(it, "guid") or link)
            t = when(tag(it, "pubDate"))
            if not t:  # a feed without dates: the time we first saw the item (0 for what was there before we started)
                t = dates[guid] = (known_dates.get(guid, now) if known_dates is not None else 0)
            if t and now - t > MAX_AGE:  # old articles some feeds keep repeating
                continue
            if not is_relevant(title, desc):
                continue
            urgent = bool(is_place(title) and is_urgent(title) and not is_background(title))
            item = {"t": title, "d": desc[:237] + "…" if len(desc) > 240 else desc,
                    "u": link if link.startswith("https://") else "", "src": src, "pub": pub, "at": t,
                    "urgent": urgent, "sig": sorted(signatures(title + " " + desc[:300])), "guid": guid}
            if not urgent and is_regional(title) and not is_background(title):
                item["region"] = True  # urgent only once two other media publishers confirm it
            fresh.append(item)
            if (urgent or item.get("region")) and guid not in seen_set and t and now - t < 6 * 3600 * 1000:
                cands.append((item, guid, False))
            if guid not in seen_set:
                seen.append(guid)
                seen_set.add(guid)
        if dates:
            cache[src]["dates"] = dates
        relevant.extend(merge_cache(cache, src, fresh, now, 36 * HOUR))

    for src, name in TELEGRAM:
        try:
            posts = telegram_posts(name)
        except Exception as e:
            errors.append(f"Telegram {src}: {e}")
            cache.setdefault("Telegram: " + src, {}).setdefault("fail_since", now)
            relevant.extend(merge_cache(cache, "Telegram: " + src, [], now, 24 * HOUR))
            continue
        cache.setdefault("Telegram: " + src, {}).pop("fail_since", None)
        fresh = []
        for pid, text, link, t in posts:
            guid = "tg:" + pid
            if not (is_place(text) and is_threat(text)):
                continue
            if DIGEST.search(text[:400]):  # daily round-ups repeat earlier posts
                continue
            urgent = lead_urgent(text)
            title = text if len(text) <= 160 else text[:157] + "…"
            item = {"t": title, "d": "", "u": link, "src": "Telegram: " + src + " (nepārbaudīts)",
                    "pub": "Telegram: " + src, "at": t, "urgent": urgent, "sig": sorted(signatures(text[:400])), "guid": guid}
            fresh.append(item)
            if urgent and guid not in seen_set and t and now - t < 3 * 3600 * 1000:
                cands.append((item, guid, True))
            if guid not in seen_set:
                seen.append(guid)
                seen_set.add(guid)
        relevant.extend(merge_cache(cache, "Telegram: " + src, fresh, now, 24 * HOUR))
    relevant = [dict(x) for x in relevant]  # the labels added below must not get into the cache
    by_guid = {x["guid"]: x for x in relevant}
    cands = [(by_guid[g], g, u) for _, g, u in cands]

    # Corroboration: other publishers with the same event signature within 12 hours
    def backers(item):
        pubs = []
        for o in relevant:
            if o is item or not o["at"] or not item["at"] or abs(o["at"] - item["at"]) >= 12 * HOUR:
                continue
            if set(o["sig"]) & set(item["sig"]) or same_story(o["t"], item["t"]):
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
        if it.get("region") and len(media) >= 2:  # an incident in Finland or Poland that two other media confirm
            it["urgent"] = True

    sig_sent = load(os.path.join(STATE, "sig_sent.json"), {})
    sig_sent = {k: v for k, v in sig_sent.items() if now - v.get("at", 0) < SIG_KEEP[bool(v.get("region"))]}
    sent = 0
    for item, guid, unverified in cands:
        if first_run or sent >= 4:
            break
        b = item["by"]
        media = [x for x in b if not x.startswith("Telegram")]
        sigs = item["sig"]
        region = bool(item.get("region"))
        if region and not (item["urgent"] and sigs):  # not confirmed yet, or nothing to recognise repeats by
            continue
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
            head = ("Reģionā – " if region else "") + item["src"]
        line = ("Avoti: " + ", ".join([item["pub"]] + b[:4]) + ".") if b else \
               ("Vēl neapstiprināts citos avotos." if weak else "Pagaidām viens avots.")
        body = (item["d"] or item["t"])[:500] + "\n" + line
        ntfy(head + ": " + item["t"][:150] if not unverified else head, body if not unverified else item["t"][:500] + "\n" + line,
             item["u"] or PAGE, 4 if weak or region else 5, ["warning"] if weak or region else ["rotating_light"])
        for k in sigs:
            sig_sent[k] = {"at": now, "unverified": weak, "confirmed": not weak}
            if region:
                sig_sent[k]["region"] = True
        sent += 1
    save(os.path.join(STATE, "sig_sent.json"), sig_sent)
    tg_sent = sum(1 for c in cands if c[2])

    relevant.sort(key=lambda x: x["at"], reverse=True)
    items = [{k: v for k, v in x.items() if k not in ("sig", "pub", "guid", "region")} for x in relevant[:40]]
    news_path = os.path.join(ROOT, "news.json")
    old = load(news_path, {})
    new_items = bool(items) and items != old.get("items")
    if trend is None:
        trend = old.get("trend") or []
    alerts = [x for x in old.get("alerts", []) + SENT_LOG if now - x.get("at", 0) < 7 * 24 * HOUR][-30:]
    if new_items or trend != old.get("trend", []) or alerts != old.get("alerts", []):
        save(news_path, {"updated": now if new_items else old.get("updated", now),
                         "items": items if new_items else old.get("items", items), "trend": trend, "alerts": alerts})
    save(cache_path, cache)
    try:
        for x in guard(status, cache, last, now):
            print("guard:", x)
    except Exception as ex:  # the guard must never stop the news check
        print("error: guard:", ex, file=sys.stderr)
    save(seen_path, seen[-600:])
    save(last_path, last)
    for e in errors:
        print("error:", e, file=sys.stderr)
    print(f"relevant={len(relevant)} sent={sent} tg_sent={tg_sent} first_run={first_run}")


if __name__ == "__main__":
    main()
