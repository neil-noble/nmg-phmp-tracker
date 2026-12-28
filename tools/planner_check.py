"""Local check of the read-only Safety Planner page (private/planner_preview.html), clock at Wed 10 Feb 2027, fed with sample PeopleTray records.
Usage: python -I tools/planner_check.py <outdir>"""
import csv
import json
import sys
from datetime import datetime
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
OUT = Path(sys.argv[1])
OUT.mkdir(parents=True, exist_ok=True)
URL = (ROOT / "private" / "planner_preview.html").as_uri()
sys.stdout.reconfigure(encoding="utf-8")
errors, bad = [], 0
draw = next(g for g in json.loads((ROOT / "private/inspections.json").read_text(encoding="utf-8"))["groups"] if g.get("pool"))["draw"]["2027-02-01"]
spare = [f"I{i:02d}" for i in range(6, 14) if f"I{i:02d}" not in draw]


def rec(i, d, s="done", note="", n=[0]):
    n[0] += 1
    return {"i": i, "d": d, "s": s, "by": "SMITH <b>Jo", "at": d + "T09:00:00", "note": note, "pt": 9000 + n[0], "url": "/reports/getworkflowchecklistreport?x=1"}


FEB = [rec("I01", "2027-02-10"), rec("I01", "2027-02-09", "na", "No blasting"), rec("I02", "2027-02-10"), rec("I02", "2027-02-10"), rec("I02", "2027-02-10"),
       rec("I14", "2027-02-04"), rec("I14", "2027-02-07"), rec("I19", "2027-02-03"), rec("I04", "2027-02-08"), rec("I99", "2027-02-01")] + [rec(i, "2027-02-02") for i in draw[:4] + spare[:1]]
JAN = [rec("I15", "2027-01-31")]


def store(at, unmatched=()):
    d = lambda x: {"data": json.dumps(x), "at": at}
    return json.dumps({"2027-01": d(JAN), "2027-02": d(FEB), "2026-12": d([rec("I01", "2026-12-20")]), "status": d({"unmatched": list(unmatched)})})


def ok(name, got, want):
    global bad
    good = got == want
    bad += not good
    print("PASS" if good else "FAIL", name, "" if good else f"got {got!r} want {want!r}")


def page(br, data, w=1280, when=datetime(2027, 2, 10, 12)):
    ctx = br.new_context(viewport={"width": w, "height": 900}, accept_downloads=True)
    pg = ctx.new_page()
    pg.on("pageerror", lambda e: errors.append(str(e)))
    pg.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    pg.clock.set_fixed_time(when)
    if data:
        pg.add_init_script(f"localStorage.setItem('phmp-planner',{json.dumps(data)})")
    pg.goto(URL)
    pg.wait_for_timeout(150)
    return pg


with sync_playwright() as p:
    br = p.chromium.launch()
    pg = page(br, None, when=datetime(2026, 12, 27, 12))
    ok("no sync yet is said", pg.inner_text("#pBad"), "PeopleTray has not been read yet.")
    pg = page(br, store("2027-02-10T11:00:00", [{"d": "2027-02-09", "by": "A <i>B", "what": "blank", "pt": 1}]))
    st = lambda k: pg.get_attribute(f'[data-k="{k}"]', "class").replace(" lg", "")
    ok("done, n/a, missed, open", [st("I01|2027-02-10|1"), st("I01|2027-02-09|1"), st("I01|2027-02-08|1"), st("I03|2027-02-10|1")], ["bx done", "bx na nt", "bx missed", "bx open"])
    ok("2 a day fills both, 3rd ignored", [st("I02|2027-02-10|1"), st("I02|2027-02-10|2"), st("I02|2027-02-09|1")], ["bx done", "bx done", "bx missed"])
    ok("weekly goes to its Monday", [st("I14|2027-02-01|1"), st("I14|2027-02-01|2"), st("I14|2027-02-01|3"), st("I19|2027-02-01|1")], ["bx done", "bx done", "bx missed", "bx done"])
    ok("monthly", st("I04|2027-02-01|1"), "bx done")
    ok("pool: substitute meets target", st(f"{draw[4]}|2027-02-01|1"), "bx spare")
    before = pg.evaluate("localStorage.length")
    pg.click('[data-k="I03|2027-02-10|1"]')
    ok("empty box cannot be ticked", [st("I03|2027-02-10|1"), pg.is_visible("#pop"), pg.evaluate("localStorage.length") == before], ["bx open", False, True])
    # done: I01 1 + I02 2 + I14 2 + I19 1 + I04 1 + pool 5 = 12; due daily to 9 Feb 9*12=108 less 1 n/a, week 1 = 18
    ok("kpi", pg.locator("#pKpis .v").all_inner_texts(), [f"{100 * 12 // (12 + 107 + 10)}%", "12", str(9 + 18 + 3), str(107 + 10), "1"])
    ok("unmatched shown", "9 Feb 2027, A <i>B (blank)" in pg.inner_text("#pBad"), True)
    pg.click('[data-k="I01|2027-02-09|1"]')
    ok("detail", ["No blasting" in pg.inner_text("#pop"), "SMITH <b>Jo" in pg.inner_text("#pop"), pg.locator("#pop textarea").count(), pg.get_attribute("#pop a", "href")[:47]], [True, True, 0, "https://au.peopletray.com/reports/getworkflowch"])
    pg.screenshot(path=str(OUT / "planner_pop.png"))
    pg.keyboard.press("Escape")
    ok("escape closes", pg.is_visible("#pop"), False)
    pg.screenshot(path=str(OUT / "planner_feb.png"), full_page=True)
    with pg.expect_download() as dl:
        pg.click("#pCsv")
    dl.value.save_as(OUT / "planner.csv")
    rows = list(csv.reader(open(OUT / "planner.csv", encoding="utf-8-sig")))
    ok("csv done", (sum(r[9] == "Done" for r in rows), rows[0][-1]), (13, "PeopleTray record"))
    pg.select_option("#pMonth", "0")
    ok("Jan record on week of 25 Jan", st("I15|2027-01-25|1"), "bx done")
    pg.click("#pmY")
    ok("year total Dec", pg.locator("#ptYear tbody tr").last.locator("td").nth(12).inner_text(), f"{12 * 31 + 18 * 4 + 4} planned")
    trk = (ROOT / "private" / "preview.html").read_text(encoding="utf-8")
    ok("planner is gone from the tracker", ["planner" in trk.lower(), "OZL-" in trk], [False, False])
    q = page(br, store("2027-02-09T19:00:00"))
    ok("stale warning", q.inner_text("#pBad").startswith("PeopleTray has not been read for more than 16 hours"), True)
    q = page(br, store("2027-02-09T17:00:00"), when=datetime(2027, 2, 10, 8, 30))
    ok("no false warning overnight", q.is_visible("#pBad"), False)
    for w in (980, 390):
        q = page(br, store("2027-02-10T11:00:00"), w)
        print("width", w, "scroll width", q.evaluate("document.documentElement.scrollWidth"), "height", q.evaluate("document.documentElement.scrollHeight"))
    br.close()
print("errors:", errors or "none", "| failed:", bad)
sys.exit(bool(bad or errors))
