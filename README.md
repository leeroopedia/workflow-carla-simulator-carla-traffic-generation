# CARLA Traffic Generation

> Populate a CARLA simulation world with realistic NPC vehicle and pedestrian traffic using the Traffic Manager and batch spawn commands.

## Overview

### What is this?

This project provides a ready-to-run pipeline for filling a CARLA simulator world with background traffic. It batch-spawns NPC vehicles that drive autonomously via CARLA's Traffic Manager and pedestrians that walk between random destinations using AI controllers powered by the Recast/Detour navigation mesh.

### Why use this?

Training and evaluating autonomous driving systems requires realistic surrounding traffic. Manually placing and scripting dozens of vehicles and pedestrians is tedious and error-prone. This workflow automates the entire process — from connecting to the server, through spawning and configuring traffic, to graceful cleanup — so you can focus on your ego-vehicle logic.

### When to use this?

Use this workflow when you need to:

- Create dense urban traffic for ego-vehicle training or evaluation
- Collect perception datasets with realistic surrounding actors
- Stress-test a driving algorithm against varied traffic conditions
- Run repeatable scenarios with deterministic (seeded) traffic

**Example use cases:**

- Spawn 100 NPC vehicles and 50 pedestrians for a data-collection run
- Reproduce a specific traffic scenario by fixing the random seed
- Use hybrid-physics mode to simulate large-map traffic efficiently
- Run headless (no rendering) traffic for faster-than-real-time simulation

---

## Quick Start

### Prerequisites

- **CARLA Simulator** 0.9.15+ (UE5 build) running on the same machine or a reachable host
- **Python** 3.10+
- The **carla** Python package (wheel shipped with your CARLA build — not on PyPI)

### Installation

```bash
git clone https://github.com/leeroopedia/workflow-carla-simulator-carla-traffic-generation.git
cd workflow-carla-simulator-carla-traffic-generation
pip install -r requirements.txt
```

> **Note:** Install the `carla` wheel from your CARLA build:
> ```bash
> pip install /path/to/carla/PythonAPI/dist/carla-*.whl
> ```

### Basic Usage

```bash
# Start the CARLA server first, then in another terminal:
python scripts/generate_traffic.py

# Spawn 50 vehicles and 20 walkers with a fixed seed
python scripts/generate_traffic.py -n 50 -w 20 --seed 42

# Use a YAML config file
python scripts/generate_traffic.py --config config/traffic_config.yaml
```

Press **Ctrl+C** to stop — all actors are cleaned up automatically.

---

## Project Structure

```
workflow-carla-simulator-carla-traffic-generation/
├── README.md
├── requirements.txt
├── .gitignore
├── config/
│   └── traffic_config.yaml      # Default parameters (YAML)
├── scripts/
│   └── generate_traffic.py      # Main entry point
├── src/
│   ├── __init__.py
│   ├── core/
│   │   ├── __init__.py
│   │   └── connection.py        # Server connection & sync-mode setup
│   ├── traffic/
│   │   ├── __init__.py
│   │   ├── manager.py           # Traffic Manager init & behaviour config
│   │   └── vehicles.py          # Batch vehicle spawning
│   ├── walkers/
│   │   ├── __init__.py
│   │   └── spawner.py           # Pedestrian spawning with AI controllers
│   └── utils/
│       ├── __init__.py
│       ├── blueprints.py        # Blueprint library filtering
│       └── cleanup.py           # Graceful actor teardown
└── tests/
    ├── __init__.py
    └── test_blueprints.py       # Unit tests (run without a CARLA server)
```

**Why this structure?**

The workflow follows a clear simulation pipeline (connect → spawn vehicles → spawn walkers → configure → run → cleanup). Each stage is a separate module so you can import and compose individual pieces in your own scripts. The `src/` package groups code by responsibility (core connection, vehicle traffic, pedestrian walkers, shared utilities), which mirrors how CARLA's own examples separate concerns and scales well if you add sensor collection or agent logic later.

---

## Configuration

All parameters can be set via CLI flags, a YAML config file, or both (CLI flags override YAML values).

### Key Parameters

