"""Запуск экспериментов и построение графиков сравнения алгоритмов."""

from __future__ import annotations
import random
from dataclasses import dataclass

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

import config
from simulation.controllers import (
    AdaptiveController,
    FixedController,
    PerIntersectionFixedController,
    compute_per_intersection_webster_phases,
    compute_webster_phases,
)
from simulation.engine import Engine
from simulation.generator import TrafficGenerator
from simulation.log_util import setup_log
from simulation.network import build_grid


WATCHED_POS = (2, 1)  # подход к нижнему мосту — для линейного графика очереди

# Отображаемые названия для графиков и таблиц
ALGO_LABELS = {
    "fixed":         "Фиксированный (30/30)",
    "optimal_fixed": "Оптимальный фиксированный",
    "adaptive":      "Адаптивный",
}
INTENSITY_LABELS = {
    "low":        "низкая",
    "mid":        "средняя",
    "high":       "высокая",
    "saturating": "насыщение",
}


@dataclass
class RunResult:
    metrics: dict
    queue_total_per_tick: list[int]
    watched_queue_per_tick: list[int]


def calibrate_flows(intensity_label: str) -> dict[tuple[int, int], dict[str, int]]:
    """Калибровочный прогон: измеряем потоки NS/EW на каждом перекрёстке.

    Используем фиксированный нейтральный контроллер (30/30) и усредняем
    flow_counter по нескольким сидам для устойчивости.
    """
    rng_seed = 42
    rng = random.Random(rng_seed)
    network = build_grid()
    controller = FixedController(
        ns_duration=config.FIXED_NAIVE_DURATION,
        ew_duration=config.FIXED_NAIVE_DURATION,
    )
    lam = config.INTENSITIES[intensity_label]
    generator = TrafficGenerator(network, spawn_rate=lam, scenario=config.SCENARIO, rng=rng)
    engine = Engine(network, controller, generator, rng)
    engine.run(config.SIM_TICKS)
    return dict(engine.flow_counter)


def run_one(algorithm: str, intensity_label: str, seed: int,
            per_intersection_phases: dict | None = None) -> RunResult:
    rng = random.Random(seed)
    network = build_grid()
    if algorithm == "fixed":
        d = config.FIXED_NAIVE_DURATION
        controller = FixedController(ns_duration=d, ew_duration=d)
    elif algorithm == "optimal_fixed":
        assert per_intersection_phases is not None
        controller = PerIntersectionFixedController(per_intersection_phases)
    else:
        controller = AdaptiveController()
    lam = config.INTENSITIES[intensity_label]
    generator = TrafficGenerator(
        network, spawn_rate=lam, scenario=config.SCENARIO, rng=rng
    )
    engine = Engine(network, controller, generator, rng, watched_pos=WATCHED_POS)
    metrics = engine.run(config.SIM_TICKS)
    return RunResult(
        metrics=metrics,
        queue_total_per_tick=engine.metrics.queue_total_per_tick,
        watched_queue_per_tick=engine.metrics.watched_queue_per_tick,
    )


def aggregate(runs: list[RunResult]) -> dict:
    keys = [
        "avg_wait_seconds",
        "max_queue_length",
        "avg_total_queue",
        "throughput_per_min",
        "stops_per_km",
        "completion_rate",
    ]
    out = {}
    for k in keys:
        vals = [r.metrics[k] for r in runs]
        out[k] = (float(np.mean(vals)), float(np.std(vals)))
    return out


def run_all() -> dict:
    """{intensity: {algorithm: aggregated_metrics}, plus raw per_tick для линий}."""
    results: dict = {}
    for label in config.INTENSITIES.keys():
        results[label] = {}
        # Калибровка: измеряем потоки и считаем фазы Вебстера для каждого перекрёстка
        flows = calibrate_flows(label)
        per_intersection_phases = compute_per_intersection_webster_phases(flows)
        for algo in config.ALGORITHMS:
            runs = []
            for seed in config.SEEDS:
                r = run_one(algo, label, seed, per_intersection_phases)
                m = r.metrics
                print(
                    f"  {ALGO_LABELS[algo]:>26} / {INTENSITY_LABELS[label]:>10} / seed={seed}  "
                    f"ожид={m['avg_wait_seconds']:>6.1f}с  "
                    f"проп={m['throughput_per_min']:>5.1f}/мин  "
                    f"завер={m['completion_rate']*100:>5.1f}%",
                    flush=True,
                )
                runs.append(r)
            results[label][algo] = {
                "agg": aggregate(runs),
                "runs": runs,
            }
    return results


