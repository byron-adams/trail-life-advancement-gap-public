# trail-life-advancement-gap

Before each Court of Honor, turn every Woodlands Trail Trailman's current Connect advancement into a short, personal at-home plan for his parents: which branch pins he can still finish, and which Trail Life Family Home Activities they can do together (for example over Christmas break) to get there.

- **Runs on:** any computer with Python 3.8+ (standard library only). Offline: no network, no AI, no logins.
- **Never sends anything.** It writes files. The leader reviews each email and sends it himself.
- **No personal data in this repo.** Real exports, settings and output live outside the repo (or in git-ignored data/ and output/). Tests use made-up Trailmen.

## How it decides

For each Trailman and each branch pin he has not earned (rules and sources: [docs/data-sources.md](docs/data-sources.md)):

1. Count completed core steps, electives and Hit the Trail from Connect.
2. Credit Woodlands lessons in the meeting plan between today and the Court of Honor (assumes he attends; the email says which meeting he needs).
3. Classify the pin:
   - **At home:** exactly one item left (a step or the Hit the Trail). Two Family Home Activities can replace one missed step or Hit the Trail per pin, with the Trail Guide's OK (TLUSA doc 31836). The email suggests a few activities for his level and branch; parents pick two.
   - **At a meeting:** finishes at a planned meeting before the CoH.
   - **Check Connect:** every requirement shows done but the pin is not marked earned.
   - **Head start:** two or more items left; finishes after this CoH. If he has no at-home pin, the email offers a head start on one.
4. Activities that need travel (visit, tour, attend, park, ...) are listed after the ones you can do at home.

## Contents

| Path | What it is |
|---|---|
| `advancement_gap.py` | The program |
| `tools/build_fha.py` | Builds data/fha.json from the text of the Family Home Activities PDF |
| `config/requirements.json` | Branch pin counts and step names (from Connect) |
| `config/settings.example.ini` | Settings template (CoH date, input paths) |
| `docs/data-sources.md` | Every rule with its source; UNVERIFIED items |
| `tests/` | Offline tests and a synthetic data generator |

## Setup (once)

    git clone https://github.com/byron-adams/trail-life-advancement-gap-public.git
    cd trail-life-advancement-gap
    mkdir -p ../tlag-data ../tlag-output          # keep real data OUTSIDE the repo
    cp config/settings.example.ini ../tlag-data/settings.ini   # then edit paths
    pdftotext "31836 Family Home Activities for Woodlands Trail - Year 1 (1 of 2).pdf" ../tlag-data/fha.txt
    python3 tools/build_fha.py ../tlag-data/fha.txt -o ../tlag-data/fha.json
    bash tests/run_tests.sh

The Family Home Activities PDF is attached to each branch's Family Home Activity items in Connect (all four copies are the same document).

## Before each Court of Honor (rerun steps)

1. **Advancement:** in Connect, save the 7 Woodlands branch grid pages and run `makeup-day` (see trail-life-makeup-day). Copy `~/TrailLife/makeup/output/latest/progress.csv` and `pins.csv` to your data folder.
2. **Contacts:** download a fresh Members export (CSV) from Connect into the data folder as members.csv.
3. **Plan:** export the meeting plan sheet as CSV (meeting-plan.csv). Make sure the next Court of Honor row and the lessons before it are right. Add extra lessons with `planned_extra` if needed.
4. **Settings:** set `coh_date` (or leave blank to use the plan) and `as_of`.
5. **Run:**

        python3 advancement_gap.py -c ../tlag-data/settings.ini

   It prints counts and WARNINGS (stale files, unmatched lessons, Trailmen without a parent email, skipped Navigators/Adventurers).
6. **Review:** read `<out>/<coh-date>-coh/summary.md`, then each `trailmen/<id>/email.txt` (To, Subject, body). Fix anything, then send each one yourself. Emails carry no typed sign-off (the Gmail signature adds it).
7. After the CoH, rerun with the next date.

Exit codes: 0 done; 2 a required source is missing or unusable (message says what and how to get it, nothing is written); 3 with `--strict` when any warning was raised.

Options: `--coh-date`, `--as-of`, `--out`, `--no-plan` (no meetings credited; needs a CoH date), `--no-contacts` (emails without addresses), `--strict`, and per-file overrides (`--progress`, `--pins`, `--members`, `--adults`, `--plan`, `--fha`).

## Environment variables

- `TLAG_CONFIG` (optional): path to the settings file. No secrets are used.

## Limits

- Woodlands Trail branch pins only. Navigators/Adventurers are counted and listed as skipped.
- Family Home Activity credits already used in Connect are not in the grid export; a pin can use the substitution only once.
- Planned lessons assume attendance; rerun after each meeting is recorded.

## Security

Never commit credentials, tokens, keys, `.env` files, or personal data (names, emails, phones, progress exports, output). Run `gitleaks dir .` and a manual grep before every push.

## License

Licensed under the [MIT License](LICENSE).
