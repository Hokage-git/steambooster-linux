#!/usr/bin/env python3
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import stat
import sys
import tempfile
import zipfile
from pathlib import Path


PACKAGE_NAME = "SteamBooster-Linux-x86_64"
ARCHIVE_NAME = f"{PACKAGE_NAME}.zip"
LOCAL_HOME = str(Path.home()).encode()
FORBIDDEN = (LOCAL_HOME,)


FRAMEWORK_PAYLOAD_FILES = {
    "booster-framework/out/booster-framework.js": "source/booster-framework/out/booster-framework.js",
    "booster-framework/linux-launcher/dist/index.js": "source/booster-framework/linux-launcher/dist/index.js",
    "booster-framework/linux-launcher/dist/catalog-link-bridge.js": "source/booster-framework/linux-launcher/dist/catalog-link-bridge.js",
    "booster-framework/linux-launcher/dist/website-bridge.js": "source/booster-framework/linux-launcher/dist/website-bridge.js",
    "booster-framework/linux-launcher/dist/website-host.js": "source/booster-framework/linux-launcher/dist/website-host.js",
    "booster-framework/linux-launcher/dist/handlers/config.js": "source/booster-framework/linux-launcher/dist/handlers/config.js",
    "booster-framework/linux-launcher/dist/handlers/index.js": "source/booster-framework/linux-launcher/dist/handlers/index.js",
    "booster-framework/linux-tray/run-tray.py": "source/booster-framework/linux-tray/run-tray.py",
    "booster-framework/linux-tray/probe.mjs": "source/booster-framework/linux-tray/probe.mjs",
    "booster-framework/linux-tray/steambooster_tray/__init__.py": "source/booster-framework/linux-tray/steambooster_tray/__init__.py",
    "booster-framework/linux-tray/steambooster_tray/app.py": "source/booster-framework/linux-tray/steambooster_tray/app.py",
    "booster-framework/linux-tray/steambooster_tray/model.py": "source/booster-framework/linux-tray/steambooster_tray/model.py",
    "booster-framework/linux-tray/steambooster_tray/presentation.py": "source/booster-framework/linux-tray/steambooster_tray/presentation.py",
    "booster-framework/linux-tray/steambooster_tray/supervisor.py": "source/booster-framework/linux-tray/steambooster_tray/supervisor.py",
}
RUNTIME_PLUGINS = ("booster-checkout", "booster-addfunds", "booster-skins", "booster-rateaccount")


def copy_file(source: Path, destination: Path, mode: int | None = None) -> None:
    if not source.is_file():
        raise RuntimeError(f"required file is missing: {source}")
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, destination)
    if mode is not None:
        destination.chmod(mode)


def read_package(source_root: Path, relative: str) -> dict[str, object]:
    path = source_root / relative
    if not path.is_file():
        raise RuntimeError(f"required package metadata is missing: {path}")
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise RuntimeError(f"invalid package metadata: {path}: {error}") from error
    if not isinstance(value, dict) or not isinstance(value.get("version"), str):
        raise RuntimeError(f"package version is missing: {path}")
    return value


def plugin_payload_files(source_root: Path) -> tuple[dict[str, str], dict[str, str]]:
    files: dict[str, str] = {}
    versions: dict[str, str] = {}
    for plugin_id in RUNTIME_PLUGINS:
        package = read_package(source_root, f"steambooster-plugins/packages/{plugin_id}/package.json")
        version = package["version"]
        if not isinstance(version, str) or not version:
            raise RuntimeError(f"invalid version for {plugin_id}")
        versions[plugin_id] = version
        package_dir = f"steambooster-plugins/packages/{plugin_id}"
        versioned = f"{plugin_id}-{version}"
        files[f"{package_dir}/out/{versioned}.js"] = f"source/{package_dir}/out/{plugin_id}.js"
        files[f"{package_dir}/out/{versioned}.meta.json"] = f"source/{package_dir}/out/{plugin_id}.meta.json"
    return files, versions


