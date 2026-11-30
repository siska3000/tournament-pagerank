"""Парсер CSV з результатами матчів.

Повертає список Match(team1, team2, score1, score2, date) незалежно від
формату вхідного файлу. Формат описується мапінгом колонок (ColumnMap)
або одним із готових пресетів.
"""
from __future__ import annotations

import csv
import re
from dataclasses import dataclass
from datetime import date, datetime
from typing import Iterable, Optional


@dataclass(frozen=True)
class Match:
    team1: str
    team2: str
    score1: int
    score2: int
    date: date


@dataclass(frozen=True)
class ColumnMap:
    team1: str
    team2: str
    date: str
    score1: Optional[str] = None
    score2: Optional[str] = None
    score: Optional[str] = None  # одна колонка виду "4–3" замість score1/score2
    dayfirst: bool = True


PRESETS = {
    "generic": ColumnMap("team1", "team2", "date", "score1", "score2"),
    "football-data": ColumnMap("HomeTeam", "AwayTeam", "Date", "FTHG", "FTAG"),
    # Kaggle "International football results" (martj42)
    "intl-results": ColumnMap("home_team", "away_team", "date", "home_score", "away_score"),
    # у файлі фіналів team1 = переможець, score = "переможець–фіналіст"
    "ucl-finals": ColumnMap("Winners", "Runners-up", "Season", score="Score"),
}

_DATE_FORMATS = ("%d/%m/%Y", "%d/%m/%y", "%Y-%m-%d", "%d.%m.%Y")


class ParseError(ValueError):
    pass


def normalize_team(name: str) -> str:
    """Прибирає зайві пробіли, невидимі символи (BOM, м'який перенос)."""
    name = name.replace("\ufeff", "").replace("\u00ad", "").replace("\xa0", " ")
    return re.sub(r"\s+", " ", name).strip()


def parse_date(text: str) -> date:
    text = text.strip()
    for fmt in _DATE_FORMATS:
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            pass
    # сезон "1955–56" / "1999–2000": беремо кінець сезону (31 травня)
    m = re.match(r"^(\d{4})\s*[–-]\s*(\d{2,4})$", text)
    if m:
        return date(int(m.group(1)) + 1, 5, 31)
    if re.fullmatch(r"\d{4}", text):
        return date(int(text), 1, 1)
    raise ParseError(f"невідомий формат дати: {text!r}")


def parse_score(text: str) -> tuple[int, int]:
    """'4–3', '4-3', '1–1 (a.e.t.)' -> (4, 3). Береться перша пара чисел."""
    m = re.search(r"(\d+)\s*[–—-]\s*(\d+)", text)
    if not m:
        raise ParseError(f"невідомий формат рахунку: {text!r}")
    return int(m.group(1)), int(m.group(2))


def _clean_header(h: str) -> str:
    return h.replace("\ufeff", "").replace("\u00ad", "").strip()


def load_matches(path: str, columns: ColumnMap | str = "generic",
                 strict: bool = False) -> list[Match]:
    """Читає CSV і повертає список матчів, відсортований за датою.

    columns -- ColumnMap або назва пресету з PRESETS.
    strict  -- True: кидати ParseError на першому поганому рядку;
               False: пропускати погані рядки (див. load_matches_report).
    """
    matches, errors = load_matches_report(path, columns)
    if strict and errors:
        raise ParseError(errors[0])
    return matches


def load_matches_report(path: str, columns: ColumnMap | str = "generic"
                        ) -> tuple[list[Match], list[str]]:
    """Те саме, що load_matches, але повертає ще й список помилок."""
    cmap = PRESETS[columns] if isinstance(columns, str) else columns
    matches: list[Match] = []
    errors: list[str] = []

    with open(path, newline="", encoding="utf-8-sig") as f:
        sample = f.read(4096)
        f.seek(0)
        try:
            dialect = csv.Sniffer().sniff(sample, delimiters=",;\t")
        except csv.Error:
            dialect = csv.excel
        reader = csv.DictReader(f, dialect=dialect)
        if reader.fieldnames is None:
            raise ParseError("порожній файл")
        reader.fieldnames = [_clean_header(h) for h in reader.fieldnames]

        needed = [cmap.team1, cmap.team2, cmap.date]
        needed += [cmap.score] if cmap.score else [cmap.score1, cmap.score2]
        missing = [c for c in needed if c not in reader.fieldnames]
        if missing:
            raise ParseError(f"немає колонок {missing}; є {reader.fieldnames}")

        for lineno, row in enumerate(reader, start=2):
            try:
                t1 = normalize_team(row[cmap.team1] or "")
                t2 = normalize_team(row[cmap.team2] or "")
                if not t1 or not t2:
                    raise ParseError("порожня назва команди")
                if t1 == t2:
                    raise ParseError("команда грає сама з собою")
                if cmap.score:
                    s1, s2 = parse_score(row[cmap.score] or "")
                else:
                    s1, s2 = int(row[cmap.score1]), int(row[cmap.score2])
                if s1 < 0 or s2 < 0:
                    raise ParseError("від'ємний рахунок")
                d = parse_date(row[cmap.date] or "")
                matches.append(Match(t1, t2, s1, s2, d))
            except (ParseError, ValueError, TypeError) as e:
                errors.append(f"рядок {lineno}: {e}")

    matches.sort(key=lambda m: m.date)
    return matches, errors


def teams_of(matches: Iterable[Match]) -> list[str]:
    return sorted({t for m in matches for t in (m.team1, m.team2)})
