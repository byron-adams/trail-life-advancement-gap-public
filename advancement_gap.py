#!/usr/bin/env python3
"""trail-life-advancement-gap: per-Trailman at-home plans before a Court of Honor.

Reads (all local files, no network, no AI):
  progress.csv  one row per Trailman/branch/step (from the makeup-day tool's Connect grid parse)
  pins.csv      one row per Trailman/branch with branch_pin_earned etc.
  members.csv   Trail Life Connect Members export (youth rows: Adult Cc Email = parent)
  adults.csv    optional: name,email,role (parent first names for greetings)
  plan.csv      troop meeting plan (date, meeting status, program group, branch, step number, step name)
  fha.json      Family Home Activities by level and branch (built by tools/build_fha.py)

Writes one folder per Court of Honor:
  summary.md / summary.csv      troop summary for the leader
  run-log.txt                   checks, warnings, skipped Trailmen (counts and reasons)
  trailmen/<id>/report.md       full per-Trailman report
  trailmen/<id>/email.txt       ready-to-paste email for that Trailman's parent(s)

It never sends anything. A leader reviews and sends each email himself.
"""
import argparse, configparser, csv, datetime as dt, json, os, re, sys, textwrap
from collections import Counter, defaultdict

VERSION = "1.1.0"
HERE = os.path.dirname(os.path.abspath(__file__))
WOODLANDS = ["Fox", "Hawk", "Mountain Lion"]
NAV_ADV = ["Navigator", "Adventurer"]
AWAY = re.compile(r"\b(visit|attend|tour|trip|museum|parade|go to|go visit|field|zoo|fair|park|hike|camp|fishing|bowling|swim)\b", re.I)


class SourceError(Exception):
    """A required input is missing, empty or unreadable. Message says what and how to fix it."""


def die(msg, code=2):
    sys.stderr.write("FAILED: " + msg + "\n")
    sys.exit(code)


def norm(s):
    s = (s or "").lower().replace("&", "and")
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def parse_date(s):
    s = (s or "").strip()
    for f in ("%Y-%m-%d", "%m/%d/%y", "%m/%d/%Y"):
        try:
            return dt.datetime.strptime(s, f).date()
        except ValueError:
            pass
    return None


def fmt_day(d):
    return d.strftime("%A, %B ") + str(d.day)


def read_csv(path, what, how):
    if not path:
        raise SourceError(f"{what}: no path set (config [inputs] or command-line flag). {how}")
    if not os.path.isfile(path):
        raise SourceError(f"{what} not found at '{path}'. {how}")
    with open(path, newline="", encoding="utf-8-sig") as fh:
        rows = list(csv.DictReader(fh))
    if not rows:
        raise SourceError(f"{what} at '{path}' has no rows. {how}")
    return rows


def need_cols(rows, cols, what, path):
    missing = [c for c in cols if c not in rows[0]]
    if missing:
        raise SourceError(f"{what} at '{path}' is missing column(s) {missing}. Found: {list(rows[0])[:12]}")


# ---------------------------------------------------------------- loading
def load_rules(path):
    with open(path, encoding="utf-8") as fh:
        rules = json.load(fh)
    for b, r in rules["branches"].items():
        assert r["core_needed"] <= r["core_listed"] <= len(r["steps"]), b
    return rules


def load_progress(path, how):
    rows = read_csv(path, "Advancement progress file (progress.csv)", how)
    need_cols(rows, ["trailman", "level", "branch", "step_number", "step_name", "completed"], "progress.csv", path)
    return rows


def load_pins(path, how):
    rows = read_csv(path, "Branch pin file (pins.csv)", how)
    need_cols(rows, ["trailman", "branch", "branch_pin_earned"], "pins.csv", path)
    return {(r["trailman"], r["branch"]): r for r in rows}


def load_members(path, how):
    rows = read_csv(path, "Connect Members export", how)
    need_cols(rows, ["Last Name", "First Name", "Youth", "Current Level"], "Members export", path)
    youth = [r for r in rows if (r.get("Youth") or "").strip().lower() in ("y", "yes", "true", "1")]
    if not youth:
        raise SourceError(f"Connect Members export at '{path}' has no youth rows (Youth = Y). {how}")
    return youth


def load_adults(path):
    if not path or not os.path.isfile(path):
        return {}
    out = {}
    with open(path, newline="", encoding="utf-8-sig") as fh:
        for r in csv.DictReader(fh):
            e = (r.get("email") or r.get("Email") or "").strip().lower()
            n = (r.get("name") or r.get("Name") or "").strip()
            if e and n:
                out[e] = n
    return out


