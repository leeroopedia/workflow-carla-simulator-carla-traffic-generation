"""
Blueprint library filtering helpers.

Provides a single function that mirrors the pattern used in CARLA's own
``generate_traffic.py`` example for selecting actor blueprints by wildcard
and generation number.
"""

from __future__ import annotations

import logging
from typing import List

import carla

logger = logging.getLogger(__name__)


def get_actor_blueprints(
    world: carla.World,
    filter_pattern: str,
    generation: str = "All",
) -> List[carla.ActorBlueprint]:
    """Filter blueprints from the world's blueprint library.

    Args:
        world: The CARLA world instance.
        filter_pattern: Wildcard pattern such as ``"vehicle.*"`` or
            ``"walker.pedestrian.*"``.
        generation: ``"All"`` to return everything, or ``"1"``, ``"2"``, ``"3"``
            to restrict to a specific generation.

    Returns:
        A list of matching ``carla.ActorBlueprint`` objects.
    """
    bps = world.get_blueprint_library().filter(filter_pattern)

    if generation.lower() == "all":
        return list(bps)

    if len(bps) == 1:
        return list(bps)

    try:
        gen_int = int(generation)
        if gen_int in (1, 2, 3):
            filtered = [
                bp
                for bp in bps
                if int(bp.get_attribute("generation")) == gen_int
            ]
            return filtered
        else:
            logger.warning("Invalid generation '%s'; returning empty list", generation)
            return []
    except (ValueError, TypeError):
        logger.warning("Invalid generation '%s'; returning empty list", generation)
        return []
