"""Source-unit CA controls and the user-supplied nominal Micron inventory."""

import copy

from ..artwork_layout import bounds

LAYERS = ("ca-controls", "ca-fill", "ca-branches")
INVENTORY = tuple(
    {
        "model": model,
        "nominal_width_mm": width,
        "measured_width_mm": None,
        "source": "user inventory, November 28 2026",
    }
    for model, width in (
        ("003", 0.15),
        ("005", 0.20),
        ("01", 0.25),
        ("02", 0.30),
        ("03", 0.35),
        ("05", 0.45),
        ("08", 0.50),
        ("10", 0.60),
        ("12", 0.70),
        ("PN", None),
    )
)
SELECTED = ("003", "02", "08", "12")


def pen_plan(documented_profile):
    force = copy.deepcopy(documented_profile["pen_force"])
    pens = {p["model"]: p for p in INVENTORY}
    return {
        "schema_version": 3,
        "policy": "explicit",
        "pen_force": force,
        "slots": [
            {
                "slot": i,
                "tool": "Sakura Pigma Micron " + model,
                "label": f"{model}: nominal {pens[model]['nominal_width_mm']} mm; not measured",
            }
            for i, model in enumerate(SELECTED, 1)
        ],
        "passes": [
            {"id": "pen-" + model, "assignments": [{"layer_ids": list(LAYERS), "physical_slot": i}]}
            for i, model in enumerate(SELECTED, 1)
        ],
        "repeated_layers": list(LAYERS),
        "notes": "Separate paper for EACH pass; never overprint pen comparisons. "
        "Force copied from documented 65 gf example; AUTO/setup unconfirmed.",
    }


def calibration_recipe(layout):
    if len(layout.panels) != 8:
        raise ValueError("CA calibration requires eight native control panels")
    passes, controls = [], []
    names = (
        "scale-orientation",
        "cell-ladder",
        "hatch-ladder",
        "outline-hole",
        "filled-hole",
        "causal-branches",
        "stochastic",
        "blank-delta",
    )
    for index, (panel, name) in enumerate(zip(layout.panels, names, strict=True)):
        x0, y0, x1, y1 = bounds(panel.canvas_polygon)
        unit = min(12.0, (x1 - x0) / 12, (y1 - y0) / 12)
        parameters = {
            "rows": 7,
            "columns": 7,
            "cell_size": unit,
            "generations": 0,
            "rule": {"family": "growth", "table": {}},
            "outlines": "regions",
            "outline_layer_id": LAYERS[0],
            "connection_layer_id": LAYERS[2],
        }
        control = {
            "id": name,
            "source_surface": panel.panel_id,
            "generation": 0,
            "canvas_units": [x1 - x0, y1 - y0],
            "cell_sizes_units": [unit],
            "hatch_spacings_units": [],
            "requested_clearance_units": 0.0,
        }
        variants = []
        if index == 0:
            cells = (
                [[1, c, 1] for c in range(1, 5)]
                + [[r, 1, 1] for r in range(2, 6)]
                + [[3, c, 1] for c in (2, 3)]
            )
            parameters["initial"] = {"mode": "explicit", "cells": cells}
            left = (x0 + x1) / 2 + (1 - 3.5) * unit
            top = (y0 + y1) / 2 + (1 - 3.5) * unit
            control["reference_points_units"] = [[left, top], [left + 4 * unit, top]]
            control["reference_length_units"] = 4 * unit
            control["orientation"] = "upright asymmetric F in source SVG +x/right, +y/down"
        elif index == 1:
            control["cell_sizes_units"] = [unit * v for v in (0.5, 1.0, 2.0)]
            variants = [
                {**parameters, "rows": 3, "columns": 3, "cell_size": s}
                for s in control["cell_sizes_units"]
            ]
        elif index == 2:
            spacing = [unit * v for v in (0.1, 0.2, 0.4)]
            parameters.update(
                states=4,
                rows=9,
                columns=3,
                outlines="none",
                initial={
                    "mode": "explicit",
                    "cells": [[r, 1, s] for r, s in ((1, 1), (4, 2), (7, 3))],
                },
                state_styles={
                    str(i): {
                        "outline": False,
                        "fill": {
                            "effect": "parallel-hatch",
                            "parameters": {"spacing": d, "angle": 0.0},
                            "layer_id": LAYERS[1],
                        },
                    }
                    for i, d in enumerate(spacing, 1)
                },
            )
            control["hatch_spacings_units"] = spacing
        elif index in (3, 4):
            parameters.update(
                rows=5,
                columns=5,
                initial={
                    "mode": "explicit",
                    "cells": [
                        [r, c, 1] for r in range(1, 4) for c in range(1, 4) if (r, c) != (2, 2)
                    ],
                },
            )
            control["hole_size_units"] = unit
            if index == 4:
                distance = unit * 0.08
                parameters["fill"] = {
                    "effect": "parallel-hatch",
                    "parameters": {"spacing": unit * 0.2},
                    "layer_id": LAYERS[1],
                    "pen_width": 0.0,
                    "clearance": distance,
                }
                control.update(
                    hatch_spacings_units=[unit * 0.2], requested_clearance_units=distance
                )
        elif index == 5:
            parameters.update(
                rows=9,
                columns=9,
                generations=2,
                connections=True,
                rule={"family": "growth", "table": {"1": 1}, "firing": "one"},
            )
            control["generation"] = 2
        elif index == 6:
            parameters.update(
                rows=9,
                columns=9,
                generations=2,
                initial={"mode": "random", "density": 0.35},
                rule={
                    "family": "probabilistic",
                    "birth_probabilities": [0.15] * 9,
                    "survival_probabilities": [0.7] * 9,
                },
            )
            control["generation"] = 2
        else:
            parameters.update(generations=1, mode="delta")
            control.update(generation=1, empty_delta=True)
        for n, values in enumerate(variants or [parameters], 1):
            passes.append(
                {
                    "id": f"{name}-{n}",
                    "algorithm": "cellular-automata",
                    "target_domain_ids": [panel.panel_id],
                    "parameters": values,
                    "logical_layers": [{"id": v, "label": v} for v in LAYERS],
                }
            )
        controls.append(control)
    return {"schema_version": 1, "seed": 23, "domains": [], "passes": passes}, controls
