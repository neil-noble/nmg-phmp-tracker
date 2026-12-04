"""Add the apps/phmp block to firestore.rules (copy of the apps/msms block, ids P01..P99) and update the header."""
from pathlib import Path

p = Path(__file__).resolve().parents[1] / "firestore.rules"
t = p.read_text(encoding="utf-8")
if "apps/phmp" in t:
    raise SystemExit("already added")
a = r"""// SHARED Firebase project nmg-hygiene-planner. This file is identical in ALL THREE repos:
//   C:\claude\NMG Hygiene Planner, C:\claude\NMG Document Control and C:\claude\NMG MSMS Tracker (firestore.rules)
// Deploying any one replaces the whole ruleset, so edit all three together."""
b = r"""// SHARED Firebase project nmg-hygiene-planner. This file is identical in ALL FOUR repos:
//   C:\claude\NMG Hygiene Planner, C:\claude\NMG Document Control, C:\claude\NMG MSMS Tracker and
//   C:\claude\NMG PHMP Tracker (firestore.rules)
// Deploying any one replaces the whole ruleset, so edit all four together."""
assert a in t
t = t.replace(a, b)
i = t.index("    match /apps/msms/actions/{id}")
j = t.index("    match /{document=**}")
blk = t[i:j].replace("apps/msms", "apps/phmp").replace("msms@nmg", "phmp@nmg").replace("^A[0-9]{2}$", "^P[0-9]{2}$")
blk = "    // --- NMG PHMP Compliance Tracker: private. Only the phmp team login may read or write.\n" + blk
p.write_text(t[:j] + blk + t[j:], encoding="utf-8", newline="")
print("added")
