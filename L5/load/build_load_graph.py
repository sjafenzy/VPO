import csv
from collections import defaultdict
from pathlib import Path
from statistics import median

import matplotlib.pyplot as plt
from matplotlib.ticker import MaxNLocator

ROOT = Path(__file__).resolve().parents[2]
REPORTS = ROOT / "L5" / "reports"
SCREENSHOTS = ROOT / "docs" / "screenshots"

FILES = [
    ("Базовая нагрузка (1 пользователь)", "baseline_final_stats_history.csv"),
    ("Целевая нагрузка (до 10 пользователей)", "target_final_stats_history.csv"),
    ("Стрессовая нагрузка (до 50 пользователей)", "stress_final_stats_history.csv"),
]


def load_data(filename):
    path = REPORTS / filename

    if not path.exists():
        raise FileNotFoundError(f"Файл не найден: {path}")

    grouped = defaultdict(list)

    with path.open("r", encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)

        for row in reader:
            if row.get("Name") != "Aggregated":
                continue

            try:
                users = int(float(row["User Count"]))
                p95 = float(row["95%"])
            except (ValueError, TypeError, KeyError):
                continue

            if users > 0:
                grouped[users].append(p95)

    points = sorted(
        (users, median(values))
        for users, values in grouped.items()
        if values
    )

    if not points:
        raise ValueError(
            f"В файле {filename} нет записей с числом пользователей "
            "больше нуля и рассчитанным p95."
        )

    return points


def main():
    fig, ax = plt.subplots(figsize=(11, 6))

    for label, filename in FILES:
        points = load_data(filename)

        users = [point[0] for point in points]
        p95_values = [point[1] for point in points]

        ax.plot(
            users,
            p95_values,
            marker="o",
            linewidth=2,
            markersize=4,
            label=label,
        )

        print(
            f"{label}: "
            f"{len(points)} точек, "
            f"пользователи {min(users)}–{max(users)}, "
            f"p95 {min(p95_values):.2f}–{max(p95_values):.2f} мс"
        )

    ax.set_title("Зависимость p95 времени ответа от числа пользователей")
    ax.set_xlabel("Количество одновременно работающих пользователей")
    ax.set_ylabel("Время ответа p95, мс")
    ax.xaxis.set_major_locator(MaxNLocator(integer=True))
    ax.grid(True, alpha=0.3)
    ax.legend()
    fig.tight_layout()

    SCREENSHOTS.mkdir(parents=True, exist_ok=True)

    report_path = REPORTS / "response-time-vs-users.png"
    screenshot_path = SCREENSHOTS / "fig-22-load-graph.png"

    fig.savefig(report_path, dpi=160)
    fig.savefig(screenshot_path, dpi=160)

    print("\nГрафик успешно создан:")
    print(report_path)
    print(screenshot_path)

    plt.close(fig)


if __name__ == "__main__":
    main()
