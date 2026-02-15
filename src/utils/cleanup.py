"""
Graceful actor cleanup for vehicles and walkers.

Follows the required CARLA teardown order:
1. Restore world settings (disable synchronous mode).
2. Stop walker AI controllers.
3. Destroy controllers, then walkers, then vehicles.
"""

from __future__ import annotations

import logging
import time
from typing import List

import carla

logger = logging.getLogger(__name__)


def destroy_all_actors(
    client: carla.Client,
    world: carla.World,
    vehicle_ids: List[int],
    walker_all_ids: List[int],
    synchronous_master: bool = True,
) -> None:
    """Destroy all spawned traffic actors in the correct order.

    Walker AI controllers must be stopped *before* their parent walkers are
    destroyed. Synchronous mode must be disabled before cleanup to prevent
    deadlocks.

    Args:
        client: Connected CARLA client.
        world: The CARLA world instance.
        vehicle_ids: List of vehicle actor IDs.
        walker_all_ids: Interleaved controller/walker IDs
            ``[ctrl0, walker0, ctrl1, walker1, …]``.
        synchronous_master: Whether this script owns synchronous mode.
    """
    # 1. Restore async mode to avoid deadlocks during teardown
    if synchronous_master:
        from src.core.connection import restore_world_settings
        restore_world_settings(world)

    # 2. Destroy vehicles
    if vehicle_ids:
        logger.info("Destroying %d vehicles", len(vehicle_ids))
        client.apply_batch(
            [carla.command.DestroyActor(x) for x in vehicle_ids]
        )

    # 3. Stop walker controllers then destroy walkers + controllers
    if walker_all_ids:
        all_actors = world.get_actors(walker_all_ids)
        for i in range(0, len(walker_all_ids), 2):
            try:
                all_actors[i].stop()
            except Exception:
                pass  # controller may already be invalid

        logger.info("Destroying %d walkers/controllers", len(walker_all_ids))
        client.apply_batch(
            [carla.command.DestroyActor(x) for x in walker_all_ids]
        )

    time.sleep(0.5)
    logger.info("Cleanup complete")
