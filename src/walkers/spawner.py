"""
Pedestrian (walker) spawning with AI controllers.

Walkers are placed at random locations on the navigation mesh and paired with
``controller.ai.walker`` actors that direct them to walk between random
destinations using Recast/Detour pathfinding.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import List, Optional

import carla
from numpy import random as np_random

from src.utils.blueprints import get_actor_blueprints

logger = logging.getLogger(__name__)


@dataclass
class WalkerGroup:
    """Tracks spawned walkers and their associated AI controllers.

    Attributes:
        walker_ids: Actor IDs of spawned walkers.
        controller_ids: Actor IDs of associated AI controllers.
        all_ids: Interleaved list ``[controller0, walker0, controller1, walker1, …]``.
        speeds: Walking / running speed for each walker.
    """
    walker_ids: List[int] = field(default_factory=list)
    controller_ids: List[int] = field(default_factory=list)
    all_ids: List[int] = field(default_factory=list)
    speeds: List[float] = field(default_factory=list)


class WalkerSpawner:
    """Spawn pedestrian walkers with AI controllers.

    Args:
        world: The CARLA world instance.
        filter_pattern: Blueprint wildcard filter for walker types.
        generation: Walker generation filter.
        pct_running: Fraction of walkers that run instead of walk (0.0–1.0).
        pct_crossing: Fraction of walkers allowed to cross roads (0.0–1.0).
        seed: Optional seed for deterministic pedestrian placement.
    """

    def __init__(
        self,
        world: carla.World,
        filter_pattern: str = "walker.pedestrian.*",
        generation: str = "All",
        pct_running: float = 0.0,
        pct_crossing: float = 0.0,
        seed: Optional[int] = None,
    ) -> None:
        self.world = world
        self.pct_running = pct_running
        self.pct_crossing = pct_crossing

        self.blueprints = get_actor_blueprints(world, filter_pattern, generation)
        if not self.blueprints:
            raise ValueError(
                f"No walker blueprints matched filter='{filter_pattern}' "
                f"generation='{generation}'"
            )

        if seed is not None and seed != 0:
            world.set_pedestrians_seed(seed)
            np_random.seed(seed)
            logger.info("Walker seed set to %d", seed)

        logger.info(
            "WalkerSpawner ready (%d blueprints, running=%.0f%%, crossing=%.0f%%)",
            len(self.blueprints),
            pct_running * 100,
            pct_crossing * 100,
        )

    def spawn(
        self,
        client: carla.Client,
        num_walkers: int = 10,
        synchronous_master: bool = True,
    ) -> WalkerGroup:
        """Spawn walkers and their AI controllers.

        The method follows the official CARLA pattern:

        1. Generate random navigation-mesh locations.
        2. Batch-spawn walker actors.
        3. Batch-spawn paired ``controller.ai.walker`` actors.
        4. Tick the world so transforms are available.
        5. Start controllers and send them to random destinations.

        Args:
            client: Connected CARLA client.
            num_walkers: Desired number of pedestrians.
            synchronous_master: Whether to tick after spawning.

        Returns:
            A :class:`WalkerGroup` with all tracking information.
        """
        group = WalkerGroup()

        # --- 1. Collect random spawn locations on the navigation mesh --------
        spawn_points: List[carla.Transform] = []
        for _ in range(num_walkers):
            loc = self.world.get_random_location_from_navigation()
            if loc is not None:
                tp = carla.Transform()
                tp.location = loc
                tp.location.z += 2  # offset to avoid collision on spawn
                spawn_points.append(tp)

        if not spawn_points:
            logger.warning("Could not find any valid walker spawn locations")
            return group

        # --- 2. Batch-spawn walker actors ------------------------------------
        SpawnActor = carla.command.SpawnActor
        batch: list = []
        walker_speeds: List[float] = []

        for sp in spawn_points:
            bp = np_random.choice(self.blueprints)
            if bp.has_attribute("is_invincible"):
                bp.set_attribute("is_invincible", "false")

            if bp.has_attribute("speed"):
                recommended = bp.get_attribute("speed").recommended_values
                if np_random.random() > self.pct_running:
                    walker_speeds.append(float(recommended[1]))  # walk
                else:
                    walker_speeds.append(float(recommended[2]))  # run
            else:
                walker_speeds.append(0.0)

            batch.append(SpawnActor(bp, sp))

        results = client.apply_batch_sync(batch, True)
        kept_speeds: List[float] = []
        walkers_info: list = []  # list of dicts {id, con}

        for i, res in enumerate(results):
            if res.error:
                logging.error(res.error)
            else:
                walkers_info.append({"id": res.actor_id})
                kept_speeds.append(walker_speeds[i])

        group.speeds = kept_speeds

        # --- 3. Batch-spawn AI controllers -----------------------------------
        controller_bp = self.world.get_blueprint_library().find(
            "controller.ai.walker"
        )
        batch = []
        for info in walkers_info:
            batch.append(SpawnActor(controller_bp, carla.Transform(), info["id"]))

        results = client.apply_batch_sync(batch, True)
        for i, res in enumerate(results):
            if res.error:
                logging.error(res.error)
            else:
                walkers_info[i]["con"] = res.actor_id

        # Build interleaved ID list: [controller, walker, controller, walker, …]
        for info in walkers_info:
            group.controller_ids.append(info.get("con", 0))
            group.walker_ids.append(info["id"])
            group.all_ids.append(info.get("con", 0))
            group.all_ids.append(info["id"])

        # --- 4. Tick so the server sends back walker transforms --------------
        if synchronous_master:
            self.world.tick()
        else:
            self.world.wait_for_tick()

        # --- 5. Start controllers and assign random destinations -------------
        self.world.set_pedestrians_cross_factor(self.pct_crossing)
        all_actors = self.world.get_actors(group.all_ids)

        for i in range(0, len(group.all_ids), 2):
            all_actors[i].start()
            all_actors[i].go_to_location(
                self.world.get_random_location_from_navigation()
            )
            all_actors[i].set_max_speed(group.speeds[i // 2])

        logger.info(
            "Spawned %d walkers with AI controllers", len(group.walker_ids)
        )
        return group
