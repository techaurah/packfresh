import json, subprocess, sys, tempfile, unittest
from datetime import date
from pathlib import Path
import packfresh

def write(root, name, text):
    p = Path(root) / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")
    return p

GOOD = "---\nowner: ops\nsource: price list v3\nreview_by: 2027-06-01\n---\n# Prices\nBasic plan is 497 dollars.\n"

class PackFreshTests(unittest.TestCase):
    def test_clean_pack_scores_100(self):
        with tempfile.TemporaryDirectory() as d:
            write(d, "prices.md", GOOD)
            r = packfresh.audit(d, today=date(2026, 12, 20))
            self.assertEqual(r["score"], 100)
            self.assertEqual(r["files"][0]["findings"], [])
            self.assertEqual(len(r["manifest_sha256"]), 64)

    def test_expired_and_missing_fields(self):
        with tempfile.TemporaryDirectory() as d:
            write(d, "old.md", "# Old offer\nreview_by: 2026-01-01\nDiscount ends soon.\n")
            r = packfresh.audit(d, today=date(2026, 12, 20))
            f = r["files"][0]["findings"]
            self.assertIn("expired", f)
            self.assertIn("missing-owner", f)
            self.assertIn("missing-source", f)
            self.assertEqual(r["score"], 0)

    def test_secret_and_duplicate_title(self):
        with tempfile.TemporaryDirectory() as d:
            write(d, "a.md", GOOD.replace("Prices", "Same Title") + "api_key: abc123\n")
            write(d, "b.md", GOOD.replace("Prices", "Same Title"))
            r = packfresh.audit(d, today=date(2026, 12, 20))
            allf = [x for f in r["files"] for x in f["findings"]]
            self.assertIn("secret-like-line", allf)
            self.assertEqual(allf.count("duplicate-title"), 2)

    def test_cli_json_and_fail_gate(self):
        with tempfile.TemporaryDirectory() as d:
            write(d, "old.md", "# Old\nowner: ops\nsource: notes\nreview_by: 2020-01-01\n")
            out = subprocess.run([sys.executable, "packfresh.py", d, "--json",
                                  "--today", "2026-12-20", "--fail-on-expired"],
                                 capture_output=True, text=True)
            self.assertEqual(out.returncode, 1)
            self.assertEqual(json.loads(out.stdout)["counts"]["expired"], 1)

    def test_expiring_soon_window(self):
        with tempfile.TemporaryDirectory() as d:
            write(d, "soon.md", GOOD.replace("2027-06-01", "2027-01-05"))
            r = packfresh.audit(d, today=date(2026, 12, 20), warn_days=30)
            self.assertIn("expiring-soon", r["files"][0]["findings"])

if __name__ == "__main__":
    unittest.main()
