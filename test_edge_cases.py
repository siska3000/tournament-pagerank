"""Граничні випадки для всього проєкту: parser -> graph -> pr -> cli (+ index.html).

Перший рядок docstring кожного тесту — це питання, яке можуть задати на захисті.
Нижче в docstring — коротка відповідь. Запуск з виводом питань:

    python -m unittest test_edge_cases -v

Тести з позначкою @unittest.expectedFailure — це знайдені слабкі місця,
які ще не виправлені. Коли їх виправлять, unittest напише "unexpected success" —
тоді декоратор треба прибрати.
"""
import json
import math
import os
import random
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from datetime import date, datetime, timedelta, timezone

from parser import Match, ParseError, load_matches, load_matches_report  # noqa: E402
from graph import build_graph  # noqa: E402
from pagerank import calculate_pagerank, calculate_classic_table  # noqa: E402
from generator import generate_tournament  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)


D = 0.85
DAY = date(2025, 1, 1)
SP1 = os.path.join(HERE, "data", "SP1.csv")
EPL = os.path.join(HERE, "data", "E_24_25.csv")



def m(t1, t2, s1, s2, day=DAY):
    return Match(t1, t2, s1, s2, day)


def rank(matches, d=D):
    return calculate_pagerank(build_graph(matches), d)


def order(ratings):
    return sorted(ratings, key=lambda t: (-ratings[t], t))


def kendall_tau_b(x, y):
    """τ Кендала з поправкою на однакові значення (у +1/−1 їх багато)."""
    c = dis = tx = ty = 0
    n = len(x)
    for i in range(n):
        for j in range(i + 1, n):
            a = (x[i] > x[j]) - (x[i] < x[j])
            b = (y[i] > y[j]) - (y[i] < y[j])
            if a == 0 and b == 0:
                continue
            if a == 0:
                tx += 1
            elif b == 0:
                ty += 1
            elif a == b:
                c += 1
            else:
                dis += 1
    denom = math.sqrt((c + dis + tx) * (c + dis + ty))
    return (c - dis) / denom if denom else 0.0


class TmpDirMixin:
    def setUp(self):
        self.tmp = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def write(self, name, text, encoding="utf-8"):
        path = os.path.join(self.tmp, name)
        with open(path, "w", encoding=encoding, newline="") as f:
            f.write(text)
        return path


GENERIC_HEADER = "team1,team2,score1,score2,date\n"



class HandCalculated(unittest.TestCase):

    def test_one_match(self):
        """Один матч A 1:0 B — який рейтинг?

        s = (2/3, 1/3). B віддає все A, A без поразок і роздає за s.
        r_B = 0.15·(1/3) + 0.85·r_A·(1/3), r_A = 1 − r_B  =>  r_B = 20/77, r_A = 57/77.
        """
        r = rank([m("A", "B", 1, 0)])
        self.assertAlmostEqual(r["A"], 57 / 77, places=10)
        self.assertAlmostEqual(r["B"], 20 / 77, places=10)

    def test_one_winner_two_losers(self):
        """A обіграла B і C — приклад з README.

        s = (3/5, 1/5, 1/5), r_B = 0.03 + 0.17·r_A, r_A = 1 − 2r_B  =>  r_B = 10/67, r_A = 47/67.
        """
        r = rank([m("A", "B", 1, 0), m("A", "C", 1, 0)])
        self.assertAlmostEqual(r["A"], 47 / 67, places=10)
        self.assertAlmostEqual(r["B"], 10 / 67, places=10)
        self.assertAlmostEqual(r["C"], 10 / 67, places=10)

    def test_cycle(self):
        """Цикл A > B > C > A — хто сильніший?

        Ніхто: ситуація симетрична, усі отримують 1/3 (при будь-якому d).
        """
        ms = [m("A", "B", 1, 0), m("B", "C", 1, 0), m("C", "A", 1, 0)]
        for d in (0.5, 0.85, 0.95):
            r = rank(ms, d)
            for t in "ABC":
                self.assertAlmostEqual(r[t], 1 / 3, places=10)

    def test_single_draw(self):
        """Одна нічия A 1:1 B — рейтинг?

        Нічия дає ребра в обидва боки по 0.5, тому обидві по 0.5.
        """
        r = rank([m("A", "B", 1, 1)])
        self.assertAlmostEqual(r["A"], 0.5, places=12)
        self.assertAlmostEqual(r["B"], 0.5, places=12)

    def test_chain(self):
        """Ланцюжок A > B > C — порядок правильний?

        Так: A > B > C. А в +1/−1 у B нуль, у C −1, у A +1 — той самий порядок.
        """
        r = rank([m("A", "B", 1, 0), m("B", "C", 1, 0)])
        self.assertEqual(order(r), ["A", "B", "C"])



