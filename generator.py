"""Генератор синтетичних турнірів із заданою «справжньою силою» команд.

Кожна команда має силу s > 0. Рахунок матчу залежить від співвідношення сил:
  mode="poisson"        -- голи ~ Пуассон(mu * (s1/s2)^alpha) і Пуассон(mu * (s2/s1)^alpha)
  mode="bradley-terry"  -- переможець за Брадлі–Террі: P(1 бʼє 2) = s1/(s1+s2),
                           нічия з імовірністю draw_prob, різниця голів 1 + геом. розподіл.
Тільки стандартна бібліотека.
"""
from __future__ import annotations

import csv
import math
import random
from datetime import date, timedelta
from typing import Optional, Sequence

from parser import Match


def round_robin_pairs(n: int) -> list[list[tuple[int, int]]]:
    """Розклад «кожен з кожним» методом кола: список турів, у турі пари (i, j)."""
    ids = list(range(n))
    if n % 2:
        ids.append(-1)  # «вихідний»
    m = len(ids)
    rounds = []
    for _ in range(m - 1):
        pairs = []
        for k in range(m // 2):
            a, b = ids[k], ids[m - 1 - k]
            if a != -1 and b != -1:
                pairs.append((a, b))
        rounds.append(pairs)
        ids = [ids[0]] + [ids[-1]] + ids[1:-1]
    return rounds


def _poisson(rng: random.Random, lam: float) -> int:
    """Вибірка з Пуассона (метод Кнута), без numpy."""
    limit, k, p = math.exp(-lam), 0, 1.0
    while True:
        p *= rng.random()
        if p <= limit:
            return k
        k += 1


def _score(rng, s1, s2, mode, mu, alpha, draw_prob):
    if mode == "poisson":
        r = (s1 / s2) ** alpha
        return _poisson(rng, mu * r), _poisson(rng, mu / r)
    if mode == "bradley-terry":
        if rng.random() < draw_prob:
            g = _poisson(rng, mu / 2)
            return g, g
        margin = 1
        while rng.random() < 0.4:  # геометричний хвіст: 1, 2, 3, ...
            margin += 1
        loser = _poisson(rng, mu / 2)
        first_wins = rng.random() < s1 / (s1 + s2)
        return (loser + margin, loser) if first_wins else (loser, loser + margin)
    raise ValueError(f"невідомий mode: {mode!r}")


def generate_tournament(
    n_teams: int = 10,
    rounds: int = 2,
    seed: Optional[int] = None,
    strengths: Optional[Sequence[float]] = None,
    names: Optional[Sequence[str]] = None,
    mode: str = "poisson",
    mu: float = 1.4,
    alpha: float = 0.5,
    draw_prob: float = 0.25,
    start: date = date(2025, 8, 1),
    days_between_rounds: int = 7,
    unbeaten_team: Optional[int] = None,
) -> tuple[list[Match], dict[str, float]]:
    """Повертає (матчі, {команда: справжня_сила}).

    n_teams, rounds      -- кількість команд і кіл (у парних колах господарі міняються)
    seed                 -- для відтворюваності
    strengths            -- свої сили (довжина n_teams, усі > 0); інакше lognormal(0, 0.5)
    unbeaten_team        -- індекс команди, яка не має програти жодного матчу
                            (програш перегенеровується) -- тест висячих вершин
    """
    if n_teams < 2:
        raise ValueError("потрібно щонайменше 2 команди")
    if rounds < 1:
        raise ValueError("rounds має бути >= 1")
    rng = random.Random(seed)
    if strengths is None:
        strengths = [rng.lognormvariate(0.0, 0.5) for _ in range(n_teams)]
    if len(strengths) != n_teams or any(s <= 0 for s in strengths):
        raise ValueError("strengths: потрібно n_teams додатних чисел")
    if names is None:
        width = len(str(n_teams))
        names = [f"Team {i + 1:0{width}d}" for i in range(n_teams)]
    if len(names) != n_teams or len(set(names)) != n_teams:
        raise ValueError("names: потрібно n_teams унікальних назв")
    if unbeaten_team is not None and not 0 <= unbeaten_team < n_teams:
        raise ValueError("unbeaten_team поза межами")

    matches: list[Match] = []
    schedule = round_robin_pairs(n_teams)
    day = start
    for r in range(rounds):
        for pairs in schedule:
            for a, b in pairs:
                i, j = (a, b) if r % 2 == 0 else (b, a)
                while True:
                    s1, s2 = _score(rng, strengths[i], strengths[j], mode, mu, alpha, draw_prob)
                    lost = s1 < s2 if i == unbeaten_team else s2 < s1 if j == unbeaten_team else False
                    if not lost:
                        break
                matches.append(Match(names[i], names[j], s1, s2, day))
            day += timedelta(days=days_between_rounds)
    return matches, dict(zip(names, strengths))


def save_matches(matches: Sequence[Match], path: str) -> None:
    """Зберігає матчі у CSV формату 'generic' (читається parser.load_matches)."""
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["team1", "team2", "score1", "score2", "date"])
        for m in matches:
            w.writerow([m.team1, m.team2, m.score1, m.score2, m.date.isoformat()])


def save_strengths(strengths: dict[str, float], path: str) -> None:
    """Зберігає справжні сили (для порівняння рейтингів через τ Кендала)."""
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["team", "strength"])
        for t, s in strengths.items():
            w.writerow([t, f"{s:.6f}"])


if __name__ == "__main__":
    import argparse

    ap = argparse.ArgumentParser(description="Генератор синтетичного турніру")
    ap.add_argument("--teams", type=int, default=10)
    ap.add_argument("--rounds", type=int, default=2)
    ap.add_argument("--seed", type=int, default=None)
    ap.add_argument("--mode", choices=["poisson", "bradley-terry"], default="poisson")
    ap.add_argument("--unbeaten", type=int, default=None, help="індекс команди без поразок")
    ap.add_argument("--out", default="synthetic.csv")
    ap.add_argument("--strengths-out", default=None)
    a = ap.parse_args()
    ms, st = generate_tournament(a.teams, a.rounds, a.seed, mode=a.mode, unbeaten_team=a.unbeaten)
    save_matches(ms, a.out)
    if a.strengths_out:
        save_strengths(st, a.strengths_out)
    print(f"{len(ms)} матчів -> {a.out}")
