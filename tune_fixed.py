"""Подбор оптимальных (ns_duration, ew_duration) для FixedController.

Перебор по сетке: для каждой интенсивности находит пару фаз,
минимизирующую среднее время ожидания. Усреднение по нескольким seed'ам.

Запуск: .venv/bin/python tune_fixed.py
"""

from __future__ import annotations
import random
import itertools

import config
from simulation.controllers import FixedController
from simulation.engine import Engine
from simulation.generator import TrafficGenerator
from simulation.log_util import setup_log
from simulation.network import build_grid


PHASE_OPTIONS = [10, 15, 20, 30, 50]
TUNE_SEEDS = [0, 1]


def evaluate(ns: int, ew: int, intensity: float, seed: int) -> dict:
    rng = random.Random(seed)
    network = build_grid()
    controller = FixedController(ns_duration=ns, ew_duration=ew)
    gen = TrafficGenerator(network, intensity, config.SCENARIO, rng)
    eng = Engine(network, controller, gen, rng)
    return eng.run(config.SIM_TICKS)


def tune() -> dict:
    recommendations: dict[str, tuple[int, int]] = {}

    for label, lam in config.INTENSITIES.items():
        print(f"\n=== интенсивность {label} (λ={lam}) ===")
        print(
            f"{'NS':>4} {'EW':>4} {'wait_s':>8} {'max_q':>6} {'thr/min':>8} {'compl%':>7}"
        )
        print("-" * 50)

        results: dict[tuple[int, int], tuple[float, float, float, float]] = {}
        combos = list(itertools.product(PHASE_OPTIONS, PHASE_OPTIONS))
        for i, (ns, ew) in enumerate(combos, 1):
            waits, qs, thrs, compls = [], [], [], []
            for s in TUNE_SEEDS:
                m = evaluate(ns, ew, lam, s)
                waits.append(m["avg_wait_seconds"])
                qs.append(m["max_queue_length"])
                thrs.append(m["throughput_per_min"])
                compls.append(m["completion_rate"])
            w = sum(waits) / len(waits)
            q = sum(qs) / len(qs)
            t = sum(thrs) / len(thrs)
            c = sum(compls) / len(compls)
            results[(ns, ew)] = (w, q, t, c)
            print(
                f"  [{i:>2}/{len(combos)}] NS={ns:>2} EW={ew:>2}  "
                f"wait={w:>7.2f}s  max_q={q:>4.1f}  thr={t:>6.2f}/min  "
                f"compl={c*100:>5.1f}%",
                flush=True,
            )

        best = min(results, key=lambda k: results[k][0])
        recommendations[label] = best

        # Топ-5 по wait_all
        print("\n  Топ-5 по avg_wait_all:")
        sorted_keys = sorted(results, key=lambda k: results[k][0])
        for k in sorted_keys[:5]:
            ns, ew = k
            w, q, t, c = results[k]
            mark = " <-- best" if k == best else ""
            print(
                f"  {ns:>4} {ew:>4} {w:>8.2f} {q:>6.1f} {t:>8.2f} {c*100:>6.1f}%{mark}"
            )

    print("\n" + "=" * 40)
    print("Рекомендации (вставить в config.FIXED_PHASES_PER_INTENSITY):")
    print("{")
    for k, v in recommendations.items():
        print(f'    "{k}": {v},')
    print("}")
    return recommendations


if __name__ == "__main__":
    setup_log("run.log", banner="tune_fixed.py: подбор NS/EW фаз")
    tune()
