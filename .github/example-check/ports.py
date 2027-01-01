"""Run the two example paths with and without the Services' version labels."""
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import yaml


def main():
    repo = Path(sys.argv[1]).resolve()
    revision = subprocess.check_output(["git", "-C", str(repo), "rev-parse", "HEAD"], text=True).strip()
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        shutil.copyfile(Path(__file__).with_name("contract.yaml"), root / "contract.yaml")
        base = root / "examples"
        base.mkdir()
        for component in ["admission-webhook", "rbac/prometheus-operator"]:
            for file in (repo / "example" / component).glob("*.yaml"):
                obj = yaml.safe_load(file.read_text())
                if obj["kind"] in {"Service", "Deployment", "ServiceMonitor"}:
                    shutil.copyfile(file, base / file.name)
        assert len(list(base.glob("*.yaml"))) == 6
        for case in ("original", "no-version"):
            if case == "no-version":
                for file in base.glob("*service.yaml"):
                    obj = yaml.safe_load(file.read_text())
                    del obj["metadata"]["labels"]["app.kubernetes.io/version"]
                    file.write_text(yaml.safe_dump(obj))
            print(revision, case, flush=True)
            run = subprocess.run([
                "iac-guard", "verify", "--contract", "contract.yaml", "--project-root", ".",
                "--contract-root", "examples", "--default-namespace", "default",
                "--source-commit", revision, "--contract-provenance", "RESEARCH_HYPOTHESIS",
                "--format", "console",
            ], cwd=root, check=False)
            if run.returncode:
                sys.exit(run.returncode)


if __name__ == "__main__":
    main()
