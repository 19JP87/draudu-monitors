#!/usr/bin/env python3
"""Draudu monitors: health check. Read-only, standard library only.

Checks every part the apps depend on and prints one JSON report:
{"ok": bool, "problems": [{"what", "detail", "fix"}], "warnings": [...], "checked": [...]}
Exit code 0 when ok, 1 when there are problems.
"""
import hashlib
import json
import sys
import time
import urllib.request
from datetime import datetime, timezone

REPO = "19JP87/draudu-monitors"
RAW = f"https://raw.githubusercontent.com/{REPO}/main/"
PAGES = "https://19jp87.github.io/draudu-monitors/"
API = f"https://api.github.com/repos/{REPO}/"
UA = {"User-Agent": "draudu-monitors-health/1.0"}

problems, warnings, checked = [], [], []


def get(url, binary=False, timeout=30):
    req = urllib.request.Request(url + ("&" if "?" in url else "?") + f"t={int(time.time())}", headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        data = r.read()
    return data if binary else data.decode("utf-8", "replace")


def iso(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()


def hours_ago(ts):
    return (time.time() - ts) / 3600


def problem(what, detail, fix):
    problems.append({"what": what, "detail": detail, "fix": fix})


def check(name, fn):
    try:
        fn()
        checked.append(name)
    except Exception as e:  # a check that cannot run is itself a problem
        problem(name, f"pārbaudi neizdevās veikt: {type(e).__name__}: {e}"[:300],
                "Pārbaudīt GitHub un interneta pieejamību; ja atkārtojas, palūgt Claude apskatīt.")


def assessment():
    s = json.loads(get(RAW + "status.json"))
    age = hours_ago(iso(s["updated"]))
    if not (1 <= int(s["level"]) <= 5) or len(s.get("indicators", [])) != 14:
        problem("Novērtējuma fails", "status.json ir bojāts (līmenis vai indikatori).",
                "Palūgt Claude pārbaudīt plānoto uzdevumu un status.json.")
    if age > 7:
        problem("Novērtējums netiek atjaunots",
                f"Pēdējais novērtējums ir {age:.0f} h vecs (jābūt ik 6 h).",
                "Pārbaudīt plānoto uzdevumu claude.ai (vai darbojas, vai Claude konts aktīvs).")


def workflow():
    runs = json.loads(get(API + "actions/workflows/monitor.yml/runs?per_page=30"))["workflow_runs"]
    done = [r for r in runs if r["status"] == "completed"]
    recent = [r for r in done if hours_ago(iso(r["created_at"])) <= 6]
    ok_runs = [r for r in done if r["conclusion"] == "success"]
    if not ok_runs or hours_ago(iso(ok_runs[0]["created_at"])) > 1:
        last = f"{hours_ago(iso(ok_runs[0]['created_at'])):.1f} h" if ok_runs else "nav"
        problem("Ziņu pārbaude apstājusies",
                f"Pēdējā veiksmīgā ziņu pārbaude: pirms {last} (jābūt ik 15 min).",
                "Pārbaudīt cron-job.org (vai darbs ieslēgts un atgriež 204) un GitHub Actions.")
    failed = [r for r in recent if r["conclusion"] == "failure"]
    if len(failed) >= 2:  # a single failure is the workflow's own guard speaking, or a passing GitHub error
        problem("Ziņu pārbaudes kļūdas",
                f"{len(failed)} neveiksmīgas pārbaudes pēdējās 6 h; pēdējā: {done[0]['html_url']}",
                "Palūgt Claude apskatīt GitHub Actions žurnālu.")
    disp = [r for r in runs if r["event"] == "workflow_dispatch"]
    if not disp or hours_ago(iso(disp[0]["created_at"])) > 1:
        problem("cron-job.org taimeris nedarbojas",
                "Pēdējā stundā nav neviena cron-job.org palaistas pārbaudes. Visticamāk beidzies GitHub atslēgas (PAT) termiņš vai darbs izslēgts.",
                "GitHub iestatījumos izveidot jaunu fine-grained atslēgu (Actions: read/write, tikai šim repozitorijam) un ielikt to cron-job.org.")


def web_app():
    html = get(PAGES)
    if 'id="tabs"' not in html or "nextRun" not in html:
        problem("iPhone versija", "Lapa atveras, bet tās saturs ir nepilnīgs.",
                "Palūgt Claude pārbaudīt index.html un GitHub Pages.")
    for f in ["status.json", "news.json", "manifest.webmanifest", "sw.js"]:
        get(PAGES + f)


def android():
    v = json.loads(get(RAW + "android/version.json"))
    apk = get(v["apk"], binary=True, timeout=60)
    if hashlib.sha256(apk).hexdigest() != v.get("sha256"):
        problem("Android atjauninājums", "APK fails neatbilst version.json (atjaunināšana var neizdoties).",
                "Palūgt Claude pārpublicēt APK un version.json.")


def news():
    n = json.loads(get(RAW + "news.json"))
    if not n.get("items"):
        warnings.append("Ziņu sarakstā nav nevienas ziņas.")
    if not n.get("trend"):
        warnings.append("Tendences grafikam nav datu.")
    cache = json.loads(get(RAW + "state/feed_cache.json"))
    dead = [f"{k} ({hours_ago(v['fail_since'] / 1000):.0f} h)" for k, v in cache.items()
            if v.get("fail_since") and hours_ago(v["fail_since"] / 1000) > 24]
    if dead:
        problem("Ziņu avoti nav nolasāmi", "Ilgāk par 24 h: " + ", ".join(dead) + ".",
                "Palūgt Claude pārbaudīt avota adresi vai atrast citu ceļu.")


def notifications():
    h = json.loads(get("https://ntfy.sh/v1/health"))
    if not h.get("healthy", False):
        problem("Paziņojumu serviss ntfy", "ntfy.sh ziņo par traucējumiem; brīdinājumi var nepienākt.",
                "Gaidīt, kamēr ntfy.sh atjaunojas (status.ntfy.sh); sekot oficiālajiem kanāliem.")


def telegram():
    bad = []
    for c in ["ateobreaking", "nexta_live", "antifalivland"]:
        if "tgme_widget_message_text" not in get(f"https://t.me/s/{c}"):
            bad.append(c)
    if len(bad) >= 2:
        problem("Telegram avoti", f"Nevar nolasīt kanālus: {', '.join(bad)}.",
                "Palūgt Claude pārbaudīt Telegram priekšskatījumu lasīšanu.")
    elif bad:
        warnings.append(f"Telegram kanāls nav nolasāms: {bad[0]}.")


for name, fn in [("Novērtējums", assessment), ("Ziņu pārbaude", workflow), ("iPhone versija", web_app),
                 ("Android APK", android), ("Ziņu saraksts", news), ("ntfy", notifications), ("Telegram", telegram)]:
    check(name, fn)

print(json.dumps({"ok": not problems, "problems": problems, "warnings": warnings, "checked": checked,
                  "at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ")}, ensure_ascii=False, indent=1))
sys.exit(0 if not problems else 1)
