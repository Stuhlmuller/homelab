#!/usr/bin/env python3
"""Evaluate the real Application module's computed paths without providers/state."""
import json
from pathlib import Path
import re
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
MODULE = ROOT / "IaC/terragrunt-catalog/modules/argocd-application-kubernetes"
BASE = ["metadata.annotations", "metadata.labels", "spec.destination.name"]


def main():
    source = (MODULE / "main.tf").read_text()
    # Keep the actual HCL expression and locals; no copied Python implementation.
    locals_blocks = re.findall(r"(?ms)^locals \{.*?^\}", source)
    fields = re.findall(r"(?m)^  computed_fields\s*= (.+)$", source)
    variables = (MODULE / "variables.tf").read_text()
    assert len(locals_blocks) == len(fields) == 1
    cases = [
        ({}, []),
        ({"sources": []}, []),
        ({"sources": [{"chart": "chart"}]}, []),
        ({"sources": [{"chart": "chart"}, {"ref": "values"}]}, [0, 1]),
        ({"sources": [{"directory": {}, "path": "."}, {"ref": "values", "path": None}]}, [0, 1]),
        ({"sources": [{"chart": "chart", "path": "explicit"}, {"path": "explicit"}]}, []),
        ({"sources": [{"path": "."}, {"path": None}]}, []),
        ({"sources": [{"directory": {}, "path": "explicit"}, {"chart": "chart", "path": "."},
                      {"ref": "values"}]}, [1, 2]),
        # Default mode leaves Helm parameters out so controller-owned runtime
        # overrides remain absent from the provider's desired apply payload.
        ({"source": {"helm": {}}}, []),
    ]
    with tempfile.TemporaryDirectory(prefix="argocd-computed-fields-") as directory:
        scratch = Path(directory)
        fixture = scratch / "fixture"
        fixture.mkdir()
        (fixture / "main.tf").write_text(
            variables + "\n" + locals_blocks[0] + "\n"
            + f'output "computed_fields" {{ value = {fields[0]} }}\n'
        )
        # Separate module instances preserve each case's manifest input while
        # sharing one provider-free OpenTofu evaluation.
        modules = {
            f"case_{index}": {"source": "./fixture", "manifest": {
                "apiVersion": "argoproj.io/v1alpha1", "kind": "Application", "spec": spec,
            }}
            for index, (spec, _) in enumerate(cases)
        }
        (scratch / "main.tf.json").write_text(json.dumps({"module": modules}))
        subprocess.run(["tofu", "init", "-backend=false", "-input=false", "-no-color"], cwd=scratch,
                       capture_output=True, timeout=30, check=True)
        outputs = ", ".join(f"module.{name}.computed_fields" for name in modules)
        result = subprocess.run(["tofu", "console", "-no-color"], cwd=scratch,
                                input=f"jsonencode([{outputs}])\n", text=True,
                                capture_output=True, timeout=30, check=True)
        # Console can emit a diagnostic yet exit zero: require actual JSON.
        assert not result.stderr.strip(), result.stderr
        actual = json.loads(json.loads(result.stdout))
        for (spec, indices), computed in zip(cases, actual, strict=True):
            expected = BASE + [f"spec.sources[{index}].path" for index in indices]
            assert computed == expected, (spec, computed, expected)
    print(f"Application computed fields: {len(cases)} native HCL cases passed")


if __name__ == "__main__":
    main()
