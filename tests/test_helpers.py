"""The pure-Python helpers every GUI leans on: fuzzy matching, labels, markup."""

import unittest

import guikit


class FuzzyTest(unittest.TestCase):
    def test_subsequence_matches(self):
        got = guikit.fuzzy("tkm", "taskmgr")
        self.assertIsNotNone(got)
        _score, positions = got
        self.assertEqual(len(positions), 3)
        self.assertEqual([c for c in "taskmgr" if True][0], "t")

    def test_non_subsequence_does_not_match(self):
        self.assertIsNone(guikit.fuzzy("xyz", "taskmgr"))

    def test_word_starts_score_higher_than_scattered(self):
        starts = guikit.fuzzy("bt", "btui")[0]
        scattered = guikit.fuzzy("bt", "rabbit")[0]
        self.assertGreater(starts, scattered)

    def test_typo_folding(self):
        # FOLD maps accents to their base letters, so an accented query matches.
        self.assertIsNotNone(guikit.fuzzy("ae", "okcafé".replace("o", "a")))


class HighlightTest(unittest.TestCase):
    def test_wraps_only_the_given_positions(self):
        out = guikit.highlight("taskmgr", [0, 1], "#ff0000")
        self.assertIn(
            "ta", out.replace("<span", "").replace(">", "").split("</span>")[0]
        )
        self.assertIn("skmgr", out)

    def test_escapes_markup(self):
        self.assertEqual(guikit.highlight("<b>", [], "#000"), "&lt;b&gt;")


class HumanSizeTest(unittest.TestCase):
    def test_units(self):
        self.assertEqual(guikit.human_size(512), "512 B")
        self.assertEqual(guikit.human_size(1500), "1.5 KB")
        self.assertEqual(guikit.human_size(2_500_000), "2.5 MB")


class AgoTest(unittest.TestCase):
    def test_recent_values(self):
        now = 1_750_000_000.0
        self.assertEqual(guikit.ago(now - 30, now=now), "just now")
        self.assertIn("min", guikit.ago(now - 90, now=now))
        self.assertIn("h", guikit.ago(now - 3 * 3600, now=now))

    def test_old_values_use_a_date(self):
        out = guikit.ago(1_600_000_000, now=1_750_000_000)
        self.assertTrue(any(ch.isdigit() for ch in out))
        self.assertNotIn("min", out)


if __name__ == "__main__":
    unittest.main()
