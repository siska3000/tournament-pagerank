from parser import teams_of


def calculate_classic_table(matches):
    table = {t: 0 for t in teams_of(matches)}
    for m in matches:
        if m.score1 > m.score2:
            table[m.team1] += 1
            table[m.team2] -= 1
        elif m.score2 > m.score1:
            table[m.team2] += 1
            table[m.team1] -= 1
    return table


def calculate_pagerank(graph, damping, eps=1.0, tol=1e-12, max_iter=10000):
    teams = sorted(set(graph) | {w for row in graph.values() for w in row})
    P = {t: 0.0 for t in teams}   # заробили (вхідні ваги)
    L = {t: 0.0 for t in teams}   # віддали (вихідні ваги)
    for loser, row in graph.items():
        for winner, w in row.items():
            L[loser] += w
            P[winner] += w
    total = sum(P.values()) + len(teams) * eps
    startind_pr_score = {t: (P[t] + eps) / total for t in teams}

    r = startind_pr_score.copy()
    for _ in range(max_iter):
        dangling = sum(r[t] for t in teams if L[t] == 0)
        new = {t: (1 - damping) * startind_pr_score[t] + damping * dangling * startind_pr_score[t] for t in teams}
        for loser, row in graph.items():
            if L[loser] > 0:
                for winner, w in row.items():
                    new[winner] += damping * r[loser] * w / L[loser]
        diff = sum(abs(new[t] - r[t]) for t in teams)
        r = new
        if diff < tol:
            break
    return r
