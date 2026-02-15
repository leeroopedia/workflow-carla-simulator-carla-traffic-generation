#!/usr/bin/env python3
"""
Generate NPC traffic in a CARLA simulation.

Spawns vehicles and pedestrians, configures the Traffic Manager, and keeps the
simulation running until interrupted with Ctrl+C.  All actors are cleaned up
on exit.

Usage:
    python scripts/generate_traffic.py
    python scripts/generate_traffic.py --config config/traffic_config.yaml
    python scripts/generate_traffic.py -n 50 -w 30 --seed 42
    python scripts/generate_traffic.py --help
"""

from __future__ import annotations

import argparse
import logging
import sys
import time
from pathlib import Path

# Allow running from the repo root without installing
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from numpy import random as np_random

from src.core.connection import connect, configure_synchronous_mode
from src.traffic.manager import TrafficManagerSetup
from src.traffic.vehicles import VehicleSpawner
from src.walkers.spawner import WalkerSpawner
from src.utils.cleanup import destroy_all_actors

logger = logging.getLogger(__name__)


def _load_yaml_config(path: str) -> dict:
    """Load a YAML config file and return a dict."""
    try:
        import yaml
    except ImportError:
        logger.error("PyYAML is required to load config files: pip install pyyaml")
        sys.exit(1)
    with open(path) as f:
        return yaml.safe_load(f) or {}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--config",
        type=str,
        default=None,
        help="Path to a YAML configuration file (overrides CLI defaults)",
    )
    parser.add_argument(
        "--host",
        default="127.0.0.1",
        help="CARLA server host (default: 127.0.0.1)",
    )
    parser.add_argument(
        "-p", "--port",
        type=int,
        default=2000,
        help="CARLA server port (default: 2000)",
    )
    parser.add_argument(
        "-n", "--number-of-vehicles",
        type=int,
        default=30,
        help="Number of NPC vehicles to spawn (default: 30)",
    )
    parser.add_argument(
        "-w", "--number-of-walkers",
        type=int,
        default=10,
        help="Number of pedestrian walkers to spawn (default: 10)",
    )
    parser.add_argument(
        "--safe",
        action="store_true",
        help="Only spawn car-type vehicles (no bikes/trikes)",
    )
    parser.add_argument(
        "--filterv",
        default="vehicle.*",
        help='Vehicle blueprint filter (default: "vehicle.*")',
    )
    parser.add_argument(
        "--generationv",
        default="All",
        help='Vehicle generation filter — "All", "2", or "3" (default: "All")',
    )
    parser.add_argument(
        "--filterw",
        default="walker.pedestrian.*",
        help='Walker blueprint filter (default: "walker.pedestrian.*")',
    )
    parser.add_argument(
        "--generationw",
        default="All",
        help='Walker generation filter — "All", "2", or "3" (default: "All")',
    )
    parser.add_argument(
        "--tm-port",
        type=int,
        default=8000,
        help="Traffic Manager port (default: 8000)",
    )
    parser.add_argument(
        "--asynch",
        action="store_true",
        help="Run in asynchronous mode (not recommended for determinism)",
    )
    parser.add_argument(
        "--hybrid",
        action="store_true",
        help="Enable hybrid physics mode in Traffic Manager",
    )
    parser.add_argument(
        "-s", "--seed",
        type=int,
        default=None,
        help="Random seed for reproducible traffic patterns",
    )
    parser.add_argument(
        "--seedw",
        type=int,
        default=0,
        help="Seed for pedestrian module (default: 0 = random)",
    )
    parser.add_argument(
        "--car-lights-on",
        action="store_true",
        help="Enable automatic vehicle light management",
    )
    parser.add_argument(
        "--hero",
        action="store_true",
        help="Mark the first spawned vehicle as hero",
    )
    parser.add_argument(
        "--respawn",
        action="store_true",
        help="Respawn dormant vehicles (large maps only)",
    )
    parser.add_argument(
        "--no-rendering",
        action="store_true",
        help="Disable server-side rendering for faster simulation",
    )
    parser.add_argument(
        "--speed-difference",
        type=float,
        default=30.0,
        help="Global speed difference percentage (default: 30.0)",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()

    # Optionally overlay YAML config onto defaults
    if args.config:
        cfg = _load_yaml_config(args.config)
        for key, value in cfg.items():
            attr = key.replace("-", "_")
            if hasattr(args, attr):
                setattr(args, attr, value)

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    )

    np_random.seed(args.seed if args.seed is not None else int(time.time()))

    vehicle_ids: list = []
    walker_all_ids: list = []
    synchronous_master = False

    # --- Connect -------------------------------------------------------------
    client = connect(host=args.host, port=args.port)
    world = client.get_world()

    try:
        # --- Step 1: Initialise Traffic Manager ------------------------------
        tm_setup = TrafficManagerSetup(
            client=client,
            port=args.tm_port,
            seed=args.seed,
            hybrid=args.hybrid,
            respawn_dormant=args.respawn,
        )

        # --- Step 1b: Synchronous mode ---------------------------------------
        if not args.asynch:
            synchronous_master = configure_synchronous_mode(
                world,
                tm_setup.tm,
                no_rendering=args.no_rendering,
            )
        else:
            logger.warning(
                "Running in asynchronous mode — traffic may behave unexpectedly"
            )

        # --- Step 2–3: Spawn vehicles ----------------------------------------
        vehicle_spawner = VehicleSpawner(
            world=world,
            tm_port=tm_setup.port,
            filter_pattern=args.filterv,
            generation=args.generationv,
            safe=args.safe,
        )
        vehicle_ids = vehicle_spawner.spawn(
            client=client,
            num_vehicles=args.number_of_vehicles,
            hero=args.hero,
            synchronous_master=synchronous_master,
        )

        # --- Step 3b: Automatic vehicle lights --------------------------------
        if args.car_lights_on:
            tm_setup.enable_vehicle_lights(world, vehicle_ids)

        # --- Steps 4–5: Spawn walkers ----------------------------------------
        walker_spawner = WalkerSpawner(
            world=world,
            filter_pattern=args.filterw,
            generation=args.generationw,
            seed=args.seedw,
        )
        walker_group = walker_spawner.spawn(
            client=client,
            num_walkers=args.number_of_walkers,
            synchronous_master=synchronous_master,
        )
        walker_all_ids = walker_group.all_ids

        # --- Step 6: Configure traffic behaviour -----------------------------
        tm_setup.configure_behavior(speed_difference=args.speed_difference)

        # --- Summary ----------------------------------------------------------
        logger.info(
            "Traffic running: %d vehicles, %d walkers — press Ctrl+C to stop",
            len(vehicle_ids),
            len(walker_group.walker_ids),
        )

        # --- Simulation loop --------------------------------------------------
        while True:
            if not args.asynch and synchronous_master:
                world.tick()
            else:
                world.wait_for_tick()

    except KeyboardInterrupt:
        logger.info("Interrupted by user")

    finally:
        # --- Step 7: Cleanup --------------------------------------------------
        destroy_all_actors(
            client=client,
            world=world,
            vehicle_ids=vehicle_ids,
            walker_all_ids=walker_all_ids,
            synchronous_master=synchronous_master,
        )


if __name__ == "__main__":
    main()
