#test data
strength = {"A": 80, "B": 60, "C": 40, "D": 20}

matches = [
    ("A", "D", 2, 0),
    ("B", "C", 1, 1),
    ("A", "C", 1, 0),
    ("D", "B", 2, 1),
    ("A", "B", 0, 0),
    ("C", "D", 3, 1),
    ("D", "A", 1, 0),
    ("C", "B", 0, 2),
    ("C", "A", 0, 1),
    ("B", "D", 2, 0),
    ("B", "A", 1, 0),
    ("D", "C", 2, 2),
]

LAM, D, EPS, DRAW_POINTS, DELTA = 1, 0.85, 1, 0.5, 10**-12
#test data

N = len(strength)

def winning_prize(winner, loser):
    return 1 + LAM * max(0, (strength[loser] - strength[winner]) / (strength[winner] + strength[loser]))

def build_weight_graph(matches):
    teams = list(strength)
    W = {i: {j: 0.0 for j in teams} for i in teams} #граф Kn

    for team1, team2, score1, score2 in matches:
        if score1 > score2:            # перемогла team1
            winner, loser = team1, team2
            W[loser][winner] += winning_prize(winner, loser)
        elif score2 > score1:          # перемогла team2
            winner, loser = team2, team1
            W[loser][winner] += winning_prize(winner, loser)
        else:                          # нічия
            W[team1][team2] += DRAW_POINTS
            W[team2][team1] += DRAW_POINTS

    return W
W = build_weight_graph(matches)
P = {i: sum(W[j][i] for j in W) for i in W} #словник команда: {скільки очок команда заробила}
L = {i: sum(W[i][j] for j in W) for i in W} #словник команда: {скільки очок команда дала}

sum_P = sum(P.values())
sum_L = sum(L.values())

#базовий розподіл (базовий скор)
u = {i: (P[i]+EPS)/(sum_P+N*EPS) for i in P} #EPS - псевдобал>0
#перевірка
print(int(sum(u.values()))==1)

#частка що віддає вершина
T = {
    i: {
        j: W[i][j] / L[i] if L[i] > 0 else u[j]
        for j in W
    }
    for i in W
}

#головна частина
PR = u.copy()

# ітерації PageRank
DELTA = 10**-12

while True:
    new_PR = {
        i: (1-D)*u[i] + D*sum(T[j][i]*PR[j] for j in T)
        for i in T
    }

    if sum(abs(new_PR[i]-PR[i]) for i in PR) < DELTA:
        break

    PR = new_PR

# фінальний рейтинг
ranking = sorted(PR, key=lambda i: PR[i], reverse=True)

for i in ranking:
    print(i, PR[i])


#додатковий функціонал
import math
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch

def draw_graph(W, rank=None, filename=None):
    teams = list(W)
    n = len(teams)
    pos = {t: (math.cos(2 * math.pi * k / n + math.pi / 4),
               math.sin(2 * math.pi * k / n + math.pi / 4))
           for k, t in enumerate(teams)}
    rad = 0.2
    fig, ax = plt.subplots(figsize=(7, 7))
    ax.set_aspect("equal")
    ax.axis("off")
    ax.set_xlim(-1.5, 1.5)
    ax.set_ylim(-1.5, 1.5)

    for i in teams:
        for j in teams:
            w = W[i][j]
            if w > 0:
                ax.add_patch(FancyArrowPatch(
                    pos[i], pos[j], connectionstyle=f"arc3,rad={rad}",
                    arrowstyle="-|>", mutation_scale=15,
                    shrinkA=22, shrinkB=22, color="gray"))
                (x1, y1), (x2, y2) = pos[i], pos[j]
                dx, dy = x2 - x1, y2 - y1
                lx = (x1 + x2) / 2 + 0.5 * rad * dy
                ly = (y1 + y2) / 2 - 0.5 * rad * dx
                ax.text(lx, ly, f"{w:.2f}", fontsize=9, ha="center", va="center",
                        bbox=dict(fc="white", ec="none", pad=1))

    for t in teams:
        size = 1500 if rank is None else 800 + 6000 * rank[t]
        ax.scatter(*pos[t], s=size, color="#cfe8ef", edgecolor="teal", zorder=3)
        ax.text(*pos[t], t, ha="center", va="center", fontsize=14, zorder=4)

    if filename:
        fig.savefig(filename, dpi=150, bbox_inches="tight")
    else:
        plt.show()
#кінець додаткового функціоналу
