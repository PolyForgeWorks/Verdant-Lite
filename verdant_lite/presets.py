# SPDX-License-Identifier: GPL-3.0-or-later

"""2 Free AgX-Calibrated Botanical Species for Verdant Lite (Blender 4.2 - 5.3+)."""

SPECIES_PRESETS = {
    "ENGLISH_IVY": {
        "label": "Classic English Ivy",
        "category": "Climbing Vines",
        "description": "Dense climbing evergreen ivy with sculpted 3-lobe leaves hugging any surface",
        "leaf_shape": "IVY",
        "vine_count": 5,
        "steps": 48,
        "step_size": 0.044,
        "adhesion": 0.88,
        "upward_bias": 0.50,
        "gravity": 0.06,
        "branch_prob": 0.12,
        "stem_radius": 0.010,
        "leaf_density": 0.046,
        "leaf_scale": 0.088,
        "stem_color": (0.11, 0.075, 0.042, 1.0),
        "leaf_color_a": (0.018, 0.135, 0.018, 1.0),
        "leaf_color_b": (0.075, 0.275, 0.028, 1.0),
        "core_color": (0.010, 0.065, 0.010, 1.0),
        "emission": 0.0,
        "roughness": 0.28,
        "subsurface": 0.18,
        "detach_prob": 0.0,
        "wind_speed": 0.55,
    },
    "VELVET_MOSS": {
        "label": "Velvet Forest Moss",
        "category": "Surface Moss",
        "description": "Lush organic moss colonies clinging to upward crevices and stone",
        "leaf_shape": "MOSS",
        "vine_count": 9,
        "steps": 28,
        "step_size": 0.036,
        "adhesion": 0.96,
        "upward_bias": 0.18,
        "gravity": 0.02,
        "branch_prob": 0.20,
        "stem_radius": 0.004,
        "leaf_density": 0.026,
        "leaf_scale": 0.072,
        "stem_color": (0.04, 0.08, 0.02, 1.0),
        "leaf_color_a": (0.035, 0.16, 0.015, 1.0),
        "leaf_color_b": (0.14, 0.30, 0.028, 1.0),
        "core_color": (0.015, 0.07, 0.008, 1.0),
        "emission": 0.0,
        "roughness": 0.78,
        "subsurface": 0.12,
        "detach_prob": 0.0,
        "wind_speed": 0.18,
    },
}

SPECIES_ITEMS = [
    (k, f"{v['label']} ({v['category']})", v["description"])
    for k, v in SPECIES_PRESETS.items()
]