class CoreIdea(unittest.TestCase):

    def test_giant_killer(self):
        """Чим PageRank кращий за +1/−1? Покажіть на прикладі.

        Boss обіграв 4 команди (+4 −1 = +3). Killer обіграв лише Boss (+1).
        Lucky обіграв слабку W5 (+1). У +1/−1: Boss > Killer = Lucky.
        У PageRank: Killer > Boss > Lucky — одна перемога над сильним важить
        більше, ніж перемога над слабким, і навіть більше за 4 перемоги над слабкими.
        """
        ms = [m("Boss", f"W{i}", 1, 0) for i in range(1, 5)]
        ms += [m("Killer", "Boss", 1, 0), m("Lucky", "W5", 1, 0)]
        r = rank(ms)
        cl = calculate_classic_table(ms)
        self.assertEqual(cl["Killer"], cl["Lucky"])
        self.assertGreater(cl["Boss"], cl["Killer"])
        self.assertGreater(r["Killer"], r["Lucky"])
        self.assertGreater(r["Killer"], r["Boss"])

    def test_bigger_margin_counts_more(self):
        """Чи важить 3:0 більше, ніж 1:0?

        Так, вага ребра = різниця голів. Структури однакові, відрізняється лише рахунок.
        """
        r = rank([m("X", "Z", 3, 0), m("Y", "W", 1, 0)])
        self.assertGreater(r["X"], r["Y"])

    def test_recent_match_counts_more(self):
        """Навіщо згасання за часом? Свіжа перемога важить більше за стару?

        Так. Однакові перемоги, але X виграла на рік раніше, ніж Y.
        """
        ms = [m("X", "Z", 1, 0, DAY), m("Y", "W", 1, 0, DAY + timedelta(days=365))]
        r = rank(ms)
        self.assertGreater(r["Y"], r["X"])



class Dangling(unittest.TestCase):

    def test_unbeaten_does_not_leak(self):
        """Що з командою без поразок? Рейтинг не «зникає»?

        Її рейтинг на кожній ітерації роздається всім за частками s, тому сума = 1.
        """
        # bradley-terry без нічиїх: команда 0 виграє всі матчі
        ms, _ = generate_tournament(10, 2, seed=3, unbeaten_team=0,
                                    mode="bradley-terry", draw_prob=0)
        g = build_graph(ms)
        unbeaten = [t for t, row in g.items() if not row]
        self.assertTrue(unbeaten, "генератор мав створити команду без поразок")
        r = calculate_pagerank(g, D)
        self.assertAlmostEqual(sum(r.values()), 1.0, places=10)

    def test_several_unbeaten(self):
        """Що як команд без поразок кілька?

        Нічого особливого: A>B і C>D — A і C обидві висячі, отримують однаково.
        """
        r = rank([m("A", "B", 1, 0), m("C", "D", 1, 0)])
        self.assertAlmostEqual(r["A"], r["C"], places=12)
        self.assertAlmostEqual(r["B"], r["D"], places=12)
        self.assertAlmostEqual(sum(r.values()), 1.0, places=12)

    def test_unbeaten_with_draw_is_not_dangling(self):
        """Команда без поразок, але з нічиєю — висяча?

        Ні: нічия дає вихідне ребро 0.5, тож вона віддає рейтинг тому, з ким зіграла внічию.
        """
        g = build_graph([m("A", "B", 2, 0), m("A", "C", 1, 1)])
        self.assertEqual(g["A"], {"C": 0.5})

    def test_unbeaten_is_key_in_graph(self):
        """Команда без поразок взагалі є в графі?

        Так, як вершина з порожнім словником — інакше PageRank її б не побачив.
        """
        g = build_graph([m("A", "B", 1, 0)])
        self.assertIn("A", g)
        self.assertEqual(g["A"], {})