def load_plan(path, rules, how):
    rows = read_csv(path, "Troop meeting plan", how)
    need_cols(rows, ["date", "meeting status"], "meeting plan", path)
    meetings, coh = [], []
    for r in rows:
        d = parse_date(r.get("date"))
        if not d:
            continue
        status = (r.get("meeting status") or "").strip().lower()
        if "court of honor" in status:
            coh.append(d)
        group = (r.get("program group") or "").lower()
        if status != "meeting" or "woodland" not in group:
            continue
        step = match_step(rules, r.get("branch"), r.get("step number"), r.get("step name"))
        meetings.append({"date": d, "branch": step[0] if step else (r.get("branch") or "").strip(),
                         "step": step[1] if step else None, "name": (r.get("step name") or "").strip(),
                         "proposed": "propos" in (r.get("notes") or "").lower(), "source": "plan"})
    return meetings, sorted(coh)


def match_step(rules, branch, number, name):
    bkey = None
    for b in rules["branches"]:
        if norm(b) == norm(branch):
            bkey = b
    if not bkey:
        return None
    steps = rules["branches"][bkey]["steps"]
    n = (number or "").strip()
    if n.isdigit() and 1 <= int(n) <= len(steps):
        return (bkey, int(n))
    nn = norm(name)
    for i, s in enumerate(steps, 1):
        if nn and (norm(s) == nn or norm(s).startswith(nn) or nn.startswith(norm(s))):
            return (bkey, i)
    return None


def load_fha(path, how):
    if not path or not os.path.isfile(path):
        raise SourceError(f"Family Home Activities list not found at '{path}'. {how}")
    with open(path, encoding="utf-8") as fh:
        fha = json.load(fh)
    lv = fha.get("levels", {})
    if not any(lv.get(l) for l in WOODLANDS):
        raise SourceError(f"Family Home Activities list at '{path}' has no Fox/Hawk/Mountain Lion activities. {how}")
    return fha


# ---------------------------------------------------------------- logic
def split_name(full):
    if "," in full:
        last, first = [x.strip() for x in full.split(",", 1)]
    else:
        parts = full.split()
        first, last = parts[0], " ".join(parts[1:])
    return last, first


def match_members(trailmen, youth):
    idx = {}
    for r in youth:
        last = norm(r["Last Name"])
        for f in (r.get("First Name"), r.get("Nickname")):
            if f and f.strip():
                idx[(last, norm(f))] = r
    return {t: idx.get(tuple(norm(x) for x in split_name(t))) for t in trailmen}


def parent_contacts(m, adults):
    """Parents come from Adult Cc Email; the youth Email is used only if it belongs to a known adult."""
    if not m:
        return []
    emails = []
    for raw, is_youth_field in ((m.get("Adult Cc Email") or "", False), (m.get("Email") or "", True)):
        for e in re.split(r"[;,\s]+", raw):
            e = e.strip()
            if "@" not in e or e.lower() in [x.lower() for x in emails]:
                continue
            if is_youth_field and e.lower() not in adults:
                continue  # the youth's own Email field: only used when it is a known parent address
            emails.append(e)
    return [(e, adults.get(e.lower(), "")) for e in emails]


def pin_status(rules, branch, steps, credited):
    """steps: {step_no or 'HTT1'/'HTT2': done bool}; credited: set of step numbers from planned meetings."""
    r = rules["branches"][branch]
    ncore, total = r["core_listed"], len(r["steps"])
    def counts(extra):
        done = {k for k, v in steps.items() if v} | set(extra)
        core = sum(1 for k in done if isinstance(k, int) and k <= ncore)
        elec = sum(1 for k in done if isinstance(k, int) and ncore < k <= total)
        htt = any(isinstance(k, str) and k.startswith("HTT") for k in done)
        need_core = max(0, r["core_needed"] - core)
        need_elec = max(0, r["electives_needed"] - elec)
        need_htt = 0 if htt else 1
        return {"core": core, "elec": elec, "htt": htt, "need_core": need_core, "need_elec": need_elec,
                "need_htt": need_htt, "missing": need_core + need_elec + need_htt}
    now = counts(())
    later = counts(credited)
    open_core = [k for k in range(1, ncore + 1) if not steps.get(k)]
    open_elec = [k for k in range(ncore + 1, total + 1) if not steps.get(k)]
    return now, later, open_core, open_elec


