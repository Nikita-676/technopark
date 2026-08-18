"""Визуализация графа дорожной сети."""

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, Circle

import config
from simulation.network import build_grid


COLORS = {
    "house": "#4CAF50",        # зелёный
    "office": "#2196F3",       # синий
    "intersection": "#FFFFFF", # белый
}

LABELS = {
    "house": "Дом",
    "office": "Офис",
    "intersection": "Перекрёсток",
}


def draw():
    network = build_grid()

    fig, ax = plt.subplots(figsize=(10, 7))

    # Рёбра
    for edge in network.edges:
        sx, sy = edge.source.x, edge.source.y
        tx, ty = edge.target.x, edge.target.y
        dx, dy = tx - sx, ty - sy

        if dx > 0:
            shift = (0, -0.06)
        elif dx < 0:
            shift = (0, 0.06)
        elif dy > 0:
            shift = (0.06, 0)
        else:
            shift = (-0.06, 0)

        x1, y1 = sx + shift[0], sy + shift[1]
        x2, y2 = tx + shift[0], ty + shift[1]

        color = "#4A90D9" if edge.is_bridge else "#888888"
        lw = 2.0 if edge.is_bridge else 1.2

        arrow = FancyArrowPatch(
            (x1, y1),
            (x2, y2),
            arrowstyle="->",
            mutation_scale=12,
            color=color,
            linewidth=lw,
            shrinkA=18,
            shrinkB=18,
            zorder=1,
        )
        ax.add_patch(arrow)

    # Узлы
    for inter in network.intersections.values():
        role_for_color = inter.role
        color = COLORS[role_for_color]
        circle = Circle(
            (inter.x, inter.y),
            radius=0.18,
            color=color,
            zorder=3,
            ec="black",
            linewidth=1.5,
        )
        ax.add_patch(circle)

    # Легенда — добавляем отдельную запись для мостовых рёбер
    legend_roles = ["house", "office", "intersection"]
    handles = [
        plt.Line2D(
            [0], [0],
            marker="o",
            color="w",
            label=LABELS[role],
            markerfacecolor=COLORS[role],
            markeredgecolor="black",
            markersize=14,
        )
        for role in legend_roles
    ]
    handles.append(plt.Line2D([0], [0], color="#4A90D9", linewidth=2.5, label="Мост"))
    ax.legend(handles=handles, loc="upper right", framealpha=0.95)

    # Динамические границы под фактический размер сети
    xs = [i.x for i in network.intersections.values()]
    ys = [i.y for i in network.intersections.values()]
    ax.set_xlim(min(xs) - 0.6, max(xs) + 0.6)
    ax.set_ylim(min(ys) - 0.6, max(ys) + 0.6)
    ax.set_aspect("equal")
    ax.set_xlabel("Восток →)")
    ax.set_ylabel("Север →)")

    n_houses = len(network.houses())
    n_offices = len(network.offices())
    n_total = len(network.intersections)
    ax.set_title(
        f"Дорожная сеть: {n_total} узлов "
        f"({n_houses} домов, {n_offices} офисов)\n"
        f"Мосты — длинные рёбра через реку (без промежуточного узла)"
    )
    ax.grid(True, alpha=0.3, linestyle="--")

    out_path = "network.png"
    fig.tight_layout()
    fig.savefig(out_path, dpi=150)
    plt.close(fig)
    print(f"saved {out_path}")


if __name__ == "__main__":
    draw()
