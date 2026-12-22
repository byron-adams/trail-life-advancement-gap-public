#!/usr/bin/env python3
"""Build fha.json from the text of TLUSA 'Family Home Activities for Woodlands Trail' (doc 31836).

Usage: python3 tools/build_fha.py fha.txt -o data/fha.json
Get fha.txt with: pdftotext -layout? (use plain: pdftotext "Family Home Activities ... .pdf" fha.txt)
The activity text is Trail Life USA copyrighted material, so fha.json lives in data/ (git-ignored).
"""
import argparse, json, re, sys
LEVEL = re.compile(r"^Family Home Activities for (Fox|Hawk|Mountain Lion) Trailmen\s*$")
BRANCH = re.compile(r"^(Heritage|Hobbies|Life Skills|Outdoor Skills|Science and Technology|Sports and Fitness|Values) Branch\s*$")
ITEM = re.compile(r"^(\d+)\.\s+(.*)")
SKIP = re.compile(r"^(-- \d+ of \d+ --|TLUSA .*\|.*|Two may replace.*)$")
MAP = {"Science and Technology": "Science & Technology", "Sports and Fitness": "Sports & Fitness"}

def parse(text):
    levels, lv, br, cur = {}, None, None, None
    for raw in text.splitlines():
        line = raw.strip()
        if not line or SKIP.match(line):
            continue
        m = LEVEL.match(line)
        if m:
            lv, br, cur = m.group(1), None, None; levels.setdefault(lv, {}); continue
        m = BRANCH.match(line)
        if m and lv:
            br = MAP.get(m.group(1), m.group(1)); levels[lv].setdefault(br, []); cur = None; continue
        if not (lv and br):
            continue
        m = ITEM.match(line)
        if m and int(m.group(1)) == len(levels[lv][br]) + 1:
            cur = {"n": int(m.group(1)), "text": m.group(2)}; levels[lv][br].append(cur)
        elif cur:
            cur["text"] += " " + line
    return levels

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("txt"); ap.add_argument("-o", "--out", required=True)
    ap.add_argument("--source", default="TLUSA Family Home Activities for Woodlands Trail, doc 31836 (06-29-2019)")
    a = ap.parse_args()
    levels = parse(open(a.txt, encoding="utf-8").read())
    n = {l: {b: len(v) for b, v in bs.items()} for l, bs in levels.items()}
    if not levels or any(len(bs) != 7 for bs in levels.values()):
        sys.exit(f"FAILED: expected 3 levels x 7 branches, got {n}")
    json.dump({"source": a.source, "levels": levels}, open(a.out, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    print("OK", n)

if __name__ == "__main__":
    main()
