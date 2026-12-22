# Data sources and rules

Every rule the tool applies, with its source. Anything not confirmed by a source is marked UNVERIFIED.

| Item | Source | Status |
|---|---|---|
| Branch pin = core steps (N) + elective steps (M) + 1 Hit the Trail, per branch (counts in config/requirements.json) | Trail Life Connect, Advancement > Badges & Awards, Woodlands Trail (https://www.traillifeconnect.com/advancement/badges), read Dec 13, 2026; same counts in the troop's 2026-2027 schedule "Branch Program Summary" | Sourced |
| Steps 1..N are core; higher numbers are electives; an extra core step does not count as an elective | Step order from the Connect grid; the strict reading is the troop's makeup-day choice (logic-spec.md in trail-life-makeup-day) | Strict reading is a choice; the lenient reading is UNVERIFIED either way |
| Two Family Home Activities may replace one missed Step or Hit the Trail per branch pin; no more than one per pin; a parent and the Trailman take part; the Trail Guide approves and may ask for documentation | TLUSA "Family Home Activities for Woodlands Trail", doc 31836 (06-29-2019), page 2 (attached to each branch's Family Home Activity items in Connect) | Sourced |
| Activity lists per level (Fox, Hawk, Mountain Lion) and branch | Same document 31836 | Sourced (text kept out of this repo; build data/fha.json with tools/build_fha.py) |
| Hit the Trail is an off-site activity, event, field trip or community project held as a troop meeting | Woodlands Trail Handbook sample, Trail Life USA (https://info.traillifeusa.com/hubfs/6459804/Woodland%20Trails%20Handbook%20Sample.pdf) | Sourced |
| A family can hold its own Hit the Trail outing for credit | none found | UNVERIFIED: the tool does not suggest it; it uses Family Home Activities instead |
| Whether a step the troop has not yet held counts as "missed" for Family Home Activity credit | The document says Family Home Activities can "make up for missed Patrol or Troop events" and leaves credit to the Trail Guide | Trail Guide's call; emails say "with his Trail Guide's OK" |
| Sylvan Stars (second-year stars) | The Connect grid shows one cumulative set of steps per level, so year 2 steps cannot be separated | Out of scope |
| Navigators and Adventurers | They earn Trail Badges and other awards, not branch pins; no Connect import is built yet | Out of scope (counted and listed as skipped) |

## Connect exports this tool reads

1. **Advancement grid (progress.csv, pins.csv).** In Connect: Advancement > Track Advancement > Grid View, program Woodlands Trail (https://www.traillifeconnect.com/advancement/index?level=wt&style=grid). Save each of the 7 branch pages ("Web page, complete") into the makeup-day inbox and run makeup-day; it writes progress.csv and pins.csv to ~/TrailLife/makeup/output/latest/. Signing in is done by the leader in his own browser; this tool never logs in.
2. **Members export (members.csv).** Trail Life Connect members roster exported to CSV (columns include Last Name, First Name, Nickname, Youth, Email, Adult Cc Email, Current Level). Parent addresses come from Adult Cc Email. The exact menu path is UNVERIFIED in this repo; it is the same export as the troop's earlier "WA-<troop> Members <date>.csv" files.
3. **Meeting plan (plan.csv).** The troop meeting plan sheet exported to CSV (date, meeting status, program group, branch, step number, step name, notes). A row with meeting status "Court of Honor" sets the CoH date.