def classify(now, later):
    if now["missing"] == 0:
        return "ready"        # every requirement shows done but the pin is not marked earned
    if later["missing"] == 0:
        return "meeting"      # finishes at a planned troop meeting before the CoH
    if later["missing"] == 1:
        return "home"         # one item left: two Family Home Activities can stand in for it
    return "head_start"       # two or more left after planned meetings


def pick_fha(fha, level, branch, n):
    items = fha["levels"].get(level, {}).get(branch, [])
    home = [i for i in items if not AWAY.search(i["text"][:140])]
    away = [i for i in items if AWAY.search(i["text"][:140])]
    return (home + away)[:n], items


def short(text, n=210):
    """Whole activity if short; else whole sentences up to n chars; else cut at a word."""
    t = re.sub(r"\s+", " ", text).strip()
    t = re.sub(r"(\s[a-z]\.)+\s*$", "", t)
    if len(t) <= n:
        return t
    parts, out = re.split(r"(?<=[.?])\s+(?=[A-Z])", t), ""
    for p_ in parts:
        if len(out) + len(p_) + 1 > n:
            break
        out = (out + " " + p_).strip()
    out = re.sub(r"(\s[a-z]\.)+\s*$", "", out)
    if len(out) >= 60:
        return out
    return t[: n - 3].rsplit(" ", 1)[0] + "..."


def need_words(now_or_later, rules, branch, open_core, open_elec):
    r, out = rules["branches"][branch], []
    if now_or_later["need_core"]:
        out.append(f"{now_or_later['need_core']} core step{'s' if now_or_later['need_core'] > 1 else ''}")
    if now_or_later["need_elec"]:
        out.append(f"{now_or_later['need_elec']} elective step{'s' if now_or_later['need_elec'] > 1 else ''}")
    if now_or_later["need_htt"]:
        out.append("a Hit the Trail outing")
    return " and ".join(out)


# Trail Life Scripture Memory Challenge (official tracker): one passage per Woodlands branch, by patrol level.
# References only; the family reads the passage in the ESV.
SCRIPTURE_MEMORY = {
    "Fox": [("Heritage", "Deuteronomy 6:4-5"), ("Life Skills", "Psalm 23:1-3"), ("Science & Technology", "Psalm 8:1-2"),
            ("Hobbies", "Psalm 100:1-2"), ("Values", "John 1:1-2"), ("Sports & Fitness", "Titus 3:3"),
            ("Outdoor Skills", "Matthew 6:5")],
    "Hawk": [("Heritage", "Deuteronomy 6:4-7"), ("Life Skills", "Psalm 23:1-4"), ("Science & Technology", "Psalm 8:1-5"),
             ("Hobbies", "Psalm 100:1-3"), ("Values", "John 1:1-5"), ("Sports & Fitness", "Titus 3:3-6"),
             ("Outdoor Skills", "Matthew 6:5-8")],
    "Mountain Lion": [("Heritage", "Deuteronomy 6:4-9"), ("Life Skills", "Psalm 23:1-6"), ("Science & Technology", "Psalm 8:1-9"),
                      ("Hobbies", "Psalm 100:1-5"), ("Values", "John 1:1-5, 14"), ("Sports & Fitness", "Titus 3:3-8"),
                      ("Outdoor Skills", "Matthew 6:5-13")],
}


def scripture_lines(level, bullet="- "):
    return [f"{bullet}{b}: {ref}" for b, ref in SCRIPTURE_MEMORY.get(level, [])]


# ---------------------------------------------------------------- outputs
def safe_id(i, name):
    last, first = split_name(name)
    return f"{i:02d}-{re.sub(r'[^A-Za-z0-9]+', '', first)[:12]}{re.sub(r'[^A-Za-z0-9]+', '', last)[:1]}"


