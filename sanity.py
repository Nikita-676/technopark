"""Простые проверки: одна машина едет, очередь не растёт бесконечно."""

import random

import config
from simulation.network import build_grid
from simulation.controllers import FixedController, AdaptiveController
from simulation.generator import TrafficGenerator
from simulation.engine import Engine


def sanity_one_car():
    print("=== sanity 1: одна машина дом->офис ===")
    network = build_grid()
    rng = random.Random(0)

    # Создаём машину вручную: из (0,0) в (1,1)
    from simulation.vehicle import Vehicle

    origin = network.at(0, 0)
    destination = network.at(1, 1)
    # Поставим в первую ячейку выходного ребра дома
    edge_out = next(iter(origin.edges_out.values()))
    car = Vehicle(id=0, origin=origin, destination=destination, spawn_time=0,
                  edge=edge_out, cell=0)
    edge_out.cells[0] = car

    class NullGen:
        def tick(self, t): return []

    eng = Engine(network, FixedController(), NullGen(), rng)
    eng.vehicles.append(car)

    for t in range(80):
        eng.tick()
        if car.state == "done":
            print(f"  arrived at tick {t}, wait={car.wait_time}, stops={car.stops_count}, dist_cells={car.distance_cells}")
            break
    else:
        print("  FAIL: не доехала за 80 тиков")
        print(f"  state={car.state}, edge.target={car.edge.target.pos if car.edge else None}, cell={car.cell}")


def sanity_50_cars():
    print("\n=== sanity 2: 50 машин на одном перекрёстке (fixed) ===")
    network = build_grid()
    rng = random.Random(1)
    gen = TrafficGenerator(network, spawn_rate=config.LAMBDA_HIGH,
                            scenario=config.SCENARIO_MORNING, rng=rng)
    eng = Engine(network, FixedController(), gen, rng,
                 watched_pos=(1, 1))
    res = eng.run(600)
    print(f"  finished={res['n_finished']}/{res['n_total']}")
    print(f"  avg_wait={res['avg_wait_seconds']:.1f}s, max_q={res['max_queue_length']}, "
          f"thr={res['throughput_per_min']:.1f}/min, stops/km={res['stops_per_km']:.2f}")


def sanity_adaptive():
    print("\n=== sanity 3: то же с adaptive ===")
    network = build_grid()
    rng = random.Random(1)
    gen = TrafficGenerator(network, spawn_rate=config.LAMBDA_HIGH,
                            scenario=config.SCENARIO_MORNING, rng=rng)
    eng = Engine(network, AdaptiveController(), gen, rng,
                 watched_pos=(1, 1))
    res = eng.run(600)
    print(f"  finished={res['n_finished']}/{res['n_total']}")
    print(f"  avg_wait={res['avg_wait_seconds']:.1f}s, max_q={res['max_queue_length']}, "
          f"thr={res['throughput_per_min']:.1f}/min, stops/km={res['stops_per_km']:.2f}")


if __name__ == "__main__":
    sanity_one_car()
    sanity_50_cars()
    sanity_adaptive()
