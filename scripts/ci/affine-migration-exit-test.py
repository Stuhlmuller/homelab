#!/usr/bin/env python3
"""Exercise the AFFiNE init-only preload with a CLI that retains open handles."""
import os
from pathlib import Path
import subprocess
import tempfile


APP = Path(__file__).resolve().parents[2] / "clusters/homelab/apps/affine"
CONFIG = "migration-exit.cjs"


def main():
    preload = subprocess.check_output(["yq", "-er", f'.data."{CONFIG}"', str(APP / "configmap.yaml")], text=True)
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        (root / CONFIG).write_text(preload)
        cli = root / "dist/main.js"
        cli.parent.mkdir()
        env = {**os.environ, "SERVER_FLAVOR": "script", "NODE_OPTIONS": f"--require={root / CONFIG}"}

        def run(source, command="run"):
            cli.write_text(source)
            return subprocess.run(["node", str(cli.relative_to(root)), command], cwd=root, env=env,
                                  capture_output=True, text=True, timeout=6)

        failed = run("process.exitCode = 1; setInterval(() => {}, 60000)")
        assert failed.returncode == 1, failed
        healthy = run("setTimeout(() => console.log('finished'), 1600)")
        assert healthy.returncode == 0 and healthy.stdout.strip() == "finished", healthy
        other = run("process.exitCode = 1; setTimeout(() => console.log('finished'), 1600)", command="other")
        assert other.returncode == 1 and other.stdout.strip() == "finished", other


if __name__ == "__main__":
    main()