def build_email(cfg, kid, contacts, results, meet_by_key, coh, back_by, fha, rules):
    first = kid["first"]
    names = [n.split()[0] for _, n in contacts if n]
    greet = "Hi " + (" and ".join(dict.fromkeys(names)) if names else f"{kid['last']} family") + ","
    home = [x for x in results if x["status"] == "home"]
    meet = [x for x in results if x["status"] == "meeting"]
    hs = [x for x in results if x["status"] == "head_start"]
    december = cfg["as_of"].month == 12
    L = [greet, ""]
    opener = "Merry Christmas! " if december else ""
    brk = "Christmas break" if december else "the break"
    ready = [x for x in results if x["status"] == "ready"]
    caught_up = not home and not meet and not hs and not ready
    nothing_at_home = not home
    if caught_up:
        L.append(f"{opener}Great news: {first} is all caught up! He has earned all seven Woodland Trail branch pins, "
                 f"so he doesn't need to do any makeup work over {brk}. Congratulations to {first} on a great year!")
    elif nothing_at_home:
        L.append(f"{opener}{first} doesn't need to do any makeup work at home over {brk} before our Court of Honor on {fmt_day(coh)}.")
    else:
        L.append(f"{opener}I put together a short at-home plan for {first} ahead of our Court of Honor on {fmt_day(coh)}.")
    if not caught_up:
        L.append("")
    if home:
        bl = ", ".join(x["branch"] for x in home)
        L.append(f"{first} is one requirement away from {len(home)} branch pin{'s' if len(home) > 1 else ''}: {bl}. "
                 "Trail Life lets two Family Home Activities stand in for one missed step or Hit the Trail in a branch "
                 "(once per pin, with his Trail Guide's OK). Pick any two in each branch below and do them together:")
        for x in home:
            L.append("")
            dep = "" if x["now"]["missing"] == x["later"]["missing"] else ", and he needs to be at our " + " and ".join(
                f"{fmt_day(mm['date'])} meeting for {mm['name']}" for mm in x["lessons"])
            L.append(f"{x['branch']} (still needs {x['need_text']}{dep}):")
            for a in x["fha_pick"]:
                L.append(f"- {short(a['text'])}")
        L.append("")
        L.append(f"When you're done, just reply and tell me which ones {first} did by {fmt_day(back_by)}, so we can record them in Connect before the Court of Honor.")
    elif meet:
        dates = sorted({d for x in meet for d in x["meeting_dates"]})
        L.append(f"He can finish {', '.join(x['branch'] for x in meet)} just by being at our "
                 + " and ".join(fmt_day(d) for d in dates) + " meeting" + ("s" if len(dates) > 1 else "") + ".")
    elif not caught_up and not ready:
        L.append(f"No pin is within reach at home before this Court of Honor, but {first} can get a head start on the next one.")
    if meet and home:
        L.append("")
        dates = sorted({d for x in meet for d in x["meeting_dates"]})
        L.append(f"He can also finish {', '.join(x['branch'] for x in meet)} by being at our "
                 + " and ".join(fmt_day(d) for d in dates) + " meeting" + ("s" if len(dates) > 1 else "") + ".")
    if nothing_at_home and scripture_lines(kid["level"]):
        L.append("")
        L.append(f"If {first} would like an optional goal to work toward over {brk}, he could start (or keep going) on the "
                 f"Trail Life Scripture Memory Challenge. Woodlands Trailmen memorize a Scripture passage for each branch and "
                 f"recite it to a parent or the Troop Chaplain to earn a sticker. Here are the {kid['level']} passages (ESV):")
        L += scripture_lines(kid["level"])
    if hs and cfg["head_start"] and not home:
        x = hs[0]
        L.append("")
        L.append(f"For a head start on {x['branch']}, two of these at home would cover one of the {x['later']['missing']} items he still needs:")
        for a in x["fha_pick"][:3]:
            L.append(f"- {short(a['text'])}")
    L.append("")
    L.append("Thank you so much for all you do with " + first + ". Blessings to your family this " + ("Christmas." if december else "season."))
    if caught_up:
        subject = f"{first}'s Trail Life pins: all caught up!"
    else:
        subject = f"{first}'s Trail Life pins: " + ("Christmas break ideas" if december else "at-home ideas before the Court of Honor")
    to = ", ".join(e for e, _ in contacts) if contacts else "(no parent email on file: check this Trailman's family in Connect)"
    return f"To: {to}\nSubject: {subject}\n\n" + "\n".join(L).rstrip() + "\n"


