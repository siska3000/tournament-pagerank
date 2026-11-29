import os, sys, tempfile, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from collections import defaultdict
from datetime import date
from parser import load_matches, load_matches_report, parse_score, parse_date, ParseError, teams_of

DATA = os.path.join(os.path.dirname(__file__), "..", "data")


def write(text):
    f = tempfile.NamedTemporaryFile("w", suffix=".csv", delete=False, encoding="utf-8")
    f.write(text); f.close()
    return f.name


def table(matches):
    t = defaultdict(lambda: dict(W=0, D=0, L=0, GF=0, GA=0))
    for m in matches:
        for tm, gf, ga in ((m.team1, m.score1, m.score2), (m.team2, m.score2, m.score1)):
            s = t[tm]; s["GF"] += gf; s["GA"] += ga
            s["W" if gf > ga else "D" if gf == ga else "L"] += 1
    return t


class SmallHandChecked(unittest.TestCase):
    def test_three_matches(self):
        p = write("team1,team2,score1,score2,date\nA,B,2,1,2025-01-01\nB,C,0,0,2025-01-08\nC,A,1,3,2025-01-15\n")
        ms = load_matches(p)
        self.assertEqual(len(ms), 3)
        t = table(ms)
        self.assertEqual(t["A"], dict(W=2, D=0, L=0, GF=5, GA=2))
        self.assertEqual(t["B"], dict(W=0, D=1, L=1, GF=1, GA=2))
        self.assertEqual(t["C"], dict(W=0, D=1, L=1, GF=1, GA=3))


class EdgeCases(unittest.TestCase):
    def test_bom_semicolon_spaces(self):
        p = write("\ufeffteam1;team2;score1;score2;date\n  A  ;B;1;0;01/02/2025\n")
        ms = load_matches(p)
        self.assertEqual((ms[0].team1, ms[0].date), ("A", date(2025, 2, 1)))

    def test_bad_rows_skipped_and_reported(self):
        p = write("team1,team2,score1,score2,date\nA,B,x,1,2025-01-01\nA,A,1,1,2025-01-01\nA,B,1,-1,2025-01-01\nA,B,1,1,bad\nA,B,1,1,2025-01-01\n")
        ms, errs = load_matches_report(p)
        self.assertEqual(len(ms), 1)
        self.assertEqual(len(errs), 4)

    def test_strict_raises(self):
        p = write("team1,team2,score1,score2,date\nA,B,x,1,2025-01-01\n")
        with self.assertRaises(ParseError):
            load_matches(p, strict=True)

    def test_missing_column(self):
        p = write("a,b\n1,2\n")
        with self.assertRaises(ParseError):
            load_matches(p)

    def test_empty_file(self):
        with self.assertRaises(ParseError):
            load_matches(write(""))

    def test_header_only(self):
        self.assertEqual(load_matches(write("team1,team2,score1,score2,date\n")), [])

    def test_score_and_season(self):
        self.assertEqual(parse_score("4–3"), (4, 3))
        self.assertEqual(parse_score("1–1 (a.e.t.)"), (1, 1))
        self.assertEqual(parse_date("1955–56"), date(1956, 5, 31))
        self.assertEqual(parse_date("1999–2000"), date(2000, 5, 31))


class RealDatasets(unittest.TestCase):
    def test_premier_league_matches_official_table(self):
        ms = load_matches(os.path.join(DATA, "E0_2025_26.csv"), "football-data", strict=True)
        self.assertEqual(len(ms), 380)
        self.assertEqual(len(teams_of(ms)), 20)
        t = table(ms)
        # перевірено за офіційною підсумковою таблицею сезону
        self.assertEqual(t["Arsenal"], dict(W=26, D=7, L=5, GF=71, GA=27))
        self.assertEqual(t["Man City"], dict(W=23, D=9, L=6, GF=77, GA=35))
        self.assertEqual(t["Man United"], dict(W=20, D=11, L=7, GF=69, GA=50))

    def test_international_results_large(self):
        path = os.path.join(DATA, "results.csv")
        if not os.path.exists(path):
            self.skipTest("results.csv не завантажено")
        ms = load_matches(path, "intl-results", strict=True)
        self.assertGreater(len(ms), 50000)
        self.assertEqual(ms[0].date, date(1872, 11, 30))
        self.assertEqual((ms[0].team1, ms[0].team2, ms[0].score1, ms[0].score2), ("Scotland", "England", 0, 0))

    def test_ucl_finals(self):
        ms, errs = load_matches_report(os.path.join(DATA, "ucl_finals.csv"), "ucl-finals")
        print(f"\nфінали: {len(ms)} матчів, помилок {len(errs)}", errs[:3])
        self.assertGreater(len(ms), 60)


if __name__ == "__main__":
    unittest.main(verbosity=2)
