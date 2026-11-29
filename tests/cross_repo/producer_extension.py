"""Test-only registry extension executed exclusively by the selected producer Python."""

import sys
from pathlib import Path

# The driver lives in the consumer checkout. Import the producer selected by cwd.
sys.path.insert(0, str(Path.cwd()))

from viz_virtualserver.canvas.design import AlgorithmCapabilities, DesignResult, VectorPath
from viz_virtualserver.canvas.logical_layers import PathGeometry, SemanticPath
from viz_virtualserver.cli import domain_bundle


class ContractProbe:
    name = "contract-probe"
    capabilities = AlgorithmCapabilities(supports_shared_composition=True)

    def generate(self, *, canvas, domains, design_pass, context):
        paths = []
        for domain in domains:
            cx = sum(p[0] for p in domain.vertices) / len(domain.vertices)
            cy = sum(p[1] for p in domain.vertices) / len(domain.vertices)
            points = ((cx - 1, cy), (cx + 1, cy))
            if design_pass.coordinate_frame == "composition":
                points = tuple(context.composition_transforms[domain.id].apply(p) for p in points)
            semantic = SemanticPath(
                "probe:" + domain.id,
                domain.id,
                PathGeometry(points, False, design_pass.coordinate_frame),
                "contract-probe",
                {"probe_revision": 1},
            )
            paths.append(
                VectorPath(
                    points,
                    False,
                    "probe",
                    domain.id,
                    design_pass.coordinate_frame,
                    semantic_path=semantic,
                )
            )
        return DesignResult(tuple(paths), (), design_pass.id)


if __name__ == "__main__":
    domain_bundle.ALGORITHMS[ContractProbe.name] = ContractProbe()
    raise SystemExit(domain_bundle.main())