def build_report(kid, results, fha_src, coh, cfg, rules):
    L = [f"# {kid['first']} {kid['last']} ({kid['level']}): advancement gap before the Court of Honor {coh.isoformat()}", "",
         f"Data as of: progress file {cfg['progress_date']}; planned meetings counted: {cfg['planned_text']}", ""]
    order = {"home": 0, "meeting": 1, "ready": 2, "head_start": 3}
    L.append("| Branch | Status | Core | Electives | Hit the Trail | Still missing after planned meetings |")
    L.append("|---|---|---|---|---|---|")
    for x in sorted(results, key=lambda x: (order[x["status"]], x["later"]["missing"])):
        r = rules["branches"][x["branch"]]
        L.append(f"| {x['branch']} | {STATUS[x['status']]} | {x['now']['core']}/{r['core_needed']} | {x['now']['elec']}/{r['electives_needed']} | {'yes' if x['now']['htt'] else 'no'} | {x['need_text'] or 'nothing'} |")
    if kid["earned"]:
        L += ["", "Already earned: " + ", ".join(kid["earned"])]
    if not [x for x in results if x["status"] == "home"]:
        if not results:
            L += ["", "## All caught up", "", f"Congratulations! {kid['first']} has earned all seven Woodland Trail branch pins and doesn't need to do any makeup work at home over the break."]
        else:
            L += ["", "## No at-home makeup work needed", "", f"{kid['first']} doesn't need to do any makeup work at home over the break before this Court of Honor."]
        if scripture_lines(kid["level"]):
            L += ["", f"Optional goal: the Trail Life Scripture Memory Challenge ({kid['level']} passages, ESV; recite to a parent or the Troop Chaplain):"]
            L += scripture_lines(kid["level"])
    for x in results:
        if x["status"] in ("home", "head_start"):
            L += ["", f"## {x['branch']}: Family Home Activities for {kid['level']}s (source: {fha_src})"]
            L.append(f"Open core steps: {', '.join(x['open_core_names']) or 'none'}. Open electives: {', '.join(x['open_elec_names'][:6]) or 'none'}.")
            for a in x["fha_all"]:
                L.append(f"{a['n']}. {re.sub(r'\s+', ' ', a['text'])}")
    L += ["", "Rule: two Family Home Activities may replace one missed Step or Hit the Trail per branch pin; no more than one per pin; Trail Guide approves (TLUSA Family Home Activities for Woodlands Trail, doc 31836)."]
    return "\n".join(L) + "\n"


STATUS = {"home": "1 item left: doable at home (2 Family Home Activities)", "meeting": "finishes at a planned meeting",
          "ready": "all requirements show done: check Connect", "head_start": "2+ items left (after this CoH)"}