class Properties(unittest.TestCase):

    def setUp(self):
        self.ms, _ = generate_tournament(12, 2, seed=7)

    def test_sum_is_one(self):
        """Чому сума рейтингів завжди 1?

        (1−d)·Σs + d·D·Σs + d·(1−D) = (1−d) + dD + d(1−D) = 1.
        """
        for d in (0.1, 0.5, 0.85, 0.99):
            self.assertAlmostEqual(sum(rank(self.ms, d).values()), 1.0, places=10)

    def test_everyone_positive(self):
        """Чи може в команди бути нульовий рейтинг?

        Ні: кожна отримує щонайменше (1−d)·s_t > 0, навіть якщо всім програла.
        """
        ms = self.ms + [m("Loser", t, 0, 1) for t in ("Team 01", "Team 02")]
        r = rank(ms)
        self.assertGreater(min(r.values()), 0)

    def test_match_order_does_not_matter(self):
        """Чи залежить результат від порядку рядків у файлі?

        Ні. Перемішуємо матчі — рейтинг той самий.
        """
        base = rank(self.ms)
        shuffled = self.ms[:]
        random.Random(1).shuffle(shuffled)
        other = rank(shuffled)
        for t in base:
            self.assertAlmostEqual(base[t], other[t], places=12)

    def test_renaming_does_not_matter(self):
        """Чи залежить рейтинг від назв команд?

        Ні. Перейменовуємо всі команди — значення ті самі.
        """
        base = rank(self.ms)
        new = {t: f"Club_{i}" for i, t in enumerate(sorted(base), 1)}
        renamed = [m(new[x.team1], new[x.team2], x.score1, x.score2, x.date) for x in self.ms]
        other = rank(renamed)
        for t in base:
            self.assertAlmostEqual(base[t], other[new[t]], places=12)

    def test_symmetric_teams_equal(self):
        """Однакові результати — однаковий рейтинг?

        Так. 7 пар «A_i обіграла B_i»: усі переможці рівні, усі переможені рівні.
        """
        r = rank([m(f"A{i}", f"B{i}", 1, 0) for i in range(7)])
        self.assertEqual(len({round(r[f"A{i}"], 12) for i in range(7)}), 1)
        self.assertEqual(len({round(r[f"B{i}"], 12) for i in range(7)}), 1)
        self.assertGreater(r["A0"], r["B0"])

    def test_disconnected_groups(self):
        """Що як є групи команд, які між собою не грали?

        Працює: рахується для кожної групи. Цикл з 3 команд і «реванш» з 2 — усі по 1/5.
        Але порівнювати команди з різних груп по суті не можна.
        """
        ms = [m("A", "B", 1, 0), m("B", "C", 1, 0), m("C", "A", 1, 0),
              m("X", "Y", 1, 0), m("Y", "X", 1, 0)]
        r = rank(ms)
        for t in r:
            self.assertAlmostEqual(r[t], 0.2, places=10)

    def test_only_draws(self):
        """Усі матчі — нічиї?

        Тоді всі рівні: у PageRank по 1/n, у +1/−1 усі нулі.
        """
        ms = [m("A", "B", 0, 0), m("B", "C", 2, 2), m("A", "C", 1, 1)]
        r = rank(ms)
        for t in "ABC":
            self.assertAlmostEqual(r[t], 1 / 3, places=10)
        self.assertEqual(set(calculate_classic_table(ms).values()), {0})



