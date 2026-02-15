"""Unit tests for the blueprint filtering utility.

These tests use lightweight mocks so they can run without a CARLA server.
"""

from __future__ import annotations

import unittest
from unittest.mock import MagicMock, patch

from src.utils.blueprints import get_actor_blueprints


class _FakeBlueprint:
    """Minimal stand-in for carla.ActorBlueprint."""

    def __init__(self, bp_id: str, generation: int = 2) -> None:
        self.id = bp_id
        self._generation = generation

    def get_attribute(self, key: str):
        if key == "generation":
            return self._generation
        raise KeyError(key)


class TestGetActorBlueprints(unittest.TestCase):
    def _make_world(self, blueprints):
        world = MagicMock()
        lib = MagicMock()
        lib.filter.return_value = blueprints
        world.get_blueprint_library.return_value = lib
        return world

    def test_all_generation_returns_everything(self):
        bps = [_FakeBlueprint("vehicle.audi.a2"), _FakeBlueprint("vehicle.tesla.model3")]
        world = self._make_world(bps)
        result = get_actor_blueprints(world, "vehicle.*", "All")
        self.assertEqual(len(result), 2)

    def test_filter_by_generation(self):
        bps = [
            _FakeBlueprint("vehicle.audi.a2", generation=2),
            _FakeBlueprint("vehicle.tesla.model3", generation=3),
            _FakeBlueprint("vehicle.bmw.grandtourer", generation=2),
        ]
        world = self._make_world(bps)
        result = get_actor_blueprints(world, "vehicle.*", "2")
        self.assertEqual(len(result), 2)
        for bp in result:
            self.assertEqual(bp._generation, 2)

    def test_invalid_generation_returns_empty(self):
        bps = [_FakeBlueprint("vehicle.audi.a2")]
        world = self._make_world(bps)
        result = get_actor_blueprints(world, "vehicle.*", "99")
        self.assertEqual(result, [])

    def test_single_result_ignores_generation(self):
        bps = [_FakeBlueprint("vehicle.audi.a2", generation=2)]
        world = self._make_world(bps)
        result = get_actor_blueprints(world, "vehicle.audi.a2", "3")
        self.assertEqual(len(result), 1)


if __name__ == "__main__":
    unittest.main()
