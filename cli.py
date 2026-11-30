"""
Модуль інтерфейсу командного рядка (CLI) для турнірної таблиці PageRank.

Відповідає за зчитування параметрів запуску з термінала, координацію роботи
модулів парсингу, побудови графу та розрахунку рейтингу, а також виведення
відформатованої порівняльної таблиці в консоль.
"""
import argparse

from parser import ParseError, load_matches


def mock_build_graph(matches):
    """
    Частина Мирослави — файл graph.py (функція build_graph).

    Будує зважений орієнтований граф турніру на основі списку об'єктів Match.
    Ребра напрямлені від команди, що програла, до переможця з урахуванням різниці голів.

    Аргументи:
        matches (list[Match]): Список матчів із модуля Радомира (`parser.py`).

    Повертає:
        dict: Словник суміжності з вагами ребер для передачі в алгоритм PageRank.
    """
    return {
        "Chelsea": {"Arsenal": 1.0, "Man City": 2.0},
        "Arsenal": {"Man City": 1.0},
        "Man City": {},
    }


def mock_calculate_pagerank(graph, damping):
    """
    Частина Марини — файл pagerank.py (функція calculate_pagerank).

    Обчислює модифікований рейтинг PageRank для кожної команди на основі графу.

    Аргументи:
        graph (dict): Зважений орієнтований граф із модуля Мирослави (`graph.py`).
        damping (float): Коефіцієнт затухання d у межах (0, 1), переданий через CLI.

    Повертає:
        dict[str, float]: Словник формату {'Назва команди': значення_PageRank}.
    """
    return {
        "Arsenal": 0.4521,
        "Man City": 0.3410,
        "Chelsea": 0.2069,
    }


def mock_classic_table(matches):
    """
    Частина Марини — файл pagerank.py (функція calculate_classic_table).

    Обчислює класичний турнірний рейтинг (+1 за перемогу, -1 за поразку, 0 за нічию)
    для порівняння зі значеннями PageRank у фінальній таблиці.

    Аргументи:
        matches (list[Match]): Список матчів із модуля Радомира (`parser.py`).

    Повертає:
        dict[str, int]: Словник формату {'Назва команди': цілочисельний_бал}.
    """
    return {
        "Arsenal": 2,
        "Man City": 0,
        "Chelsea": -2,
    }


    #Моя частина (МАКС)
def parse_args():
    """
    Створює та налаштовує парсер аргументів командного рядка, після чого зчитує ввід.

    Зчитує прапорці командного рядка, передані під час запуску скрипту:
        - `-f` / `--file`: обов'язковий шлях до вхідного CSV-файлу з результатами матчів;
        - `-p` / `--preset`: формат колонок CSV-файлу (за замовчуванням 'football-data');
        - `-d` / `--damping`: коефіцієнт затухання для PageRank (за замовчуванням 0.85);
        - `-t` / `--top`: кількість найкращих команд для виводу (за замовчуванням 10).

    Перевіряє коректність введених значень: коефіцієнт `damping` має лежати строго
    в межах від 0 до 1, а кількість команд `top` має бути додатним числом.

    Повертає:
        argparse.Namespace: Об'єкт зі зчитаними аргументами у вигляді атрибутів
        (`args.file`, `args.preset`, `args.damping`, `args.top`).
    """
    #створюється сам об'єкт парсер
    parser = argparse.ArgumentParser(
        description="Турнірна таблиця на основі модифікованого алгоритму PageRank."
    )
    #help - це опис який побачить користувач, якщо викличе довідку

    parser.add_argument(
        "-f", "--file",
        type=str,
        required=True, #без цього прапорвця програма не запускається
        help="Шлях до CSV-файлу з результатами матчів (наприклад, data/SP1.csv)"
    )
    #формат таблиці
    parser.add_argument(
        "-p", "--preset",
        type=str,
        #дозволені значення формату
        choices=["generic", "football-data", "intl-results", "ucl-finals"],
        default="football-data",
        help="Формат колонок у CSV-файлі (за замовчуванням football-data)"
    )


    #Для d = 0.85
    #Кожного раунду у команд є мінімум 15% рейтингу, навіть якщо команда програла всім
    #та всі бали не застрягають у команди яка ні разу не програла
    #інші 85% розподіляються за перемогами у графі
    #якщо переможений суперник перемагав когось до цього, то прийде ще 0.85 * 0.85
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

    #у аргс кладемемо наш об'єкт-контейнер який вийшов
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
    #сортує по рейтингу за спаданням
    sorted_teams = sorted(items, key=get_rating, reverse=True)
    #формує топ від 1 до потрібної кількості
    top_teams = sorted_teams[:top_n]
    #створює заголовк таблиці з відступом 20 по лівому краю
    header = f"{'Місце':<6} | {'Команда':<20} | {'PageRank':<10} | {'Класичний (+1/-1)':<18}"
    #рахує скільки треба дефісів, щоб робити горизонтальну лінію по ширині рядка
    separator = "-" * len(header)

    #виводиться шапку таблиці
    print("\n" + separator)
    print(header)
    print(separator)


    place = 1
    #розпаковує топтімс по черзі на: (назву, рейтинг(PR))
    for team, score in top_teams:
        #дістає класчиний рахунок команди
        classic = classic_scores.get(team, 0)
        #щоб виводився класичний рахунок з (+) перед цифрою
        classic_str = f"{classic:+d}"
        #вивід рейтингу команди
        print(f"{place:<6} | {team:<20} | {score:<10.4f} | {classic_str:<18}")
        place += 1

    print(separator + "\n")


def main():
    """
    Головна функція програми, яка поєднує етапи обробки даних та вивід результату.

    Послідовність виконання:
        1. Зчитує параметри командного рядка (`parse_args`).
        2. Завантажує матчі з файлу через парсер Радомира (`load_matches`).
        3. Будує зважений граф турніру (модуль Мирослави).
        4. Рахує рейтинг PageRank та класичні бали (модуль Марини).
        5. Виводить підсумкову таблицю в термінал (`print_leaderboard`).
    """
    #зчитує все що написано після cli.py
    #зберігає у аргс усі 4 налаштування (file, preset, damping, top)
    args = parse_args()
    print(f"Завантаження матчів із файлу: {args.file} (пресет: {args.preset})...")

    try: #викликає функцію радомира з файлу parser.py
    #передає у matches - список з об'єктів: Match(team1, team2, score1, score2, date)
        matches = load_matches(args.file, columns=args.preset)
    except (FileNotFoundError, ParseError) as err:
        print(f"Помилка під час читання файлу: {err}")
        return

    print(f"Успішно завантажено матчів: {len(matches)}")
    #будує граф турніру
    graph = mock_build_graph(matches)
    #розрахунок рейтингу pagerank
    pr_scores = mock_calculate_pagerank(graph, args.damping)
    #розрахунок класичної таблиці турніру
    classic_scores = mock_classic_table(matches)

    #виводиться підсумкова таблиця в консоль
    print_leaderboard(pr_scores, classic_scores, args.top)


if __name__ == "__main__":
    main()