class Damping(unittest.TestCase):

    def test_small_d_means_win_count(self):
        """Що буде при d близькому до 0?

        Рейтинг = стартові частки s, тобто просто сума ваг перемог. Структура графа не важить.
        """
        ms, _ = generate_tournament(10, 2, seed=4)
        g = build_graph(ms)
        wins = {t: 0.0 for t in g}
        for row in g.values():
            for w, x in row.items():
                wins[w] += x
        r = calculate_pagerank(g, 1e-9)
        self.assertEqual(order(r), order(wins))

    def test_d_equal_one_does_not_converge(self):
        """Чому d не може дорівнювати 1?

        Без «телепортації» процес може ходити по колу й не зійтися.
        Цикл з різними рахунками: при d=1 результат залежить від кількості ітерацій.
        """
        g = build_graph([m("A", "B", 3, 0), m("B", "C", 1, 0), m("C", "A", 1, 0)])
        a = calculate_pagerank(g, 1.0, max_iter=10000)
        b = calculate_pagerank(g, 1.0, max_iter=10001)
        self.assertNotAlmostEqual(a["B"], b["B"], places=3)
        a = calculate_pagerank(g, D, max_iter=10000)
        b = calculate_pagerank(g, D, max_iter=10001)
        self.assertAlmostEqual(a["B"], b["B"], places=12)

    def test_any_valid_d_sums_to_one(self):
        """Працює при різних d з повзунка візуалізації (0.50–0.95)?"""
        ms, _ = generate_tournament(8, 2, seed=2)
        for d in (0.5, 0.6, 0.7, 0.8, 0.9, 0.95):
            self.assertAlmostEqual(sum(rank(ms, d).values()), 1.0, places=10)



class Graph(unittest.TestCase):

    def test_direction_loser_to_winner(self):
        """Куди йде ребро?

        Від переможеного до переможця. 3:1 => вага 2.
        """
        g = build_graph([m("A", "B", 3, 1)])
        self.assertEqual(g, {"A": {}, "B": {"A": 2.0}})

    def test_away_win(self):
        """Перемога гостей обробляється так само?"""
        g = build_graph([m("A", "B", 0, 2)])
        self.assertEqual(g["A"], {"B": 2.0})

    def test_repeated_matches_add_up(self):
        """Команди грали кілька разів — що з вагами?

        Додаються: 1:0 і 2:0 => ребро B→A з вагою 3.
        """
        g = build_graph([m("A", "B", 1, 0), m("A", "B", 2, 0)])
        self.assertEqual(g["B"]["A"], 3.0)

    def test_revenge(self):
        """A обіграла B, а потім B обіграла A?

        Два ребра в різні боки. З однаковим рахунком — рейтинги рівні.
        """
        ms = [m("A", "B", 1, 0), m("B", "A", 1, 0)]
        g = build_graph(ms)
        self.assertEqual(g["A"]["B"], 1.0)
        self.assertEqual(g["B"]["A"], 1.0)
        r = rank(ms)
        self.assertAlmostEqual(r["A"], r["B"], places=12)

    def test_draw_weight(self):
        """Як рахується нічия 0:0?

        Як і 3:3: два ребра по 0.5.
        """
        g = build_graph([m("A", "B", 0, 0)])
        self.assertEqual(g, {"A": {"B": 0.5}, "B": {"A": 0.5}})

    def test_decay_half_life(self):
        """Як саме працює згасання?

        Вага × 0.5^(днів/365). Матч за рік до останнього важить удвічі менше.
        """
        g = build_graph([m("A", "B", 2, 0, DAY), m("C", "D", 1, 0, DAY + timedelta(days=365))])
        self.assertAlmostEqual(g["B"]["A"], 1.0, places=12)
        self.assertAlmostEqual(g["D"]["C"], 1.0, places=12)

    def test_decay_counts_from_last_match(self):
        """Від якої дати рахуються дні — від сьогодні?

        Ні, від останнього матчу у файлі. Тому старий сезон не «зникає»:
        зсунемо всі дати на 10 років — граф не зміниться.
        """
        ms, _ = generate_tournament(6, 2, seed=1)
        shifted = [m(x.team1, x.team2, x.score1, x.score2, x.date - timedelta(days=3650)) for x in ms]
        self.assertEqual(build_graph(ms), build_graph(shifted))

    def test_very_old_matches(self):
        """Дуже старі матчі (сто років тому) не ламають обчислення?

        Ні: вага дуже мала, але додатна, сума рейтингів 1.
        """
        ms = [m("A", "B", 1, 0, date(1925, 1, 1)), m("C", "D", 1, 0, date(2025, 1, 1))]
        g = build_graph(ms)
        self.assertGreater(g["B"]["A"], 0)
        self.assertAlmostEqual(sum(calculate_pagerank(g, D).values()), 1.0, places=10)

    def test_empty(self):
        """Порожній список матчів?

        Порожній граф і порожній рейтинг, без помилки.
        """
        self.assertEqual(build_graph([]), {})
        self.assertEqual(calculate_pagerank({}, D), {})
        self.assertEqual(calculate_classic_table([]), {})



