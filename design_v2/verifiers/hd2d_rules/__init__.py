"""Modular HD-2D Godot 4 audit rule suite for LUDUS-HARNESS v8.31."""
from __future__ import annotations

from typing import Callable, List

from . import (
    actors_and_animation,
    camera_and_cutaway,
    combat_and_commercial,
    context,
    materials_and_pbr,
    world_weather_and_safety,
)
from .actors_and_animation import run_actors_and_animation_rules
from .camera_and_cutaway import run_camera_and_cutaway_rules
from .combat_and_commercial import run_combat_and_commercial_rules
from .context import HD2DAuditContext, build_context
from .materials_and_pbr import run_materials_and_pbr_rules
from .world_weather_and_safety import run_world_weather_and_safety_rules

RULE_RUNNERS: List[Callable[[HD2DAuditContext], None]] = [
    run_materials_and_pbr_rules,
    run_camera_and_cutaway_rules,
    run_combat_and_commercial_rules,
    run_actors_and_animation_rules,
    run_world_weather_and_safety_rules,
]

__all__ = [
    "HD2DAuditContext",
    "RULE_RUNNERS",
    "actors_and_animation",
    "build_context",
    "camera_and_cutaway",
    "combat_and_commercial",
    "context",
    "materials_and_pbr",
    "run_actors_and_animation_rules",
    "run_camera_and_cutaway_rules",
    "run_combat_and_commercial_rules",
    "run_materials_and_pbr_rules",
    "run_world_weather_and_safety_rules",
    "world_weather_and_safety",
]