def plot_bar_comparison(results: dict, out_path: str):
    metrics_meta = [
        ("avg_wait_seconds", "Среднее время ожидания, с", False),
        ("max_queue_length", "Макс. длина очереди, машин", False),
        ("throughput_per_min", "Пропускная способность, маш/мин", True),
        ("stops_per_km", "Остановок на км", False),
    ]
    intensities = list(config.INTENSITIES.keys())
    algorithms = config.ALGORITHMS

    fig, axes = plt.subplots(2, 2, figsize=(12, 8))
    axes = axes.flatten()

    x = np.arange(len(intensities))
    n_algo = len(algorithms)
    width = 0.22
    offsets = np.linspace(-(n_algo - 1) / 2, (n_algo - 1) / 2, n_algo) * width

    for ax, (key, title, higher_better) in zip(axes, metrics_meta):
        for i, algo in enumerate(algorithms):
            means = [results[lab][algo]["agg"][key][0] for lab in intensities]
            stds = [results[lab][algo]["agg"][key][1] for lab in intensities]
            ax.bar(
                x + offsets[i],
                means,
                width,
                yerr=stds,
                label=ALGO_LABELS[algo],
                capsize=4,
            )
        ax.set_xticks(x)
        ax.set_xticklabels([INTENSITY_LABELS[lab] for lab in intensities])
        suffix = " (больше = лучше)" if higher_better else " (меньше = лучше)"
        ax.set_title(title + suffix)
        ax.set_xlabel("Интенсивность трафика")
        ax.legend()
        ax.grid(axis="y", alpha=0.3)

    fig.suptitle("Сравнение фиксированного и адаптивного управления")
    fig.tight_layout()
    fig.savefig(out_path, dpi=120)
    plt.close(fig)
    print(f"  saved {out_path}")


def plot_queue_over_time(results: dict, intensity_label: str, out_path: str):
    fig, ax = plt.subplots(figsize=(12, 4))
    for algo in config.ALGORITHMS:
        runs = results[intensity_label][algo]["runs"]
        arr = np.array([r.watched_queue_per_tick for r in runs])
        mean_q = arr.mean(axis=0)
        ax.plot(mean_q, label=ALGO_LABELS[algo])
    ax.set_xlabel("Тик (секунда симуляции)")
    ax.set_ylabel(f"Длина очереди на подходе к мосту {WATCHED_POS}")
    ax.set_title(
        f"Динамика очереди, интенсивность = {INTENSITY_LABELS[intensity_label]}"
    )
    ax.legend()
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(out_path, dpi=120)
    plt.close(fig)
    print(f"  saved {out_path}")


def print_summary(results: dict) -> None:
    d = config.FIXED_NAIVE_DURATION
    phase_label = {
        "fixed": f"{d}/{d}",
        "optimal_fixed": "по узлам",
        "adaptive": "—",
    }
    print("\n=== сводка ===")
    header = (
        f"{'интенсивность':>13}  {'алгоритм':>26}  {'NS/EW':>8}  {'ожид, с':>8}  "
        f"{'макс_оч':>7}  {'ср_оч':>6}  {'проп/мин':>9}  {'завер%':>7}  {'ост/км':>7}"
    )
    print(header)
    print("-" * len(header))
    for lab in config.INTENSITIES.keys():
        for algo in config.ALGORITHMS:
            agg = results[lab][algo]["agg"]
            print(
                f"{INTENSITY_LABELS[lab]:>13}  {ALGO_LABELS[algo]:>26}  "
                f"{phase_label[algo]:>8}  "
                f"{agg['avg_wait_seconds'][0]:>8.2f}  "
                f"{agg['max_queue_length'][0]:>7.1f}  "
                f"{agg['avg_total_queue'][0]:>6.1f}  "
                f"{agg['throughput_per_min'][0]:>9.2f}  "
                f"{agg['completion_rate'][0]*100:>6.1f}%  "
                f"{agg['stops_per_km'][0]:>7.3f}"
            )


if __name__ == "__main__":
    setup_log("run.log", banner="main.py: эксперименты Fixed / Optimal-Fixed / Adaptive")
    print("Запуск экспериментов...")
    results = run_all()
    print_summary(results)
    plot_bar_comparison(results, "results_bars.png")
    plot_queue_over_time(results, "high", "results_queue_high.png")
    plot_queue_over_time(results, "saturating", "results_queue_saturating.png")
    print("Готово.")
