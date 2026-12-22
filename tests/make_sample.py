#!/usr/bin/env python3
"""Writes SYNTHETIC test data (made-up Trailmen, example.com emails, invented activities). No real people."""
import csv, json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "sample")
rules = json.load(open(os.path.join(HERE, "..", "config", "requirements.json")))["branches"]
# kid: level, {branch: (done step numbers, htt_done)}, earned branches
KIDS = {
 "Testman, Alpha": ("Fox", {"Values": ([1, 3, 4, 7], False), "Heritage": ([1, 2], True)}, ["Hobbies"]),   # Values: HTT only -> home; Heritage: elective missing -> home
 "Sampleton, Bravo": ("Hawk", {"Sports & Fitness": ([1, 3], False), "Science & Technology": ([1, 5], True)}, []),  # S&F: elective via Dec planned + HTT -> home w/ meeting; S&T: core 3 planned -> meeting
 "Fictus, Charlie": ("Mountain Lion", {"Life Skills": ([], False)}, []),   # far away -> head start only
 "Madeup, Delta": ("Fox", {"Outdoor Skills": ([1, 2, 3, 7], True)}, []),  # all done, not marked earned -> check Connect
}
os.makedirs(OUT, exist_ok=True)
with open(os.path.join(OUT, "progress.csv"), "w", newline="") as fh:
    w = csv.writer(fh); w.writerow(["trailman", "level", "branch", "step_number", "step_name", "completed", "completed_date"])
    for k, (lvl, br, _) in KIDS.items():
        for b, r in rules.items():
            done, htt = br.get(b, ([], False))
            for i, nm in enumerate(r["steps"], 1):
                w.writerow([k, lvl, b, i, nm, "yes" if i in done else "no", "11/20/26" if i in done else ""])
            w.writerow([k, lvl, b, "HTT1", "Hit the Trail! Activity - Year 1", "yes" if htt else "no", "10/15/26" if htt else ""])
            w.writerow([k, lvl, b, "HTT2", "Hit the Trail! Activity - Year 2", "no", ""])
with open(os.path.join(OUT, "pins.csv"), "w", newline="") as fh:
    w = csv.writer(fh); w.writerow(["trailman", "level", "branch", "branch_pin_earned"])
    for k, (lvl, _, earned) in KIDS.items():
        for b in rules:
            w.writerow([k, lvl, b, "yes" if b in earned else "no"])
with open(os.path.join(OUT, "members.csv"), "w", newline="") as fh:
    w = csv.writer(fh); w.writerow(["#", "Last Name", "First Name", "Nickname", "Youth", "Role", "Email", "Adult Cc Email", "Current Level"])
    w.writerow([1, "Testman", "Alpha", "", "Y", "Trailman", "alpha.kid@example.com", "parent.testman@example.com", "Fox"])
    w.writerow([2, "Sampleton", "Bravo", "Bee", "Y", "Trailman", "bravo.kid@example.com", "mom.sampleton@example.com", "Hawk"])
    w.writerow([3, "Fictus", "Charlie", "", "Y", "Trailman", "charlie.kid@example.com", "dad.fictus@example.com", "Mountain Lion"])
    w.writerow([4, "Navman", "Echo", "", "Y", "Trailman", "echo@example.com", "p.navman@example.com", "Navigator"])
    # Madeup, Delta deliberately has no Members row -> report without email
with open(os.path.join(OUT, "adults.csv"), "w", newline="") as fh:
    w = csv.writer(fh); w.writerow(["name", "email", "role"])
    w.writerow(["Pat Testman", "parent.testman@example.com", "Parent/Guardian"])
    w.writerow(["Sam Sampleton", "mom.sampleton@example.com", "Parent/Guardian"])
with open(os.path.join(OUT, "meeting-plan.csv"), "w", newline="") as fh:
    w = csv.writer(fh); w.writerow(["date", "meeting status", "program group", "branch", "step number", "step name", "notes"])
    w.writerow(["2026-12-17", "Meeting", "Woodland Trail", "Science & Technology", "TBD", "Simple Tools & Machines", "proposed"])
    w.writerow(["2026-12-17", "Meeting", "Woodland Trail", "Sports & Fitness", "6", "Soccer", ""])
    w.writerow(["2026-12-24", "No meeting", "", "", "", "", ""])
    w.writerow(["2027-01-07", "Meeting", "Woodland Trail", "Hobbies", "TBD", "Mystery lesson", ""])
    w.writerow(["2027-01-14", "Court of Honor", "Troop", "", "", "", ""])
    w.writerow(["2027-01-21", "Meeting", "Woodland Trail", "Values", "1", "Godly Values", ""])
fha = {"source": "SYNTHETIC test list (not Trail Life text)", "levels": {}}
for lvl in ("Fox", "Hawk", "Mountain Lion"):
    fha["levels"][lvl] = {b: [{"n": i, "text": f"Synthetic {b} activity {i} for {lvl}s. Do it together at home."} for i in range(1, 5)] for b in rules}
json.dump(fha, open(os.path.join(OUT, "fha.json"), "w"), indent=1)
open(os.path.join(OUT, "settings.ini"), "w").write("""[run]
coh_date =
as_of = 2026-12-16
out_dir = ../../output-test
warn_if_older_days = 36500
warn_members_older_days = 36500
[inputs]
progress = progress.csv
pins = pins.csv
members = members.csv
adults = adults.csv
plan = meeting-plan.csv
fha = fha.json
[options]
suggest_per_branch = 3
include_head_start = yes
""")
print("sample written to", OUT)
