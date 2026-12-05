"""bin/vibe-eval runs offline and vibe understanding does not regress below the measured baseline.

    python3 -m unittest discover -s tests
"""
import json
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from support import clean_env  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
RECALL_FLOOR = 0.75  # 0.522 when the set was written; 0.781 after typo tolerance and lexicon gaps (dev set, optimistic: QA's held-out set is the headline). Raise it as vibes.py improves.
DATA = json.loads((ROOT / "tests" / "data" / "vibe_eval.json").read_text())


class VibeEvalTest(unittest.TestCase):
    def test_labels_are_real_tags_and_terms_are_unique(self):
        vocab = set(DATA["vocab"])
        texts = [t["text"] for t in DATA["terms"]]
        self.assertEqual(len(texts), len(set(texts)))
        self.assertGreaterEqual(len(texts), 30)
        for t in DATA["terms"]:
            self.assertTrue(t["expect"], t["text"])
            self.assertEqual([x for x in t["expect"] if x not in vocab], [], t["text"])

    def test_script_runs_offline_and_recall_stays_above_the_floor(self):
        p = subprocess.run([sys.executable, "-B", str(ROOT / "bin" / "vibe-eval"), "--json"], capture_output=True,
                           text=True, env=clean_env(), timeout=60)
        self.assertEqual(p.returncode, 0, p.stderr)
        out = json.loads(p.stdout)
        self.assertEqual(len(out["rows"]), len(DATA["terms"]))
        overall = out["overall"]["all"]
        self.assertGreaterEqual(overall["recall"], RECALL_FLOOR)
        for r in out["rows"]:
            self.assertTrue(0 <= r["recall"] <= 1 and 0 <= r["precision"] <= 1, r["text"])
        # the table output works too, and --min-recall turns the floor into an exit code
        ok = subprocess.run([sys.executable, "-B", str(ROOT / "bin" / "vibe-eval"), "--min-recall", str(RECALL_FLOOR)],
                            capture_output=True, text=True, env=clean_env(), timeout=60)
        self.assertEqual(ok.returncode, 0, ok.stderr)
        self.assertIn("resolve to nothing", ok.stdout)
        bad = subprocess.run([sys.executable, "-B", str(ROOT / "bin" / "vibe-eval"), "--min-recall", "1.01"],
                             capture_output=True, text=True, env=clean_env(), timeout=60)
        self.assertEqual(bad.returncode, 1)


    def test_results_do_not_depend_on_the_hash_seed(self):
        # tags are iterated from a set; the summary's tie-break once followed that order, so scores moved between runs
        outs = {subprocess.run([sys.executable, "-B", str(ROOT / "bin" / "vibe-eval"), "--json"], capture_output=True,
                               text=True, env=clean_env(PYTHONHASHSEED=str(seed)), timeout=60).stdout for seed in range(6)}
        self.assertEqual(len(outs), 1)

if __name__ == "__main__":
    unittest.main()
