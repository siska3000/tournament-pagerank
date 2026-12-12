"""
Модуль інтерфейсу командного рядка (CLI) для турнірної таблиці PageRank.

Відповідає за зчитування параметрів запуску з термінала, координацію роботи
модулів парсингу, побудови графу та розрахунку рейтингу, а також виведення
відформатованої порівняльної таблиці в консоль і запуск візуалізації.
"""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import webbrowser

from graph import build_graph
from parser import ParseError, load_matches
from pagerank import calculate_classic_table, calculate_pagerank

# Моя частина
def parse_args():
    """
    Створює та налаштовує парсер аргументів командного рядка, після чого зчитує ввід.

    Зчитує прапорці командного рядка, передані під час запуску скрипту:
- `-f` / `--file`: обов'язковий шлях до вхідного CSV-файлу з результатами матчів;
- `-p` / `--preset`: формат колонок CSV-файлу (за замовчуванням 'football-data');
- `-d` / `--damping`: коефіцієнт затухання для PageRank (за замовчуванням 0.85);
- `-t` / `--top`: кількість найкращих команд для виводу (за замовчуванням 10);
- `--ui`: відкриття інтерактивної бульбашкової діаграми.

    Перевіряє коректність введених значень: коефіцієнт `damping` має лежати строго
    в межах від 0 до 1, а кількість команд `top` має бути додатним числом.

    Повертає:
        argparse.Namespace: Об'єкт зі зчитаними аргументами у вигляді атрибутів
        (`args.file`, `args.preset`, `args.damping`, `args.top`, `args.ui`).
    """
    # створюється сам об'єкт парсер
    parser = argparse.ArgumentParser(
        description="Турнірна таблиця на основі модифікованого алгоритму PageRank."
    )
    # help - це опис який побачить користувач, якщо викличе довідку

    parser.add_argument(
        "-f", "--file",
        type=str,
        required=True,  # без цього прапорця програма не запускається
        help="Шлях до CSV-файлу з результатами матчів (наприклад, data/SP1.csv)"
    )
    # формат таблиці
    parser.add_argument(
        "-p", "--preset",
        type=str,
        # дозволені значення формату
        choices=["generic", "football-data", "intl-results", "ucl-finals"],
        default="football-data",
        help="Формат колонок у CSV-файлі (за замовчуванням football-data)"
    )

    # Для d = 0.85
    # Кожного раунду у команд є мінімум 15% рейтингу, навіть якщо команда програла всім
    # та всі бали не застрягають у команди яка ні разу не програла
    # інші 85% розподіляються за перемогами у графі
    # якщо переможений суперник перемагав когось до цього, то прийде ще 0.85 * 0.85
    parser.add_argument(
        "-d", "--damping",
        type=float,
        default=0.85,
        help="Коефіцієнт затухання PageRank від 0 до 1 (за замовчуванням 0.85)"
    )

    parser.add_argument(
        "-t", "--top",
        type=int,
        default=10,
        help="Скільки найкращих команд вивести в таблицю (за замовчуванням 10)"
    )

    # прапорець для відкриття вікна з бульбашками (значення після себе не потребує)
    parser.add_argument(
        "--ui",
        action="store_true",
        help="Відкрити інтерактивну бульбашкову діаграму результатів"
    )

    # у аргс кладемо наш об'єкт-контейнер який вийшов
    args = parser.parse_args()

    if not (0.0 < args.damping < 1.0):
        parser.error("Коефіцієнт --damping має бути строго між 0 та 1")

    if args.top <= 0:
        parser.error("Кількість команд --top має бути додатним цілим числом.")

    return args


def get_rating(item):
    """
    Повертає число - рейтинг команди з пари (назва_команди, рейтинг).

    Аргументи:
        item (tuple): Кортеж із двох елементів: (назва команди, числовий бал).

    Повертає:
        float: Другий елемент кортежу — значення рейтингу команди.
    """
    return item[1]