# ---------------------------------------------------------------- main
def run(args):
    cp = configparser.ConfigParser()
    if args.config:
        if not os.path.isfile(args.config):
            raise SourceError(f"Config file not found at '{args.config}'. Copy config/settings.example.ini to config/settings.ini.")
        cp.read(args.config)
    g = lambda s, k, d="": (cp.get(s, k, fallback=d) or d).strip()
    base = os.path.dirname(os.path.abspath(args.config)) if args.config else os.getcwd()
    P = lambda p: p if not p or os.path.isabs(p) else os.path.normpath(os.path.join(base, p))
    paths = {k: P(getattr(args, k) or g("inputs", k)) for k in ("progress", "pins", "members", "adults", "plan", "fha")}
    how = {
        "progress": "Save the 7 Woodlands branch grid pages from Connect (Advancement > Track Advancement > Grid View) and run makeup-day; it writes progress.csv and pins.csv in ~/TrailLife/makeup/output/latest/.",
        "members": "Download the Members export (CSV) from Trail Life Connect and save it there, or pass --no-contacts to build reports without email addresses.",
        "plan": "Export the meeting plan sheet as CSV, or pass --no-plan with --coh-date to run without crediting any planned meetings.",
        "fha": "Run tools/build_fha.py on the text of the 'Family Home Activities for Woodlands Trail' PDF (TLUSA doc 31836).",
    }
    rules = load_rules(P(g("inputs", "rules", os.path.join(HERE, "config", "requirements.json"))) if args.config else os.path.join(HERE, "config", "requirements.json"))
    log, warn = [], []
    as_of = parse_date(args.as_of or g("run", "as_of")) or dt.date.today()

    progress = load_progress(paths["progress"], how["progress"])
    pins = load_pins(paths["pins"], how["progress"])
    age = (dt.date.today() - dt.date.fromtimestamp(os.path.getmtime(paths["progress"]))).days
    stale_days = int(g("run", "warn_if_older_days", "7"))
    if age > stale_days:
        warn.append(f"STALE: progress file is {age} days old (limit {stale_days}). Re-save the Connect grid pages and rerun makeup-day before sending.")
    fha = load_fha(paths["fha"], how["fha"])

    meetings, coh_dates = [], []
    if args.no_plan:
        warn.append("NO PLAN: --no-plan given, so no planned troop meeting is credited; at-home items may duplicate upcoming lessons.")
    else:
        meetings, coh_dates = load_plan(paths["plan"], rules, how["plan"])
    coh = parse_date(args.coh_date or g("run", "coh_date"))
    if not coh:
        future = [d for d in coh_dates if d > as_of]
        if not future:
            raise SourceError("No Court of Honor date: none given (--coh-date or [run] coh_date) and no future 'Court of Honor' row in the meeting plan.")
        coh = future[0]
        log.append(f"Court of Honor date from meeting plan: {coh}")
    elif coh_dates and coh not in coh_dates:
        warn.append(f"CHECK DATE: configured Court of Honor {coh} is not a Court of Honor row in the meeting plan (plan has {', '.join(map(str, coh_dates))}).")
    for extra in filter(None, [x.strip() for x in g("run", "planned_extra").split(";")]):
        d, b, s = [x.strip() for x in extra.split(":")]
        st = match_step(rules, b, s, s)
        if not st or not parse_date(d):
            raise SourceError(f"planned_extra entry '{extra}' is not Date:Branch:StepNumber")
        meetings.append({"date": parse_date(d), "branch": st[0], "step": st[1], "name": rules["branches"][st[0]]["steps"][st[1] - 1], "proposed": True, "source": "config"})
    window = [m for m in meetings if as_of <= m["date"] < coh and m["step"]]
    unmatched = [m for m in meetings if as_of <= m["date"] < coh and not m["step"]]
    for m in unmatched:
        warn.append(f"PLAN: {m['date']} {m['branch']} '{m['name']}' could not be matched to a step; not credited.")
    planned_text = "; ".join(f"{m['date']} {m['branch']} step {m['step']} {m['name']}{' (proposed)' if m['proposed'] else ''}" for m in sorted(window, key=lambda m: m['date'])) or "none"
    log.append("Planned Woodlands lessons credited before the CoH (assumes attendance): " + planned_text)
    back_by = parse_date(g("run", "report_back_by"))
    if not back_by:
        before = sorted({m["date"] for m in meetings if as_of < m["date"] < coh})
        back_by = before[-1] if before else coh - dt.timedelta(days=7)

    adults = load_adults(paths["adults"])
    youth = []
    if args.no_contacts:
        warn.append("NO CONTACTS: --no-contacts given; emails are built without addresses.")
    else:
        youth = load_members(paths["members"], how["members"])
        mage = (dt.date.today() - dt.date.fromtimestamp(os.path.getmtime(paths["members"]))).days
        if mage > int(g("run", "warn_members_older_days", "60")):
            warn.append(f"STALE CONTACTS: Members export is {mage} days old; new families and changed emails will be missing. Download a fresh Members export.")

    # group progress
    kids = defaultdict(lambda: {"level": "", "steps": defaultdict(dict)})
    bad = Counter()
    for r in progress:
        b = r["branch"].strip()
        if b not in rules["branches"]:
            bad["unknown branch"] += 1; continue
        k = kids[r["trailman"]]
        k["level"] = r["level"].strip()
        sn = r["step_number"].strip()
        key = int(sn) if sn.isdigit() else sn.upper()
        k["steps"][b][key] = r["completed"].strip().lower() in ("yes", "y", "true", "1", "x")
    for kname, k in kids.items():
        missing_b = [b for b in rules["branches"] if b not in k["steps"]]
        if missing_b:
            warn.append(f"INCOMPLETE DATA: a Trailman ({k['level']}) has no rows for {len(missing_b)} branch(es): {', '.join(missing_b)}; those branches are skipped for him.")
    if bad:
        warn.append(f"Rows ignored: {dict(bad)}")
    match = match_members(list(kids), youth) if youth else {k: None for k in kids}

    out = args.out or P(g("run", "out_dir", "output"))
    out = os.path.join(out, f"{coh.isoformat()}-coh") if not args.exact_out else out
    os.makedirs(os.path.join(out, "trailmen"), exist_ok=True)
    cfg = {"as_of": as_of, "head_start": g("options", "include_head_start", "yes").lower() == "yes",
           "progress_date": dt.date.fromtimestamp(os.path.getmtime(paths["progress"])).isoformat(), "planned_text": planned_text}
    nsug = int(g("options", "suggest_per_branch", "3"))
    summary, cnt = [], Counter()
    lvl_order = {l: i for i, l in enumerate(WOODLANDS)}
    for i, kname in enumerate(sorted(kids, key=lambda n: (lvl_order.get(kids[n]["level"], 9), n.lower())), 1):
        k = kids[kname]
        last, first = split_name(kname)
        m = match[kname]
        if m and (m.get("Nickname") or "").strip():
            first = m["Nickname"].strip()
        first = first[:1].upper() + first[1:]
        kid = {"first": first, "last": last[:1].upper() + last[1:], "level": k["level"], "earned": [],
               "sylvan": sum(1 for b in rules["branches"] if (pins.get((kname, b), {}).get("sylvan_star_earned") or "").strip().lower() in ("yes", "y", "true", "1"))}
        results = []
        for b, steps in k["steps"].items():
            p = pins.get((kname, b), {})
            if (p.get("branch_pin_earned") or "").strip().lower() in ("yes", "y", "true", "1"):
                kid["earned"].append(b); continue
            mine = [mm for mm in window if mm["branch"] == b and not steps.get(mm["step"])]
            now, later, oc, oe = pin_status(rules, b, steps, {mm["step"] for mm in mine})
            st = classify(now, later)
            pick, allf = pick_fha(fha, k["level"], b, nsug)
            names = rules["branches"][b]["steps"]
            results.append({"branch": b, "status": st, "now": now, "later": later,
                            "need_text": need_words(later if st != "ready" else now, rules, b, oc, oe),
                            "meeting_dates": sorted({mm["date"] for mm in mine}), "lessons": sorted(mine, key=lambda mm: mm["date"]), "fha_pick": pick, "fha_all": allf,
                            "open_core_names": [names[j - 1] for j in oc], "open_elec_names": [names[j - 1] for j in oe]})
            if st in ("home", "head_start") and not allf:
                warn.append(f"NO FHA LIST for level {k['level']} / {b}; check fha.json.")
        contacts = parent_contacts(m, adults)
        sid = safe_id(i, kname)
        d = os.path.join(out, "trailmen", sid)
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, "report.md"), "w", encoding="utf-8") as fh:
            fh.write(build_report(kid, results, fha.get("source", "fha.json"), coh, cfg, rules))
        with open(os.path.join(d, "email.txt"), "w", encoding="utf-8") as fh:
            fh.write(build_email(cfg, kid, contacts, results, None, coh, back_by, fha, rules))
        c = Counter(x["status"] for x in results)
        cnt.update(c); cnt["kids"] += 1
        cnt["no_contact"] += 0 if contacts else 1
        kind = ("at home" if any(x["status"] == "home" for x in results) else
            "all caught up" if not results else "no at-home work")
        cnt["kind_" + kind] += 1
        summary.append({"break_work": kind, "id": sid, "trailman": f"{kid['first']} {kid['last']}", "level": k["level"],
                        "earned": len(kid["earned"]), "sylvan_stars": kid["sylvan"], "home": ", ".join(x["branch"] for x in results if x["status"] == "home"),
                        "meeting": ", ".join(x["branch"] for x in results if x["status"] == "meeting"),
                        "ready_check": ", ".join(x["branch"] for x in results if x["status"] == "ready"),
                        "head_start": c["head_start"], "parent_email": "yes" if contacts else "NO"})
    navadv = [y for y in youth if (y.get("Current Level") or "").strip() in NAV_ADV]
    other = [y for y in youth if (y.get("Current Level") or "").strip() not in NAV_ADV + WOODLANDS]
    unmatched_members = [y for y in youth if (y.get("Current Level") or "").strip() in WOODLANDS
                         and not any(match[k] is y for k in match)]
    if navadv:
        warn.append(f"SKIPPED {len(navadv)} Navigator/Adventurer youth: their advancement (Trail Badges, not branch pins) has no import yet. Branch pins are Woodlands Trail only.")
    if unmatched_members:
        warn.append(f"ROSTER: {len(unmatched_members)} Woodlands youth in the Members export have no progress rows (left the troop, or progress not saved).")
    if cnt["no_contact"]:
        warn.append(f"NO EMAIL: {cnt['no_contact']} Trailman report(s) have no parent email (not found in the Members export). Download a fresh Members export and rerun.")
    if cnt["kids"] == 0:
        raise SourceError("No Trailmen were found in the progress file, so no reports were written.")

    with open(os.path.join(out, "summary.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(summary[0]))
        w.writeheader(); w.writerows(summary)
    S = [f"# Advancement gap: Court of Honor {fmt_day(coh)}, {coh.year}", "",
         f"Run {dt.datetime.now():%Y-%m-%d %H:%M} (tool {VERSION}); as of {as_of}; report-back date in emails: {fmt_day(back_by)}.", "",
         f"- Trailmen with reports: {cnt['kids']}",
         f"- Pins doable at home (1 item left, 2 Family Home Activities): {cnt['home']}",
         f"- Pins that finish at a planned meeting before the CoH: {cnt['meeting']}",
         f"- Pins that show every requirement done but are not marked earned (check Connect): {cnt['ready']}",
         f"- Pins 2+ items away (after this CoH): {cnt['head_start']}",
         f"- Reports without a parent email: {cnt['no_contact']}",
         f"- Trailmen all caught up (all seven branch pins earned): {cnt['kind_all caught up']}",
         f"- Trailmen with no at-home makeup work, but not all pins earned: {cnt['kind_no at-home work']}",
         f"- Trailmen with at-home work (1+ pins finishable with Family Home Activities): {cnt['kind_at home']}",
         f"- Sylvan Stars earned (branch stars): {sum(s['sylvan_stars'] for s in summary)}", "",
         "## By patrol", "", "| Patrol | Trailmen | Branch pins earned | Sylvan Stars earned | At-home pins | All caught up | No at-home work | At-home work | No parent email |",
         "|---|---|---|---|---|---|---|---|---|",
         *[f"| {lv} | " + " | ".join(str(v) for v in (
        sum(1 for s in summary if s["level"] == lv),
        sum(s["earned"] for s in summary if s["level"] == lv),
        sum(s["sylvan_stars"] for s in summary if s["level"] == lv),
        sum(len([b for b in s["home"].split(", ") if b]) for s in summary if s["level"] == lv),
        sum(1 for s in summary if s["level"] == lv and s["break_work"] == "all caught up"),
        sum(1 for s in summary if s["level"] == lv and s["break_work"] == "no at-home work"),
        sum(1 for s in summary if s["level"] == lv and s["break_work"] == "at home"),
        sum(1 for s in summary if s["level"] == lv and s["parent_email"] == "NO"))) + " |" for lv in WOODLANDS],
         "",
         "## Warnings", *([f"- {w_}" for w_ in warn] or ["- none"]), "",
         "## Closest to completion (by Trailman)", "",
         "| # | Trailman | Level | Earned | At home | At a meeting | Check Connect | 2+ away | Email |", "|---|---|---|---|---|---|---|---|---|"]
    for s in sorted(summary, key=lambda s: (-len(s["home"].split(", ")) if s["home"] else 0, s["id"])):
        S.append(f"| {s['id']} | {s['trailman']} | {s['level']} | {s['earned']} | {s['home'] or '-'} | {s['meeting'] or '-'} | {s['ready_check'] or '-'} | {s['head_start']} | {s['parent_email']} |")
    byb = Counter(b for s in summary for b in s["home"].split(", ") if b)
    S += ["", "## At-home pins by branch", *[f"- {b}: {n}" for b, n in byb.most_common()], "",
          "## Planned meetings credited", f"- {planned_text}", "",
          "Nothing was sent. Review each trailmen/<id>/email.txt and send it yourself."]
    with open(os.path.join(out, "summary.md"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(S) + "\n")
    with open(os.path.join(out, "run-log.txt"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(log + ["WARNINGS:"] + warn) + "\n")
    print(f"OK: {cnt['kids']} Trailmen, {cnt['home']} at-home pins, {cnt['meeting']} meeting pins, {cnt['ready']} check-Connect, "
          f"{cnt['no_contact']} without email, {len(warn)} warning(s). Output: {out}")
    for w_ in warn:
        print("WARNING: " + w_)
    return out, cnt, warn


def main(argv=None):
    ap = argparse.ArgumentParser(description="Per-Trailman at-home advancement plans before a Court of Honor (never sends anything).")
    ap.add_argument("-c", "--config", default=os.environ.get("TLAG_CONFIG", os.path.join(HERE, "config", "settings.ini")))
    for k in ("progress", "pins", "members", "adults", "plan", "fha"):
        ap.add_argument("--" + k)
    ap.add_argument("--coh-date"); ap.add_argument("--as-of"); ap.add_argument("--out")
    ap.add_argument("--exact-out", action="store_true", help="write straight into --out (no <date>-coh subfolder)")
    ap.add_argument("--no-plan", action="store_true"); ap.add_argument("--no-contacts", action="store_true")
    ap.add_argument("--strict", action="store_true", help="exit 3 if any warning")
    ap.add_argument("--version", action="version", version=VERSION)
    a = ap.parse_args(argv)
    try:
        out, cnt, warn = run(a)
    except SourceError as e:
        die(str(e))
    if a.strict and warn:
        sys.exit(3)


if __name__ == "__main__":
    main()
