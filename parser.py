"""CSV parser.

Returns a list of Match(team1, team2, score1, score2, date) regardless of the file format.
No custom classes: Match and ColumnMap are namedtuples (fields are read the same way: m.team1).
"""

import csv
import re
from collections import namedtuple
from datetime import date, datetime

# Match(team1, team2, score1, score2, date) -- an immutable record of one match
Match = namedtuple("Match", ["team1", "team2", "score1", "score2", "date"])

# ColumnMap: which CSV column holds what.
# score -- a single column like "4–3" instead of separate score1/score2.
ColumnMap = namedtuple(
    "ColumnMap",
    ["team1", "team2", "date", "score1", "score2", "score", "dayfirst"],
    defaults=[None, None, None, True],
)

PRESETS = {
    "generic": ColumnMap("team1", "team2", "date", "score1", "score2"),
    "football-data": ColumnMap("HomeTeam", "AwayTeam", "Date", "FTHG", "FTAG"),
    # Kaggle "International football results" (martj42)
    "intl-results": ColumnMap("home_team", "away_team", "date", "home_score", "away_score"),
    # in the finals file team1 = winner, score = "winner–runner-up"
    "ucl-finals": ColumnMap("Winners", "Runners-up", "Season", score="Score"),
}

_DATE_FORMATS = ("%d/%m/%Y", "%d/%m/%y", "%Y-%m-%d", "%d.%m.%Y")

# The parser's own error. It is just ValueError, so
# `raise ParseError(...)` and `except ParseError` work as before.
ParseError = ValueError


def normalize_team(name):
    """Strips extra spaces and invisible characters (BOM, soft hyphen, non-breaking space)."""
    name = name.replace("﻿", "").replace("­", "").replace("\xa0", " ")
    return re.sub(r"\s+", " ", name).strip()


def parse_date(text):
    """Parses a date string into a datetime.date.

    Supports dd/mm/YYYY, dd/mm/yy, YYYY-mm-dd and dd.mm.YYYY.
    A season such as "1955–56" or "1999–2000" becomes 31 May of its end year,
    and a bare year such as "1999" becomes 1 January of that year.
    Raises ParseError for anything else.
    """
    text = text.strip()
    for fmt in _DATE_FORMATS:
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            pass
    # season "1955–56" / "1999–2000": use the end of the season (31 May)
    m = re.match(r"^(\d{4})\s*[–-]\s*(\d{2,4})$", text)
    if m:
        return date(int(m.group(1)) + 1, 5, 31)
    if re.fullmatch(r"\d{4}", text):
        return date(int(text), 1, 1)
    raise ParseError(f"невідомий формат дати: {text!r}")


def parse_score(text):
    """'4–3', '4-3', '1–1 (a.e.t.)' -> (4, 3). The first pair of numbers is used.

    Raises ParseError if the text contains no "number–number" pair.
    """
    m = re.search(r"(\d+)\s*[–—-]\s*(\d+)", text)
    if not m:
        raise ParseError(f"невідомий формат рахунку: {text!r}")
    return int(m.group(1)), int(m.group(2))


def _clean_header(h):
    """Removes BOM and soft hyphens from a CSV header name and trims it."""
    return h.replace("﻿", "").replace("­", "").strip()


def load_matches(path, columns="generic", strict=False):
    """Reads a CSV and returns a list of matches sorted by date.

    columns -- a ColumnMap or the name of a preset from PRESETS.
    strict  -- True: raise ParseError on the first bad row;
               False: skip bad rows (see load_matches_report).
    """
    matches, errors = load_matches_report(path, columns)
    if strict and errors:
        raise ParseError(errors[0])
    return matches


def load_matches_report(path, columns="generic"):
    """Same as load_matches, but also returns the list of row errors.

    Returns (matches, errors): matches sorted by date, and one message
    per skipped row in the form "рядок <line number>: <reason>".
    Raises ParseError if the file is empty or a required column is missing.
    """
    cmap = PRESETS[columns] if isinstance(columns, str) else columns
    matches = []
    errors = []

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
            except (ValueError, TypeError) as e:
                errors.append(f"рядок {lineno}: {e}")

    matches.sort(key=lambda m: m.date)
    return matches, errors


def teams_of(matches):
    """Returns the sorted list of unique team names found in the matches."""
    return sorted({t for m in matches for t in (m.team1, m.team2)})
