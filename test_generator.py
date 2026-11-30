import os, sys, tempfile, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from collections import Counter, defaultdict
from generator import generate_tournament, round_robin_pairs, save_matches, save_strengths
from parser import load_matches


def kendall_tau(x, y):
    n, c, d = len(x), 0, 0
    for i in range(n):
        for j in range(i + 1, n):
            p = (x[i] - x[j]) * (y[i] - y[j])
            c += p > 0
            d += p < 0
    return (c - d) / (n * (n - 1) / 2)


def points(ms):
    pts = defaultdict(int)
    for m in ms:
        pts[m.team1] += 3 if m.score1 > m.score2 else 1 if m.score1 == m.score2 else 0
        pts[m.team2] += 3 if m.score2 > m.score1 else 1 if m.score1 == m.score2 else 0
    return pts


class Schedule(unittest.TestCase):
    def test_round_robin_complete(self):
        for n in (2, 3, 4, 7, 10):
            pairs = [frozenset(p) for r in round_robin_pairs(n) for p in r]
            self.assertEqual(len(pairs), n * (n - 1) // 2)
            self.assertEqual(len(set(pairs)), len(pairs))


class Generator(unittest.TestCase):
    def test_counts_and_each_pair_rounds_times(self):
        ms, st = generate_tournament(6, rounds=3, seed=1)
        self.assertEqual(len(ms), 15 * 3)
        self.assertEqual(len(st), 6)
        c = Counter(frozenset((m.team1, m.team2)) for m in ms)
        self.assertTrue(all(v == 3 for v in c.values()))

    def test_seed_reproducible(self):
        a = generate_tournament(8, 2, seed=42)
        b = generate_tournament(8, 2, seed=42)
        c = generate_tournament(8, 2, seed=43)
        self.assertEqual(a, b)
        self.assertNotEqual(a, c)

    def test_scores_valid(self):
        for mode in ("poisson", "bradley-terry"):
            ms, _ = generate_tournament(10, 2, seed=3, mode=mode)
            self.assertTrue(all(m.score1 >= 0 and m.score2 >= 0 for m in ms))
            self.assertTrue(all(m.team1 != m.team2 for m in ms))

    def test_strength_recovered_by_results(self):
        # сильніші команди мають в середньому набирати більше очок
        for mode in ("poisson", "bradley-terry"):
            ms, st = generate_tournament(20, 4, seed=7, mode=mode)
            pts = points(ms)
            teams = list(st)
            tau = kendall_tau([st[t] for t in teams], [pts[t] for t in teams])
            self.assertGreater(tau, 0.5, f"{mode}: tau={tau:.2f}")

    def test_custom_strengths_extreme(self):
        ms, st = generate_tournament(4, 5, seed=2, strengths=[100, 1, 1, 1], mode="bradley-terry")
        pts = points(ms)
        self.assertEqual(max(pts, key=pts.get), "Team 1")

    def test_unbeaten(self):
        ms, st = generate_tournament(10, 3, seed=5, strengths=[1] * 10, unbeaten_team=4)
        t = list(st)[4]
        for m in ms:
            if m.team1 == t:
                self.assertGreaterEqual(m.score1, m.score2)
            if m.team2 == t:
                self.assertGreaterEqual(m.score2, m.score1)

    def test_validation(self):
        with self.assertRaises(ValueError): generate_tournament(1)
        with self.assertRaises(ValueError): generate_tournament(3, rounds=0)
        with self.assertRaises(ValueError): generate_tournament(3, strengths=[1, 2])
        with self.assertRaises(ValueError): generate_tournament(3, strengths=[1, 2, 0])
        with self.assertRaises(ValueError): generate_tournament(3, names=["a", "a", "b"])
        with self.assertRaises(ValueError): generate_tournament(3, unbeaten_team=3)
        with self.assertRaises(ValueError): generate_tournament(3, mode="x")

    def test_roundtrip_through_parser(self):
        ms, st = generate_tournament(8, 2, seed=9)
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "t.csv")
            save_matches(ms, p)
            save_strengths(st, os.path.join(d, "s.csv"))
            self.assertEqual(load_matches(p, strict=True), sorted(ms, key=lambda m: m.date))


if __name__ == "__main__":
    unittest.main(verbosity=2)