def read_upstream_commits(source_root: Path) -> dict[str, dict[str, str]]:
    path = source_root / "UPSTREAM_COMMITS.json"
    if not path.is_file():
        raise RuntimeError(f"upstream commit record is missing: {path}")
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise RuntimeError(f"invalid upstream commit record: {path}: {error}") from error
    result: dict[str, dict[str, str]] = {}
    for component in ("booster-framework", "steambooster-plugins"):
        entry = value.get(component) if isinstance(value, dict) else None
        if not isinstance(entry, dict):
            raise RuntimeError(f"upstream commit record is missing {component}")
        repository = entry.get("repository")
        upstream = entry.get("upstream_main_commit")
        merged = entry.get("linux_integration_merge_commit")
        if not isinstance(repository, str) or not repository.startswith("https://"):
            raise RuntimeError(f"invalid repository URL for {component}")
        if not all(isinstance(commit, str) and len(commit) == 40 and all(c in "0123456789abcdef" for c in commit) for commit in (upstream, merged)):
            raise RuntimeError(f"invalid commit SHA for {component}")
        result[component] = {
            "repository": repository,
            "upstream_main_commit": upstream,
            "linux_integration_merge_commit": merged,
        }
    return result


def scan_tree(root: Path) -> None:
    for path in sorted(item for item in root.rglob("*") if item.is_file()):
        data = path.read_bytes()
        if any(marker in data for marker in FORBIDDEN):
            raise RuntimeError(f"forbidden local path in {path.relative_to(root)}")


def write_deterministic_zip(root: Path, archive: Path) -> None:
    with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as bundle:
        for path in sorted(item for item in root.rglob("*") if item.is_file()):
            relative = path.relative_to(root.parent).as_posix()
            info = zipfile.ZipInfo(relative, date_time=(2026, 8, 26, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            mode = stat.S_IMODE(path.stat().st_mode)
            info.external_attr = (stat.S_IFREG | mode) << 16
            bundle.writestr(info, path.read_bytes(), compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)


def build(source_root: Path, output_dir: Path, repo_root: Path) -> tuple[Path, Path]:
    output_dir.mkdir(parents=True, exist_ok=True)
    framework_package = read_package(source_root, "booster-framework/package.json")
    plugin_files, plugin_versions = plugin_payload_files(source_root)
    upstream_commits = read_upstream_commits(source_root)
    versions = {
        "framework": {
            "version": framework_package["version"],
            **upstream_commits["booster-framework"],
        },
        "plugin_repository": upstream_commits["steambooster-plugins"],
        "plugins": plugin_versions,
    }
    with tempfile.TemporaryDirectory(prefix="steambooster-release-", dir=output_dir) as temporary:
        package = Path(temporary) / PACKAGE_NAME
        package.mkdir()
        for name, mode in (("install.sh", 0o755), ("uninstall.sh", 0o755), ("README_RU.md", 0o644), ("README.md", 0o644), ("LICENSE", 0o644)):
            copy_file(repo_root / name, package / name, mode)
        copy_file(repo_root / "scripts" / "render_install.py", package / "scripts" / "render_install.py", 0o755)
        copy_file(source_root / "booster-framework" / "LICENSE", package / "LICENSES" / "SteamBalance-MIT.txt")
        copy_file(repo_root / "THIRD_PARTY_NOTICES.md", package / "THIRD_PARTY_NOTICES.md")

        for source_name, destination_name in {**FRAMEWORK_PAYLOAD_FILES, **plugin_files}.items():
            copy_file(source_root / source_name, package / "payload" / destination_name)
        (package / "payload" / "UPSTREAM_VERSIONS.json").write_text(
            json.dumps(versions, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        (package / "payload" / "source" / "booster-framework" / "linux-launcher" / "package.json").write_text(
            '{"name":"steambooster-linux-runtime","private":true,"type":"module"}\n',
            encoding="utf-8",
        )
        scan_tree(package)

        archive = output_dir / ARCHIVE_NAME
        write_deterministic_zip(package, archive)

    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    sums = output_dir / "SHA256SUMS"
    sums.write_text(f"{digest}  {ARCHIVE_NAME}\n", encoding="utf-8")
    return archive, sums


def main() -> int:
    parser = argparse.ArgumentParser(description="Build the public SteamBooster Linux ZIP")
    parser.add_argument("--source-root", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    try:
        archive, sums = build(args.source_root.resolve(), args.output_dir.resolve(), Path(__file__).resolve().parents[1])
        print(archive)
        print(sums)
        return 0
    except (OSError, RuntimeError, zipfile.BadZipFile) as error:
        print(f"build error: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
