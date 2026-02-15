"""
Batch vehicle spawning using the CARLA command system.

Vehicles are spawned in a single ``apply_batch_sync`` RPC call for efficiency,
and each is immediately registered with the Traffic Manager for autopilot.
"""

from __future__ import annotations

import logging
from typing import List, Optional

import carla
from numpy import random as np_random

from src.utils.blueprints import get_actor_blueprints

logger = logging.getLogger(__name__)


class VehicleSpawner:
    """Spawn NPC vehicles in batch and register them with the Traffic Manager.

    Args:
        world: The CARLA world instance.
        tm_port: Traffic Manager port (vehicles are registered on spawn).
        filter_pattern: Blueprint wildcard filter (default ``"vehicle.*"``).
        generation: Vehicle generation filter (``"All"``, ``"2"``, ``"3"``).
        safe: If ``True``, only spawn car-type vehicles (no bikes/trikes).
    """

    def __init__(
        self,
        world: carla.World,
        tm_port: int = 8000,
        filter_pattern: str = "vehicle.*",
        generation: str = "All",
        safe: bool = False,
    ) -> None:
        self.world = world
        self.tm_port = tm_port

        self.blueprints = get_actor_blueprints(world, filter_pattern, generation)
        if not self.blueprints:
            raise ValueError(
                f"No vehicle blueprints matched filter='{filter_pattern}' "
                f"generation='{generation}'"
            )

        if safe:
            self.blueprints = [
                bp for bp in self.blueprints
                if bp.get_attribute("base_type") == "car"
            ]
            if not self.blueprints:
                raise ValueError("No 'car' blueprints available with safe=True")

        self.blueprints = sorted(self.blueprints, key=lambda bp: bp.id)
        logger.info(
            "VehicleSpawner ready (%d blueprints, safe=%s)",
            len(self.blueprints),
            safe,
        )

    def spawn(
        self,
        client: carla.Client,
        num_vehicles: int = 30,
        hero: bool = False,
        synchronous_master: bool = True,
    ) -> List[int]:
        """Spawn vehicles at random map spawn-points.

        Args:
            client: Connected CARLA client (for ``apply_batch_sync``).
            num_vehicles: Desired number of vehicles.
            hero: If ``True``, the first vehicle gets the ``hero`` role.
            synchronous_master: Whether to tick the simulation after the batch.

        Returns:
            List of successfully spawned vehicle actor IDs.
        """
        spawn_points = self.world.get_map().get_spawn_points()
        num_spawn = len(spawn_points)

        if num_vehicles > num_spawn:
            logger.warning(
                "Requested %d vehicles but only %d spawn points — clamping",
                num_vehicles,
                num_spawn,
            )
            num_vehicles = num_spawn

        np_random.shuffle(spawn_points)

        SpawnActor = carla.command.SpawnActor
        SetAutopilot = carla.command.SetAutopilot
        FutureActor = carla.command.FutureActor

        batch: list = []
        is_hero = hero

        for n, transform in enumerate(spawn_points[:num_vehicles]):
            bp = np_random.choice(self.blueprints)

            if bp.has_attribute("color"):
                color = np_random.choice(bp.get_attribute("color").recommended_values)
                bp.set_attribute("color", color)
            if bp.has_attribute("driver_id"):
                driver_id = np_random.choice(
                    bp.get_attribute("driver_id").recommended_values
                )
                bp.set_attribute("driver_id", driver_id)

            if is_hero:
                bp.set_attribute("role_name", "hero")
                is_hero = False
            else:
                bp.set_attribute("role_name", "autopilot")

            batch.append(
                SpawnActor(bp, transform).then(
                    SetAutopilot(FutureActor, True, self.tm_port)
                )
            )

        vehicle_ids: List[int] = []
        for response in client.apply_batch_sync(batch, synchronous_master):
            if response.error:
                logging.error(response.error)
            else:
                vehicle_ids.append(response.actor_id)

        logger.info(
            "Spawned %d / %d requested vehicles", len(vehicle_ids), num_vehicles
        )
        return vehicle_ids