class Classic(unittest.TestCase):

    def test_values(self):
        """Як рахується +1/−1?"""
        cl = calculate_classic_table([m("A", "B", 2, 0), m("B", "C", 1, 1), m("C", "A", 3, 1)])
        self.assertEqual(cl, {"A": 0, "B": -1, "C": 1})

    def test_sum_is_zero(self):
        """Чому сума класичної таблиці завжди 0?

        Кожен матч дає +1 і −1 (або 0 і 0), тому сума завжди нуль.
        """
        ms, _ = generate_tournament(15, 2, seed=5)
        self.assertEqual(sum(calculate_classic_table(ms).values()), 0)



class Parser(TmpDirMixin, unittest.TestCase):

    def test_spaces_and_invisible_chars(self):
        """Зайві пробіли, нерозривний пробіл, BOM у назві — одна команда чи різні?

        Одна: парсер чистить назви.
        """
        p = self.write("x.csv", "﻿" + GENERIC_HEADER
                       + "  Team A  ,Team\xa0B,1,0,2025-01-01\n"
                       + "Team  B,Team A,2,2,2025-01-02\n")
        ms = load_matches(p)
        self.assertEqual({x.team1 for x in ms} | {x.team2 for x in ms}, {"Team A", "Team B"})

    def test_unicode_names(self):
        """Кирилиця, апостроф, № у назвах?

        Працює (файл у UTF-8).
        """
        p = self.write("x.csv", GENERIC_HEADER + "М'яч,Клуб №1,1,0,2025-01-01\n")
        self.assertEqual(load_matches(p)[0].team1, "М'яч")

    def test_case_sensitive_names(self):
        """«Arsenal» і «arsenal» — одна команда?

        Ні, регістр не вирівнюємо — це дві різні команди. У реальних датасетах
        назви записані однаково, тож проблеми немає.
        """
        p = self.write("x.csv", GENERIC_HEADER + "Arsenal,Chelsea,1,0,2025-01-01\n"
                       + "arsenal,Chelsea,1,0,2025-01-02\n")
        teams = {x.team1 for x in load_matches(p)}
        self.assertEqual(teams, {"Arsenal", "arsenal"})

    def test_semicolon_and_tab(self):
        """Файл з ; або табуляцією замість коми?

        Парсер сам визначає роздільник.
        """
        for sep in (";", "\t"):
            p = self.write("x.csv", GENERIC_HEADER.replace(",", sep)
                           + sep.join(["A", "B", "1", "0", "2025-01-01"]) + "\n")
            self.assertEqual(len(load_matches(p)), 1)

    def test_date_formats(self):
        """Які формати дат підтримуються?

        15/08/2025, 15/08/25, 2025-08-15, 15.08.2025, сезон 1955–56, просто рік.
        """
        rows = ["15/08/2025", "15/08/25", "2025-08-15", "15.08.2025", "1955–56", "1999"]
        text = GENERIC_HEADER + "".join(f"A{i},B{i},1,0,{d}\n" for i, d in enumerate(rows))
        ms, errors = load_matches_report(self.write("x.csv", text))
        self.assertEqual(errors, [])
        self.assertEqual(len(ms), len(rows))

    def test_bad_rows_are_skipped(self):
        """Що з поганими рядками: команда сама з собою, від'ємний рахунок, порожня назва,
        матч без рахунку (перенесений), неіснуюча дата?

        Пропускаються, а хороші рядки читаються. Список помилок є в load_matches_report.
        """
        text = GENERIC_HEADER + (
            "A,B,1,0,2025-01-01\n"
            "A,A,1,0,2025-01-02\n"
            "A,B,-1,0,2025-01-03\n"
            ",B,1,0,2025-01-04\n"
            "A,B,,,2025-01-05\n"
            "A,B,1,0,2025-02-30\n"
            "A,B,x,0,2025-01-06\n"
        )
        ms, errors = load_matches_report(self.write("x.csv", text))
        self.assertEqual(len(ms), 1)
        self.assertEqual(len(errors), 6)

    def test_strict_mode(self):
        """А якщо треба зупинитись на першій помилці?

        load_matches(..., strict=True) кидає ParseError.
        """
        p = self.write("x.csv", GENERIC_HEADER + "A,A,1,0,2025-01-01\n")
        with self.assertRaises(ParseError):
            load_matches(p, strict=True)

    def test_missing_columns(self):
        """Не той формат колонок?

        ParseError з переліком колонок, яких бракує.
        """
        p = self.write("x.csv", "home,away,date\nA,B,2025-01-01\n")
        with self.assertRaises(ParseError):
            load_matches(p, "football-data")

    def test_empty_file(self):
        """Повністю порожній файл?

        ParseError("порожній файл").
        """
        with self.assertRaises(ParseError):
            load_matches(self.write("x.csv", ""))

    def test_header_only(self):
        """Файл тільки із заголовком?

        Нуль матчів, без помилки.
        """
        self.assertEqual(load_matches(self.write("x.csv", GENERIC_HEADER)), [])

    def test_duplicates_are_kept(self):
        """Той самий рядок у файлі двічі?

        Парсер не прибирає дублікати: це два матчі, вага ребра подвоюється.
        """
        row = "A,B,1,0,2025-01-01\n"
        ms = load_matches(self.write("x.csv", GENERIC_HEADER + row + row))
        self.assertEqual(len(ms), 2)
        self.assertEqual(build_graph(ms)["B"]["A"], 2.0)

    def test_sorted_by_date(self):
        """Матчі у файлі не по порядку?

        Парсер сортує за датою.
        """
        text = GENERIC_HEADER + "A,B,1,0,2025-03-01\nC,D,1,0,2025-01-01\n"
        ms = load_matches(self.write("x.csv", text))
        self.assertEqual([x.team1 for x in ms], ["C", "A"])

    def test_score_in_one_column(self):
        """Рахунок одним полем «4–3 (a.e.t.)»?

        Пресет ucl-finals: береться перша пара чисел.
        """
        text = "Season,Winners,Score,Runners-up\n1999–2000,Real Madrid,3–0 (a.e.t.),Valencia\n"
        x = load_matches(self.write("x.csv", text), "ucl-finals")[0]
        self.assertEqual((x.team1, x.team2, x.score1, x.score2), ("Real Madrid", "Valencia", 3, 0))

    @unittest.expectedFailure
    def test_float_scores(self):
        """ВІДОМА ПРОБЛЕМА: рахунок записаний як «2.0» (так зберігає pandas)?

        Зараз int("2.0") падає, і весь рядок пропускається — з такого файлу
        не прочитається жодного матчу.
        """
        p = self.write("x.csv", GENERIC_HEADER + "A,B,2.0,1.0,2025-01-01\n")
        self.assertEqual(len(load_matches(p)), 1)