| Parameter | CLI Flag | Description | Default |
|-----------|----------|-------------|---------|
| Number of vehicles | `-n` / `--number-of-vehicles` | NPC vehicles to spawn | `30` |
| Number of walkers | `-w` / `--number-of-walkers` | Pedestrian walkers to spawn | `10` |
| Random seed | `-s` / `--seed` | Seed for deterministic traffic | `None` (random) |
| Walker seed | `--seedw` | Seed for pedestrian placement | `0` (random) |
| Safe mode | `--safe` | Only spawn car-type vehicles | `false` |
| Vehicle filter | `--filterv` | Blueprint wildcard for vehicles | `vehicle.*` |
| Walker filter | `--filterw` | Blueprint wildcard for walkers | `walker.pedestrian.*` |
| Generation filter | `--generationv` / `--generationw` | Restrict to blueprint generation | `All` |
| TM port | `--tm-port` | Traffic Manager TCP port | `8000` |
| Hybrid physics | `--hybrid` | Only simulate physics near hero | `false` |
| No rendering | `--no-rendering` | Disable server-side rendering | `false` |
| Async mode | `--asynch` | Run without synchronous ticking | `false` |
| Speed difference | `--speed-difference` | Global % below speed limit | `30.0` |
| Hero vehicle | `--hero` | First vehicle gets "hero" role | `false` |
| Car lights | `--car-lights-on` | Auto headlights/indicators | `false` |

---

## Detailed Usage

### Step-by-Step Guide

The workflow executes seven steps in sequence:

1. **Initialize Traffic Manager** — Obtain a TM instance and configure global parameters (safety distance, hybrid physics, random seed).

2. **Configure Vehicle Blueprints** — Filter the blueprint library for vehicles, optionally restricting by generation or type (safe mode).

3. **Batch Spawn NPC Vehicles** — Retrieve map spawn points, shuffle them, and spawn vehicles in a single `apply_batch_sync` call. Each vehicle is atomically registered with the TM for autopilot.

4. **Spawn Pedestrian Walkers** — Generate random locations on the navigation mesh and batch-spawn walker actors with paired AI controllers.

5. **Initialize Walker AI Controllers** — Start each controller, assign a random navigation-mesh destination, and set walking/running speed.

6. **Configure Traffic Behaviour** — Apply global speed difference and per-vehicle overrides (traffic light/sign compliance, lane changes).

7. **Cleanup Traffic** — On exit (Ctrl+C), restore world settings, stop walker controllers, and batch-destroy all actors.

### Advanced Options

```bash
# Large-map setup: hybrid physics + dormant respawn
python scripts/generate_traffic.py -n 200 -w 100 --hybrid --respawn

# Headless fast simulation
python scripts/generate_traffic.py -n 50 --no-rendering

# Deterministic scenario
python scripts/generate_traffic.py -n 30 -w 10 --seed 12345 --seedw 12345

# Connect to a remote server
python scripts/generate_traffic.py --host 192.168.1.100 -p 2000
```

### Using as a Library

You can import individual modules in your own CARLA scripts:

```python
from src.core.connection import connect, configure_synchronous_mode
from src.traffic.manager import TrafficManagerSetup
from src.traffic.vehicles import VehicleSpawner

client = connect()
world = client.get_world()

tm = TrafficManagerSetup(client, seed=42)
configure_synchronous_mode(world, tm.tm)

spawner = VehicleSpawner(world, tm_port=tm.port)
vehicle_ids = spawner.spawn(client, num_vehicles=20)
```

---

## Development

### Running Tests

```bash
# Tests use mocks — no CARLA server required
python -m pytest tests/ -v
```

### Syntax Check

```bash
python -m py_compile scripts/generate_traffic.py
python -m py_compile src/core/connection.py
python -m py_compile src/traffic/manager.py
python -m py_compile src/traffic/vehicles.py
python -m py_compile src/walkers/spawner.py
python -m py_compile src/utils/blueprints.py
python -m py_compile src/utils/cleanup.py
```

---

## References

- [CARLA Simulator](https://github.com/carla-simulator/carla) — Source repository
- [CARLA Traffic Manager docs](https://carla.readthedocs.io/en/latest/adv_traffic_manager/) — Architecture and API reference
- [Traffic Manager tutorial](https://carla.readthedocs.io/en/latest/tuto_G_traffic_manager/) — Getting started guide
- [CARLA Python API reference](https://carla.readthedocs.io/en/latest/python_api/) — Full API documentation

---

## License

This project is licensed under the MIT License. See [LICENSE](LICENSE) for details.

The underlying CARLA Simulator is also MIT-licensed — see the [CARLA repository](https://github.com/carla-simulator/carla) for its license.
