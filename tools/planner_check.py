"""Local check of the Safety planner tab in private/preview.html with the clock at Wed 10 Feb 2027 (and today's real date).
Usage: python -I tools/planner_check.py <outdir>"""
import csv
import sys
from datetime import datetime
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
OUT = Path(sys.argv[1])
OUT.mkdir(parents=True, exist_ok=True)
URL = (ROOT / "private" / "preview.html").as_uri()
sys.stdout.reconfigure(encoding="utf-8")
errors, bad = [], 0


def ok(name, got, want):
    global bad
    good = got == want
    bad += not good
    print("PASS" if good else "FAIL", name, "" if good else f"got {got!r} want {want!r}")


def page(br, w=1280, when=None):
    pg = br.new_context(viewport={"width": w, "height": 900}, accept_downloads=True).new_page()
    pg.on("pageerror", lambda e: errors.append(str(e)))
    pg.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    if when:
        pg.clock.set_fixed_time(when)
    pg.goto(URL)
    pg.click(".tabs >> text=Safety planner")
    pg.wait_for_timeout(100)
    return pg


with sync_playwright() as p:
    br = p.chromium.launch()
    # real date: before 2027 everything is waiting
    pg = page(br, when=datetime(2026, 12, 27, 12))
    ok("tab order", pg.locator(".tabs button").all_inner_texts(), ["Dashboard", "Action tracker", "Safety planner", "Change history"])
    ok("Dec 2026 opens on Jan 2027", pg.input_value("#pMonth"), "0")
    ok("nothing clickable before 2027", pg.locator("#pMonthView table .bx:not([disabled])").count(), 0)
    pg.screenshot(path=str(OUT / "planner_dec.png"), full_page=True)

    pg = page(br, when=datetime(2027, 2, 10, 12))
    st = lambda k: pg.get_attribute(f'[data-k="{k}"]', "class").replace(" lg", "")
    ok("rows", [pg.locator(f"#{t} tbody tr:not(.g)").count() for t in ("ptDay", "ptWeek", "ptMon")], [9, 18, 4])
    ok("states", [st("I01|2027-02-09|1"), st("I01|2027-02-10|1"), st("I04|2027-02-01|1"), st("I04|2027-01-01|1")], ["bx missed", "bx open", "bx open", "bx missed"])
    ok("future locked", pg.is_disabled('[data-k="I01|2027-02-11|1"]'), True)
    fut = pg.locator('#ptWeek [data-k*="|2027-02-15|"]')
    ok("future draw visible and locked", [fut.locator("xpath=self::*[contains(@class,'spare')]").count(), pg.locator('#ptWeek [data-k*="|2027-02-15|"]:not([disabled])').count()], [3, 0])
    msgs = []
    pg.on("dialog", lambda d: (msgs.append(d.message), d.accept()))
    pg.click('[data-k="I01|2027-02-10|1"]')
    ok("name needed", (len(msgs), st("I01|2027-02-10|1")), (1, "bx open"))
    pg.fill("#me", "Test <b>User")
    pg.dispatch_event("#me", "change")
    pg.click('[data-k="I01|2027-02-10|1"]')
    pg.click('[data-k="I01|2027-02-09|1"]')
    pg.click('[data-k="I02|2027-02-10|2"]')
    ok("ticked", [st("I01|2027-02-10|1"), st("I01|2027-02-09|1"), st("I02|2027-02-10|1"), st("I02|2027-02-10|2")], ["bx done", "bx done", "bx open", "bx done"])
    # not required needs a reason; clear puts the box back
    pg.click('[data-k="I01|2027-02-09|1"]')
    pg.click('#pop [data-a="na"]')
    ok("reason needed", pg.inner_text("#popE"), "Write why it was not required.")
    pg.fill("#popN", "No blasting")
    pg.click('#pop [data-a="na"]')
    ok("not required", st("I01|2027-02-09|1"), "bx na nt")
    pg.click('[data-k="I02|2027-02-10|2"]')
    pg.screenshot(path=str(OUT / "planner_pop.png"))
    pg.click('#pop [data-a="clear"]')
    ok("cleared", st("I02|2027-02-10|2"), "bx open")
    # CCV pool, week of 1 Feb (past): 5 drawn missed, 3 spare; doing 4 drawn + 1 spare meets the target
    wk = [f"I{i:02d}|2027-02-01|1" for i in range(6, 14)]
    s = {k: st(k) for k in wk}
    ok("draw 5 of 8", sorted(s.values()), ["bx missed"] * 5 + ["bx spare"] * 3)
    miss = [k for k in wk if s[k] == "bx missed"]
    spare = [k for k in wk if s[k] == "bx spare"]
    for k in miss[:4] + spare[:1]:
        pg.click(f'[data-k="{k}"]')
    ok("substitute meets target", st(miss[4]), "bx spare")
    pg.wait_for_timeout(100)
    # independent count, Feb 1-10: per day I01 1, I02/I03/I05 2 each, five MLG 1 each = 12 -> 9 past days = 108
    # weekly past = week of 1 Feb only: 5 pool + 5 field + 7 NMG + 1 MLG = 18; monthly none past
    ok("kpi", pg.locator("#pKpis .v").all_inner_texts(), [f"{100*6//(6+107+13)}%", "6", str(11 + 18 + 4), str(107 + 13), "1"])
    # month-crossing weeks: March 2027 starts on a Monday; Apr shows week of 29 Mar
    pg.select_option("#pMonth", "3")
    ok("April shows week of 29 Mar", pg.locator('[data-k="I14|2027-03-29|1"]').count(), 1)
    pg.click("#pmY")
    pg.screenshot(path=str(OUT / "planner_year.png"), full_page=True)
    ok("year planned total Dec", pg.locator("#ptYear tbody tr").last.locator("td").nth(12).inner_text(), f"{12*31 + 18*4 + 4} planned")
    with pg.expect_download() as dl:
        pg.click("#pCsv")
    dl.value.save_as(OUT / "planner.csv")
    rows = list(csv.reader(open(OUT / "planner.csv", encoding="utf-8-sig")))
    n = {x: sum(r[9] == x for r in rows) for x in ("Done", "Missed", "Not required")}
    # January: 12*31 daily, 4 weeks*18, 4 monthly, all missed
    ok("csv", n, {"Done": 7 - 1, "Missed": 12 * 31 + 18 * 4 + 4 + 107 + 13, "Not required": 1})
    pg.click("#pmM")
    pg.select_option("#pMonth", "1")
    pg.wait_for_timeout(100)
    pg.screenshot(path=str(OUT / "planner_feb.png"), full_page=True)
    print("height 1280", pg.evaluate("document.documentElement.scrollHeight"))
    pg.select_option("#pCo", "New Murchison Gold")
    ok("company filter", [pg.is_visible(x) for x in ("#cDay", "#cWeek", "#cMon")], [False, True, False])
    pg.click(".tabs >> text=Change history")
    ok("log rows", pg.locator("#ilogt tbody tr").count(), 10)
    ok("name escaped", pg.locator("#ilogt tbody td").nth(1).inner_text(), "Test <b>User")
    for w in (980, 390):
        q = page(br, w, datetime(2027, 2, 10, 12))
        q.screenshot(path=str(OUT / f"planner_{w}.png"), full_page=True)
        print("width", w, "page scroll width", q.evaluate("document.documentElement.scrollWidth"), "height", q.evaluate("document.documentElement.scrollHeight"))
    br.close()
print("errors:", errors or "none", "| failed:", bad)
sys.exit(bool(bad or errors))
