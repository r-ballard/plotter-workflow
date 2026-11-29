"""Run the real producer in its own environment, never import its implementation."""

import copy
import hashlib
import json
import os
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path

from imposition.artwork_export import write_layout_export
from imposition.artwork_layout import resolve_booklet_spread
from imposition.artwork_return import prepare_layout_assets
from imposition.jcard_artwork import resolve_jcard_layout
from imposition.jcard_config import load_jcard_config

from scripts import booklet_impose as booklet

ROOT = Path(__file__).resolve().parents[2]
RECIPES = json.loads((ROOT / "tests/fixtures/cross-repo/recipes.json").read_text())
GENERATORS = tuple(RECIPES)


def dump(path, payload):
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return path


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def semantic(path):
    return [
        {k: v for k, v in node.attrib.items() if k.startswith("data-viz-")}
        for node in ET.parse(path).iter()
        if node.get("data-viz-path-id")
    ]


def spread():
    return resolve_booklet_spread(sheet_size="letter", pages=(8, 1), margin_mm=3, gutter_mm=2)


def jcard(root, recipe):
    dump(root / "recipe.json", recipe)
    return load_jcard_config(
        {
            "schema_version": 1,
            "sheet": "a3",
            "faces": "front",
            "front_artwork": {"template": "recipe.json", "mode": "independent"},
        },
        base_dir=root,
    )


def impose_booklet(assets, output):
    # Repeating two returned surfaces is an explicit caller mapping, not inferred pagination.
    paths = sorted((assets / "surfaces").glob("*.svg"))
    mapping = dump(
        output.parent / (output.stem + "-pages.json"),
        {
            "schema_version": 1,
            "pages": [{"page": i + 1, "source": str(paths[i % len(paths)])} for i in range(8)],
        },
    )
    entries = booklet.load_manifest(
        output.parent, mapping, default_fit="contain", default_margin_mm=0, default_gutter_mm=0
    )
    booklet.render_booklet(
        entries,
        output,
        sheet_name="letter",
        quantization_mm=0.01,
        write_guides=True,
        overwrite=False,
    )
    return output


class Producer:
    def __init__(self, root, python, workspace):
        self.root, self.python, self.workspace = root, python, workspace
        self.calls = 0
        self.cache = {}

    def run(self, arguments, *, success=True):
        self.calls += 1
        env = dict(os.environ)
        # A parent application's import path must not shadow the selected checkout.
        env["PYTHONPATH"] = str(self.root)
        result = subprocess.run(
            [str(self.python), *map(str, arguments)],
            cwd=self.root,
            env=env,
            capture_output=True,
            text=True,
            timeout=120,
        )
        if success:
            assert result.returncode == 0, result.stdout + result.stderr
        else:
            assert result.returncode != 0, result.stdout + result.stderr
        return result

    def generate(self, job, output, *, success=True, driver=None):
        return self.run(
            [
                *([str(driver)] if driver else ["-m", "viz_virtualserver.cli.domain_bundle"]),
                job,
                "--output-dir",
                output,
            ],
            success=success,
        )

    def case(self, generator, mode):
        key = generator, mode
        if key in self.cache:
            return self.cache[key]
        root = self.workspace / (generator + "-" + mode)
        root.mkdir()
        recipe = copy.deepcopy(RECIPES[generator])
        config = jcard(root, recipe) if mode == "independent" else None
        layout = resolve_jcard_layout(config, "front") if config else spread()
        export = write_layout_export(layout, recipe, root / "export")
        bundle = root / "producer"
        self.generate(export / "artwork-job.json", bundle)
        assets = prepare_layout_assets(
            producer_bundle=bundle,
            handoff=export / "layout-handoff.json",
            output_dir=root / "assets",
        )
        self.cache[key] = root, layout, export, bundle, assets, config
        return self.cache[key]
