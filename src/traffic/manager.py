"""
Traffic Manager initialisation and behaviour configuration.

The Traffic Manager (TM) is CARLA's built-in module for controlling NPC
vehicles in autopilot mode. This module wraps the TM setup and exposes
the most commonly tweaked behaviour parameters.
"""

from __future__ import annotations

import logging
from typing import List, Optional

import carla

logger = logging.getLogger(__name__)


class TrafficManagerSetup:
    """Configure and expose a CARLA Traffic Manager instance.

    Args:
        client: Connected CARLA client.
        port: TCP port for TM communication.
        seed: Optional random seed for deterministic behaviour.
        hybrid: Enable hybrid physics mode (only simulate physics within a
            radius of the hero vehicle).
        hybrid_radius: Radius in metres for hybrid physics.
        respawn_dormant: Respawn dormant vehicles (useful in large maps).
        global_distance: Global minimum distance to leading vehicle in metres.
    """

    def __init__(
        self,
        client: carla.Client,
        port: int = 8000,
        seed: Optional[int] = None,
        hybrid: bool = False,
        hybrid_radius: float = 70.0,
        respawn_dormant: bool = False,
        global_distance: float = 2.5,
    ) -> None:
        self.tm = client.get_trafficmanager(port)
        self.tm.set_global_distance_to_leading_vehicle(global_distance)

        if respawn_dormant:
            self.tm.set_respawn_dormant_vehicles(True)
            logger.info("Dormant vehicle respawning enabled")

        if hybrid:
            self.tm.set_hybrid_physics_mode(True)
            self.tm.set_hybrid_physics_radius(hybrid_radius)
            logger.info(
                "Hybrid physics mode enabled (radius=%.1fm)", hybrid_radius
            )

        if seed is not None:
            self.tm.set_random_device_seed(seed)
            logger.info("TM random seed set to %d", seed)

        logger.info("Traffic Manager initialised on port %d", port)

    @property
    def port(self) -> int:
        """Return the port the Traffic Manager is listening on."""
        return self.tm.get_port()

    # ------------------------------------------------------------------
    # Behaviour tuning helpers
    # ------------------------------------------------------------------

    def set_global_speed_difference(self, percentage: float) -> None:
        """Set global speed difference relative to the speed limit.

        A positive value makes vehicles drive *slower* (e.g. 30 → 30 % below
        the limit). A negative value makes them drive *faster*.

        Args:
            percentage: Speed difference in percent (-100 to 100).
        """
        self.tm.global_percentage_speed_difference(percentage)
        logger.info("Global speed difference set to %.1f%%", percentage)

    def enable_vehicle_lights(
        self,
        world: carla.World,
        vehicle_ids: List[int],
    ) -> None:
        """Enable automatic headlight / indicator management for vehicles.

        Args:
            world: The CARLA world instance.
            vehicle_ids: List of vehicle actor IDs.
        """
        actors = world.get_actors(vehicle_ids)
        for actor in actors:
            self.tm.update_vehicle_lights(actor, True)
        logger.info("Automatic vehicle lights enabled for %d vehicles", len(vehicle_ids))

    def configure_behavior(
        self,
        speed_difference: float = 30.0,
        ignore_lights_pct: float = 0.0,
        ignore_signs_pct: float = 0.0,
        vehicle_ids: Optional[List[int]] = None,
        world: Optional[carla.World] = None,
    ) -> None:
        """Apply a set of common behaviour tweaks.

        When *vehicle_ids* is provided, the per-vehicle overrides are applied
        instead of global ones.

        Args:
            speed_difference: Speed difference percentage (global).
            ignore_lights_pct: Percentage chance to ignore traffic lights.
            ignore_signs_pct: Percentage chance to ignore stop signs.
            vehicle_ids: Optional list of actor IDs for per-vehicle overrides.
            world: Required when *vehicle_ids* is provided.
        """
        self.set_global_speed_difference(speed_difference)

        if vehicle_ids and world:
            actors = world.get_actors(vehicle_ids)
            for actor in actors:
                self.tm.ignore_lights_percentage(actor, ignore_lights_pct)
                self.tm.ignore_signs_percentage(actor, ignore_signs_pct)
            logger.info(
                "Per-vehicle overrides applied to %d vehicles", len(vehicle_ids)
            )
