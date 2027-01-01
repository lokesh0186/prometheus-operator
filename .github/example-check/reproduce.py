"""Compare the generated admission webhook endpoint to its declared listener."""
import json
import shutil
import sys
import tempfile
from pathlib import Path

import _jsonnet
import yaml


def render(root):
    return json.loads(_jsonnet.evaluate_file(
        str(root / "scripts/generate/admission-webhook.jsonnet"),
        jpathdir=[str(root / "jsonnet")],
    ))


def check(objects):
    endpoint = objects["service-monitor.yaml"]["spec"]["endpoints"][0]
    service = objects["service.yaml"]["spec"]
    pod = objects["deployment.yaml"]["spec"]["template"]["spec"]["containers"][0]
    svc_port, = [p for p in service["ports"] if p["name"] == endpoint["port"]]
    target, = [p for p in pod["ports"] if p["name"] == svc_port["targetPort"]]
    assert "--web.enable-tls=true" in pod["args"]
    scheme = endpoint.get("scheme", "http")
    print(f"port={endpoint['port']} -> {svc_port['port']} -> {target['containerPort']}, "
          f"TLS enabled, effective scrape scheme={scheme}")
    return scheme == "https"


def main():
    repo = Path(sys.argv[1]).resolve()
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        src = Path("jsonnet/prometheus-operator/admission-webhook.libsonnet")
        for path in [src, Path("VERSION"), Path("scripts/generate/config.jsonnet"),
                     Path("scripts/generate/admission-webhook.jsonnet")]:
            (root / path).parent.mkdir(exist_ok=True, parents=True)
            shutil.copyfile(repo / path, root / path)
        original = render(root)
        for name in ("service-monitor.yaml", "service.yaml", "deployment.yaml"):
            assert original[name] == yaml.safe_load((repo / "example/admission-webhook" / name).read_text()), name
        print("Generated objects match the three checked-in examples.")
        if check(original):
            return
        source = (root / src).read_text()
        line = "          port: 'https',"
        assert source.count(line) == 1
        (root / src).write_text(source.replace(line, line + "\n          scheme: 'https',"))
        changed = render(root)
        print("After adding the explicit scheme to a temporary copy:")
        assert check(changed)
        original["service-monitor.yaml"]["spec"]["endpoints"][0]["scheme"] = "https"
        assert original == changed, "additional generated changes"


if __name__ == "__main__":
    main()
