"""Check the source archive Hermes installs. Read a git archive tar stream on stdin."""
import ast
import json
import sys
import tarfile
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
RUNTIME = {"__init__.py", "settings.py", "cli.py", "delivery.py", "relay.py", "store.py", "webpush.py",
           "dashboard/plugin_api.py", "dashboard/manifest.json", "plugin.yaml", "LICENSE"}
HERMES = {"hermes_constants", "hermes_cli.config", "hermes_cli.config_effective"}


def check_imports(name: str, source: bytes) -> None:
    for node in ast.walk(ast.parse(source, filename=name)):
        if isinstance(node, ast.ImportFrom) and not node.level:
            imports = [node.module]
        elif isinstance(node, ast.Import):
            imports = [alias.name for alias in node.names]
        else:
            continue
        for module in imports:
            package = module.partition(".")[0]
            if package in sys.stdlib_module_names or package in {"cryptography", "fastapi"} or module in HERMES:
                continue
            raise SystemExit(f"{name} imports an unexpected dependency {module}")


def check_archive() -> None:
    files = {}
    with tarfile.open(fileobj=sys.stdin.buffer, mode="r|") as archive:
        for entry in archive:
            if entry.isdir():
                continue
            name = entry.name
            path = Path(name)
            if not entry.isfile() or path.is_absolute() or ".." in path.parts:
                raise SystemExit(f"Unexpected archive member {name}")
            if path.suffix in {".pyc", ".pyo"} or ".venv" in path.parts or path.name.startswith((".env", "._")):
                raise SystemExit(f"Local file in package {name}")
            if name not in RUNTIME:
                if (path.suffix == ".py" and path.parts[0] != "tests") or name in {"requirements.txt", "setup.py", "pyproject.toml"}:
                    raise SystemExit(f"Review new runtime file {name}")
                continue
            data = archive.extractfile(entry).read()
            if name in files or not data or data != (ROOT / name).read_bytes():
                raise SystemExit(f"Duplicate, empty or changed archive member {name}")
            if name.endswith(".py"):
                check_imports(name, data)
            files[name] = data
    missing = RUNTIME - files.keys()
    if missing:
        raise SystemExit(f"Missing from package {sorted(missing)}")
    manifest = yaml.safe_load(files["plugin.yaml"])
    dashboard = json.loads(files["dashboard/manifest.json"])
    if any(key in manifest for key in ("dependencies", "pip_dependencies", "python_dependencies", "requirements")):
        raise SystemExit("The plugin must not declare Python dependencies")
    if manifest["kind"] != "standalone" or manifest["manifest_version"] != 2:
        raise SystemExit("Unexpected plugin format")
    if dashboard["api"] != "plugin_api.py" or any(dashboard[key] != manifest[key] for key in ("name", "version")):
        raise SystemExit("The dashboard does not match the plugin")
    print(f"Verified {len(files)} files for {manifest['name']} {manifest['version']}")


if __name__ == "__main__":
    check_archive()