# приймає словник балів Pg, словник класичних балів, кількість рядків для виводу
def print_leaderboard(pr_scores, classic_scores, top_n):
    """
    Сортує команди за рейтингом PageRank та виводить рівну таблицю в консоль.

    Аргументи:
        pr_scores (dict[str, float]): Словник {'Назва команди': значення_PageRank}.
        classic_scores (dict[str, int]): Словник {'Назва команди': класичний_рахунок}.
        top_n (int): Кількість найкращих команд для відображення в таблиці.
    """
    items = list(pr_scores.items())
    # сортує по рейтингу за спаданням
    sorted_teams = sorted(items, key=get_rating, reverse=True)
    # формує топ від 1 до потрібної кількості
    top_teams = sorted_teams[:top_n]
    # створює заголовок таблиці з відступом 20 по лівому краю
    header = f"{'Місце':<6} | {'Команда':<20} | {'PageRank':<10} | {'Класичний (+1/-1)':<18}"
    # рахує скільки треба дефісів, щоб робити горизонтальну лінію по ширині рядка
    separator = "-" * len(header)

    # виводить шапку таблиці
    print("\n" + separator)
    print(header)
    print(separator)

    place = 1
    # розпаковує топтімс по черзі на: (назву, рейтинг(PR))
    for team, score in top_teams:
        # дістає класичний рахунок команди
        classic = classic_scores.get(team, 0)
        # щоб виводився класичний рахунок з (+) перед цифрою
        classic_str = f"{classic:+d}"
        # вивід рейтингу команди
        print(f"{place:<6} | {team:<20} | {score:<10.4f} | {classic_str:<18}")
        place += 1

    print(separator + "\n")


def open_web_ui(file_path, matches, damping, top_n):
    """
    Зберігає зчитані матчі у ui_data.js та відкриває index.html у браузері.

    Аргументи:
        file_path (str): Шлях до вхідного CSV-файлу.
        matches (list[Match]): Список об'єктів матчів із парсера.
        damping (float): Коефіцієнт затухання PageRank.
        top_n (int): Кількість команд для виділення у візуалізації.
    """
    base_dir = Path(__file__).resolve().parent
    html_uri = (base_dir / "index.html").as_uri()

    serialized_matches = [
        {
            "team1": m.team1,
            "team2": m.team2,
            "score1": m.score1,
            "score2": m.score2,
            "dateStr": m.date.isoformat(),
            "dateMs": int(
                datetime.combine(m.date, datetime.min.time(), tzinfo=timezone.utc).timestamp() * 1000
            ),
        }
        for m in matches
    ]
    payload = {
        "name": Path(file_path).name,
        "matches": serialized_matches,
        "damping": damping,
        "top": top_n,
    }
    (base_dir / "ui_data.js").write_text(
        f"window.CLI_DATA = {json.dumps(payload, ensure_ascii=False)};",
        encoding="utf-8",
    )
    webbrowser.open(f"{html_uri}?cli=1")


def main():
    """
    Головна функція програми, яка поєднує етапи обробки даних та вивід результату.

    Послідовність виконання:
1. Зчитує параметри командного рядка (`parse_args`).
2. Завантажує матчі з файлу через парсер Радомира (`load_matches`).
3. Будує зважений граф турніру (модуль Мирослави `graph.py`).
4. Рахує рейтинг PageRank та класичні бали (модуль Марини `pr.py`).
5. Виводить підсумкову таблицю в термінал (`print_leaderboard`).
6. Якщо вказано `--ui`, відкриває інтерактивну візуалізацію (`open_web_ui`).
    """
    # зчитує все що написано після cli.py
    # зберігає у аргс усі налаштування (file, preset, damping, top, ui)
    args = parse_args()
    print(f"Завантаження матчів із файлу: {args.file} (пресет: {args.preset})...")

    try:  # викликає функцію радомира з файлу parser.py
        # передає у matches - список з об'єктів: Match(team1, team2, score1, score2, date)
        matches = load_matches(args.file, columns=args.preset)
    except (FileNotFoundError, ParseError) as err:
        print(f"Помилка під час читання файлу: {err}")
        return

    print(f"Успішно завантажено матчів: {len(matches)}")
    # будує граф турніру (модуль Мирослави)
    graph = build_graph(matches)
    # розрахунок рейтингу pagerank (модуль Мирослави2.0)
    pr_scores = calculate_pagerank(graph, args.damping)
    # розрахунок класичної таблиці турніру (модуль Модуль Мирослаи 2.0)
    classic_scores = calculate_classic_table(matches)

    # виводиться підсумкова таблиця в консоль
    print_leaderboard(pr_scores, classic_scores, args.top)

    # якщо передали прапорець --ui, відкриваємо вікно з бульками
    if args.ui:
        open_web_ui(args.file, matches, args.damping, args.top)


if __name__ == "__main__":
    main()
