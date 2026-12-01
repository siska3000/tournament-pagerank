
"""Building a weighted directed graph."""


def build_graph(matches):
    """
    Build a weighted directed graph from match results.

    Each team is represented as a vertex.
    Edges are directed from the losing team to the winning team.
    Edge weights depend on the score difference and match date.
    Draws create two edges with equal weights.
    Weights of repeated matches are added together.

    Return a dictionary representing the graph.
    """

    graph = {}

    half_life = 365
    draw_weight = 0.5

    if not matches:
        return graph

    latest_date = matches[0].date

    for match in matches:
        latest_date = max(latest_date, match.date)

    for match in matches:
        first_team = match.team1
        second_team = match.team2
        first_score = match.score1
        second_score = match.score2

        #Додаємо вершини графа
        if first_team not in graph:
            graph[first_team] = {}

        if second_team not in graph:
            graph[second_team] = {}

        #Давність матчу
        days_passed = (latest_date - match.date).days

        #Обчислюємо коефіцієнт згасання
        time_weight = 0.5 ** (days_passed / half_life)

        #Перемогла перша команда
        if first_score > second_score:
            weight = (first_score - second_score) * time_weight

            if first_team not in graph[second_team]:
                graph[second_team][first_team] = weight
            else:
                graph[second_team][first_team] += weight

        #Перемогла друга команда
        elif second_score > first_score:
            weight = (second_score - first_score) * time_weight


            if second_team not in graph[first_team]:
                graph[first_team][second_team] = weight
            else:
                graph[first_team][second_team] += weight


        #Нічия
        else:
            weight = draw_weight * time_weight

            if second_team not in graph[first_team]:
                graph[first_team][second_team] = weight
            else:
                graph[first_team][second_team] += weight

            if first_team not in graph[second_team]:
                graph[second_team][first_team] = weight
            else:
                graph[second_team][first_team] += weight

    return graph
