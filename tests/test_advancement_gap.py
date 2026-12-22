#!/usr/bin/env python3
"""Offline tests on synthetic data only. Run: python3 -m unittest discover -s tests -v"""
import os, shutil, subprocess, sys, tempfile, unittest
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
TOOL = os.path.join(ROOT, "advancement_gap.py")
subprocess.run([sys.executable, os.path.join(HERE, "make_sample.py")], check=True, capture_output=True)


def run(*args, sample=None):
    return subprocess.run([sys.executable, TOOL, "-c", os.path.join(sample, "settings.ini"), *args], capture_output=True, text=True)


class T(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.s = os.path.join(self.tmp, "sample")
        shutil.copytree(os.path.join(HERE, "sample"), self.s)
        self.out = os.path.join(self.tmp, "out")

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def read(self, *p):
        with open(os.path.join(self.out, "2027-01-14-coh", *p), encoding="utf-8") as fh:
            return fh.read()

    def test_1_normal_run(self):
        r = run("--out", self.out, sample=self.s)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("4 Trailmen", r.stdout)
        summ = self.read("summary.md")
        self.assertIn("Court of Honor Thursday, January 14, 2027", summ)
        # Alpha: Values (HTT only) + Heritage (1 elective) at home
        a = self.read("trailmen", "02-AlphaT", "email.txt")
        self.assertIn("To: parent.testman@example.com", a)
        self.assertNotIn("alpha.kid@example.com", a)   # youth's own address is not used
        self.assertIn("Hi Pat,", a)
        self.assertIn("Merry Christmas!", a)
        self.assertIn("2 branch pins: Heritage, Values", a.replace("Values, Heritage", "Heritage, Values"))
        self.assertNotIn("God Bless", a)                 # Gmail signature adds it
        # Bravo (nickname Bee): S&T finishes at Dec 17 meeting; S&F at home but depends on Dec 17 Soccer
        b = self.read("trailmen", "03-BravoS", "email.txt")
        self.assertIn("Sports & Fitness (still needs a Hit the Trail outing, and he needs to be at our Thursday, December 17 meeting for Soccer)", b)
        self.assertIn("Science & Technology by being at our Thursday, December 17 meeting", b)
        # Delta: all done but not marked earned -> check Connect; no email on file
        d = self.read("trailmen", "01-DeltaM", "email.txt")
        self.assertIn("no parent email on file", d)
        self.assertIn("check Connect): 1", summ)
        # warnings: Navigator skipped, unmatched plan lesson, no email
        self.assertIn("SKIPPED 1 Navigator/Adventurer", r.stdout)
        self.assertIn("Mystery lesson", r.stdout)
        self.assertIn("NO EMAIL: 1", r.stdout)
        # Charlie: head start only
        c = self.read("trailmen", "04-CharlieF", "email.txt")
        self.assertIn("head start", c)

    def test_2_missing_plan_fails_clearly(self):
        os.remove(os.path.join(self.s, "meeting-plan.csv"))
        r = run("--out", self.out, sample=self.s)
        self.assertEqual(r.returncode, 2)
        self.assertIn("FAILED: Troop meeting plan not found", r.stderr)
        self.assertFalse(os.path.exists(os.path.join(self.out, "2027-01-14-coh")))

    def test_3_no_plan_needs_date_and_warns(self):
        os.remove(os.path.join(self.s, "meeting-plan.csv"))
        r = run("--out", self.out, "--no-plan", sample=self.s)
        self.assertEqual(r.returncode, 2)
        self.assertIn("No Court of Honor date", r.stderr)
        r = run("--out", self.out, "--no-plan", "--coh-date", "2027-01-14", sample=self.s)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("NO PLAN", self.read("summary.md"))

    def test_4_missing_or_empty_progress_fails(self):
        os.remove(os.path.join(self.s, "progress.csv"))
        r = run("--out", self.out, sample=self.s)
        self.assertEqual(r.returncode, 2)
        self.assertIn("Advancement progress file (progress.csv) not found", r.stderr)
        with open(os.path.join(self.s, "progress.csv"), "w") as fh:
            fh.write("trailman,level,branch,step_number,step_name,completed\n")
        r = run("--out", self.out, sample=self.s)
        self.assertEqual(r.returncode, 2)
        self.assertIn("has no rows", r.stderr)

    def test_5_missing_members_fails_unless_no_contacts(self):
        os.remove(os.path.join(self.s, "members.csv"))
        r = run("--out", self.out, sample=self.s)
        self.assertEqual(r.returncode, 2)
        self.assertIn("Connect Members export not found", r.stderr)
        r = run("--out", self.out, "--no-contacts", sample=self.s)
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_6_stale_progress_warns_and_strict_exits_3(self):
        ini = os.path.join(self.s, "settings.ini")
        with open(ini) as fh:
            txt = fh.read()
        with open(ini, "w") as fh:
            fh.write(txt.replace("warn_if_older_days = 36500", "warn_if_older_days = 1"))
        p = os.path.join(self.s, "progress.csv")
        os.utime(p, (0, 0))
        r = run("--out", self.out, "--strict", sample=self.s)
        self.assertEqual(r.returncode, 3, r.stderr)
        self.assertIn("STALE", r.stdout)


if __name__ == "__main__":
    unittest.main()
