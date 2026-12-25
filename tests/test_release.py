import json
import subprocess
import tempfile
import unittest
import zipfile
from pathlib import Path


REPO = Path(__file__).resolve().parents[1]
LOCAL_HOME = str(Path.home())


class ReleaseBuilderTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        self.source = root / "source"
        self.output = root / "artifacts"
        self.versions = {
            "booster-checkout": "1.0.14",
            "booster-addfunds": "1.0.12",
            "booster-skins": "0.1.11",
            "booster-viral": "1.0.0",
        }
        self.required = (
            "booster-framework/out/booster-framework.js",
            "booster-framework/package.json",
            "booster-framework/linux-launcher/dist/index.js",
            "booster-framework/linux-launcher/dist/catalog-link-bridge.js",
            "booster-framework/linux-launcher/dist/website-bridge.js",
            "booster-framework/linux-launcher/dist/website-host.js",
            "booster-framework/linux-launcher/dist/handlers/config.js",
            "booster-framework/linux-launcher/dist/handlers/index.js",
            "booster-framework/linux-tray/run-tray.py",
            "booster-framework/linux-tray/probe.mjs",
            "booster-framework/linux-tray/steambooster_tray/__init__.py",
            "booster-framework/linux-tray/steambooster_tray/app.py",
            "booster-framework/linux-tray/steambooster_tray/model.py",
            "booster-framework/linux-tray/steambooster_tray/presentation.py",
            "booster-framework/linux-tray/steambooster_tray/supervisor.py",
        )
        for relative in self.required:
            path = self.source / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(f"fixture {relative}\n", encoding="utf-8")
        (self.source / "booster-framework/package.json").write_text(
            json.dumps({"name": "@steambalance/booster-framework", "version": "1.0.7"}),
            encoding="utf-8",
        )
        (self.source / "UPSTREAM_COMMITS.json").write_text(json.dumps({
            "booster-framework": {
                "repository": "https://github.com/STEAMBALANCE/booster-framework",
                "upstream_main_commit": "1" * 40,
                "linux_integration_merge_commit": "2" * 40,
            },
            "steambooster-plugins": {
                "repository": "https://github.com/STEAMBALANCE/booster-plugins",
                "upstream_main_commit": "3" * 40,
                "linux_integration_merge_commit": "4" * 40,
            },
        }), encoding="utf-8")
        for plugin_id, version in self.versions.items():
            package_dir = self.source / "steambooster-plugins/packages" / plugin_id
            package_dir.mkdir(parents=True, exist_ok=True)
            (package_dir / "package.json").write_text(
                json.dumps({"name": f"@booster-plugins/{plugin_id}", "version": version}),
                encoding="utf-8",
            )
            output_dir = package_dir / "out"
            output_dir.mkdir(parents=True, exist_ok=True)
            (output_dir / f"{plugin_id}-{version}.js").write_text("bundle fixture\n", encoding="utf-8")
            (output_dir / f"{plugin_id}-{version}.meta.json").write_text("{}\n", encoding="utf-8")
        (self.source / "booster-framework/LICENSE").write_text("MIT fixture\n", encoding="utf-8")

    def tearDown(self):
        self.temp.cleanup()

    def build(self) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [
                "python", str(REPO / "scripts/build_release.py"),
                "--source-root", str(self.source),
                "--output-dir", str(self.output),
            ],
            text=True,
            capture_output=True,
            check=False,
        )

    def test_builder_creates_sanitized_zip_and_checksum(self):
        result = self.build()
        self.assertEqual(result.returncode, 0, result.stderr)
        archive = self.output / "SteamBooster-Linux-x86_64.zip"
        self.assertTrue(archive.is_file())
        self.assertRegex((self.output / "SHA256SUMS").read_text(), r"^[0-9a-f]{64}  SteamBooster-Linux-x86_64\.zip\n$")
        with zipfile.ZipFile(archive) as bundle:
            names = bundle.namelist()
            root = "SteamBooster-Linux-x86_64/"
            self.assertIn(root + "payload/UPSTREAM_VERSIONS.json", names)
            self.assertIn(root + "payload/source/steambooster-plugins/packages/booster-skins/out/booster-skins.js", names)
            self.assertIn(root + "payload/source/booster-framework/linux-launcher/dist/catalog-link-bridge.js", names)
            self.assertIn("SteamBooster-Linux-x86_64/install.sh", names)
            self.assertIn("SteamBooster-Linux-x86_64/README_RU.md", names)
            self.assertIn("SteamBooster-Linux-x86_64/LICENSE", names)
            self.assertIn("SteamBooster-Linux-x86_64/LICENSES/SteamBalance-MIT.txt", names)
            self.assertIn(
                b"GNU GENERAL PUBLIC LICENSE",
                bundle.read("SteamBooster-Linux-x86_64/LICENSE"),
            )
            self.assertIn("SteamBooster-Linux-x86_64/payload/source/booster-framework/linux-launcher/dist/index.js", names)
            self.assertIn("SteamBooster-Linux-x86_64/payload/source/steambooster-plugins/packages/booster-checkout/out/booster-checkout.js", names)
            self.assertNotIn(root + "payload/source/steambooster-plugins/packages/booster-rateaccount/out/booster-rateaccount.js", names)
            self.assertIn(root + "payload/source/steambooster-plugins/packages/booster-viral/out/booster-viral.js", names)
            versions = json.loads(bundle.read(root + "payload/UPSTREAM_VERSIONS.json"))
            self.assertEqual(versions["framework"]["version"], "1.0.7")
            self.assertEqual(versions["framework"]["upstream_main_commit"], "1" * 40)
            self.assertEqual(versions["plugins"], self.versions)
            self.assertEqual(versions["plugin_repository"]["upstream_main_commit"], "3" * 40)
            self.assertIn(root + "payload/source/booster-framework/linux-launcher/dist/website-host.js", names)
            self.assertFalse(any("__pycache__" in name or name.endswith(".map") or "/tests/" in name for name in names))
            all_text = b"".join(bundle.read(name) for name in names if not name.endswith("/"))
            self.assertNotIn(LOCAL_HOME.encode(), all_text)

    def test_builder_rejects_local_home_paths(self):
        target = self.source / "booster-framework/out/booster-framework.js"
        target.write_text(f"const local = '{LOCAL_HOME}/private';\n", encoding="utf-8")
        result = self.build()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("forbidden", result.stderr.lower())


if __name__ == "__main__":
    unittest.main()