class RealAndBigData(unittest.TestCase):

    def check_season(self, path, leader):
        ms = load_matches(path, "football-data")
        self.assertEqual(len(ms), 380)
        r = rank(ms)
        self.assertEqual(len(r), 20)
        self.assertAlmostEqual(sum(r.values()), 1.0, places=10)
        self.assertEqual(order(r)[0], leader)

    def test_la_liga(self):
        """Працює на реальному датасеті? (Ла Ліга 2025/26)

        380 матчів, 20 команд, перше місце — Barcelona, як і в таблиці.
        """
        self.check_season(SP1, "Barcelona")

    def test_epl(self):
        """АПЛ 2024/25: перше місце — Liverpool, як і в таблиці."""
        self.check_season(EPL, "Liverpool")

    def test_big_tournament(self):
        """Великі дані: ~45 000 матчів — скільки часу?

        300 команд, «кожен з кожним». Граф + PageRank — частки секунди, ліміт тесту 10 с.
        """
        ms, _ = generate_tournament(300, 1, seed=1)
        self.assertEqual(len(ms), 300 * 299 // 2)
        start = time.perf_counter()
        r = rank(ms)
        elapsed = time.perf_counter() - start
        self.assertAlmostEqual(sum(r.values()), 1.0, places=9)
        self.assertLess(elapsed, 10)



class KendallTau(unittest.TestCase):

    def test_tau_basics(self):
        """Що показує τ Кендала?

        1 — однаковий порядок, −1 — протилежний, 0 — ніякого зв'язку.
        """
        self.assertAlmostEqual(kendall_tau_b([1, 2, 3, 4], [10, 20, 30, 40]), 1.0)
        self.assertAlmostEqual(kendall_tau_b([1, 2, 3, 4], [4, 3, 2, 1]), -1.0)

    def test_tau_with_ties(self):
        """Навіщо варіант τ-b?

        У +1/−1 багато однакових очок. Звичайний τ-a за них штрафує,
        τ-b — ні: для [1,1,2] проти [1,2,3] τ-b ≈ 0.816, а τ-a = 0.667.
        """
        self.assertAlmostEqual(kendall_tau_b([1, 1, 2], [1, 2, 3]), 2 / math.sqrt(6), places=10)

    def average_tau(self, pick, seeds=40):
        pr_sum = cl_sum = 0.0
        for s in range(seeds):
            ms, strength = pick(s)
            teams = list(strength)
            truth = [strength[t] for t in teams]
            r = rank(ms)
            cl = calculate_classic_table(ms)
            pr_sum += kendall_tau_b([r.get(t, 0) for t in teams], truth)
            cl_sum += kendall_tau_b([cl.get(t, 0) for t in teams], truth)
        return pr_sum / seeds, cl_sum / seeds

    def test_round_robin(self):
        """То PageRank завжди кращий?

        Ні. Якщо кожен грає з кожним, +1/−1 точніша (τ ≈ 0.75 проти 0.69):
        суперники в усіх однакові, а PageRank сильно реагує на окремі «сенсації».
        """
        pr, cl = self.average_tau(lambda s: generate_tournament(20, 2, seed=s))
        self.assertGreater(cl, pr)

    def test_uneven_schedule(self):
        """Коли PageRank виграє?

        Коли розклад нерівний: команди грають переважно з рівними за силою
        (швейцарська система, групи). +1/−1 цього не бачить, PageRank бачить.
        """
        def near(s):
            ms, strength = generate_tournament(20, 4, seed=s)
            pos = {t: i for i, t in enumerate(sorted(strength, key=strength.get))}
            pool = [x for x in ms if abs(pos[x.team1] - pos[x.team2]) <= 3]
            return random.Random(s).sample(pool, 160), strength

        pr, cl = self.average_tau(near)
        self.assertGreater(pr, cl + 0.1)


class CLI(TmpDirMixin, unittest.TestCase):

    def run_cli(self, *args):
        return subprocess.run([sys.executable, os.path.join(HERE, "cli.py"), *args],
                              capture_output=True, text=True, encoding="utf-8", cwd=HERE,
                              env={**os.environ, "PYTHONIOENCODING": "utf-8"}, timeout=60)

    def test_real_run(self):
        """Покажіть запуск на реальних даних."""
        res = self.run_cli("-f", SP1, "-t", "5")
        self.assertEqual(res.returncode, 0)
        first_row = [line for line in res.stdout.splitlines() if line.startswith("1 ")][0]
        self.assertIn("Barcelona", first_row)

    def test_bad_damping(self):
        """Що як ввести -d 0, 1, 1.5, −0.1 або nan?

        argparse не пускає: d має бути строго між 0 і 1 (код виходу 2).
        """
        for d in ("0", "1", "1.5", "-0.1", "nan"):
            self.assertEqual(self.run_cli("-f", SP1, "-d", d).returncode, 2, d)

    def test_bad_top(self):
        """-t 0 або від'ємне?

        Помилка argparse.
        """
        for t in ("0", "-3"):
            self.assertEqual(self.run_cli("-f", SP1, "-t", t).returncode, 2, t)

    def test_top_bigger_than_teams(self):
        """-t 100, а команд 20?

        Виводяться всі 20, без помилки.
        """
        res = self.run_cli("-f", SP1, "-t", "100")
        self.assertEqual(res.returncode, 0)
        rows = [line for line in res.stdout.splitlines() if line[:1].isdigit()]
        self.assertEqual(len(rows), 20)

    def test_missing_file(self):
        """Файлу не існує?

        Зрозуміле повідомлення замість traceback.
        """
        res = self.run_cli("-f", os.path.join(self.tmp, "nope.csv"))
        self.assertIn("Помилка", res.stdout)
        self.assertNotIn("Traceback", res.stderr)

    def test_wrong_preset(self):
        """Вибрали не той формат колонок?

        Повідомлення, яких колонок немає.
        """
        res = self.run_cli("-f", SP1, "-p", "generic")
        self.assertIn("немає колонок", res.stdout)
        self.assertNotIn("Traceback", res.stderr)

    def test_header_only_file(self):
        """Файл без матчів?

        Порожня таблиця, без падіння.
        """
        res = self.run_cli("-f", self.write("x.csv", GENERIC_HEADER), "-p", "generic")
        self.assertEqual(res.returncode, 0)
        self.assertNotIn("Traceback", res.stderr)

    def test_not_utf8_file(self):
        """CSV збережений у Windows-1251 (так часто робить Excel)?

        Зараз програма падає з UnicodeDecodeError (traceback). Треба ловити
        UnicodeDecodeError у cli.py і писати зрозуміле повідомлення.
        """
        p = self.write("x.csv", GENERIC_HEADER + "Динамо,Шахтар,2,1,2025-01-01\n", encoding="cp1251")
        res = self.run_cli("-f", p, "-p", "generic")
        self.assertNotIn("Traceback", res.stderr)

    @unittest.expectedFailure
    def test_folder_instead_of_file(self):
        """ВІДОМА ПРОБЛЕМА: у -f передали папку, а не файл?

        Зараз падає з IsADirectoryError (на Windows — PermissionError).
        """
        res = self.run_cli("-f", self.tmp)
        self.assertNotIn("Traceback", res.stderr)



@unittest.skipIf(shutil.which("node") is None, "потрібен Node.js")
class WebUIMatchesPython(unittest.TestCase):

    def test_js_equals_python(self):
        """Бульбашки в index.html рахуються тим самим алгоритмом, що й CLI?

        Так. Беремо функцію calcHistory з index.html, запускаємо в Node
        на Ла Лізі і порівнюємо останній знімок з pagerank.py — різниця ~1e-16.
        """
        with open(os.path.join(HERE, "index.html"), encoding="utf-8") as f:
            html = f.read()
        start = html.index("function calcHistory(")
        end = html.index("\nfunction ", start + 1)
        ms = load_matches(SP1, "football-data")
        data = [{"team1": x.team1, "team2": x.team2, "score1": x.score1, "score2": x.score2,
                 "dateMs": int(datetime.combine(x.date, datetime.min.time(),
                                                tzinfo=timezone.utc).timestamp() * 1000)}
                for x in ms]
        js = html[start:end] + """
    const inp = JSON.parse(require('fs').readFileSync(0, 'utf8'));
    const hist = calcHistory(inp.matches, inp.d);
    const last = hist[hist.length - 1];
    const out = {};
    last.teams.forEach((t, i) => out[t] = last.r[i]);
    console.log(JSON.stringify(out));
    """
        res = subprocess.run(["node", "-e", js], input=json.dumps({"matches": data, "d": D}),
                             capture_output=True, text=True, timeout=120)
        self.assertEqual(res.returncode, 0, "Node впав:\n" + res.stderr)
        js_r = json.loads(res.stdout)
        py_r = rank(ms)
        self.assertEqual(set(js_r), set(py_r))
        for t in py_r:
            self.assertAlmostEqual(js_r[t], py_r[t], places=9)


if __name__ == "__main__":
    unittest.main(verbosity=2)
