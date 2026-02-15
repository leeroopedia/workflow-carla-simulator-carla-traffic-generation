"""
Manage the connection to a CARLA server and world settings.

Provides helpers to establish a client connection, switch the world into
synchronous mode (required for deterministic traffic), and restore the
original settings on shutdown.
"""

from __future__ import annotations

import logging
from typing import Optional

import carla

logger = logging.getLogger(__name__)


def connect(
    host: str = "127.0.0.1",
    port: int = 2000,
    timeout: float = 10.0,
) -> carla.Client:
    """Connect to a running CARLA server.

    Args:
        host: IP address of the CARLA server.
        port: TCP port of the CARLA server.
        timeout: Connection timeout in seconds.

    Returns:
        A connected ``carla.Client`` instance.
    """
    client = carla.Client(host, port)
    client.set_timeout(timeout)
    logger.info("Connected to CARLA server at %s:%d", host, port)
    return client


def configure_synchronous_mode(
    world: carla.World,
    traffic_manager: carla.TrafficManager,
    fixed_delta: float = 0.05,
    no_rendering: bool = False,
) -> bool:
    """Enable synchronous mode on both the world and Traffic Manager.

    Synchronous mode is essential for deterministic, reproducible traffic
    behaviour. Both the world *and* the Traffic Manager must agree on
    the mode for correct operation.

    Args:
        world: The CARLA world instance.
        traffic_manager: The Traffic Manager to synchronise.
        fixed_delta: Simulation time-step in seconds (default 0.05 → 20 FPS).
        no_rendering: If ``True``, disable server-side rendering for speed.

    Returns:
        ``True`` if this call became the synchronous master (i.e. the world
        was *not* already in synchronous mode), ``False`` otherwise.
    """
    settings = world.get_settings()
    synchronous_master = False

    traffic_manager.set_synchronous_mode(True)

    if not settings.synchronous_mode:
        synchronous_master = True
        settings.synchronous_mode = True
        settings.fixed_delta_seconds = fixed_delta
        logger.info(
            "Enabled synchronous mode (dt=%.3fs, master=True)", fixed_delta
        )
    else:
        logger.info("World already in synchronous mode (master=False)")

    if no_rendering:
        settings.no_rendering_mode = True
        logger.info("Rendering disabled")

    world.apply_settings(settings)
    return synchronous_master


def restore_world_settings(world: carla.World) -> None:
    """Restore the world to asynchronous mode with rendering enabled.

    Call this before destroying actors to avoid deadlocks in synchronous mode.

    Args:
        world: The CARLA world instance.
    """
    settings = world.get_settings()
    settings.synchronous_mode = False
    settings.no_rendering_mode = False
    settings.fixed_delta_seconds = None
    world.apply_settings(settings)
    logger.info("World settings restored (async mode, rendering on)")
