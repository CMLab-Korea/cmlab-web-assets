import hashlib
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SIGNATURES = {"png": b"\x89PNG\r\n\x1a\n", "jpeg": b"\xff\xd8\xff"}


class AssetManifestTest(unittest.TestCase):
    def test_manifest_paths_formats_and_file_hashes(self):
        manifest = json.loads((ROOT / "data/assets-manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["schema_version"], 1)
        ids, paths = set(), set()
        for asset in manifest["assets"]:
            path = ROOT / asset["path"]
            with self.subTest(asset=asset["asset_id"]):
                self.assertIn(path.resolve().parent, (ROOT / "branding", ROOT / "research"))
                self.assertNotIn(asset["asset_id"], ids)
                self.assertNotIn(path, paths)
                ids.add(asset["asset_id"])
                paths.add(path)
                content = path.read_bytes()
                self.assertTrue(content.startswith(SIGNATURES[asset["format"]]))
                self.assertEqual(hashlib.sha256(content).hexdigest(), asset["sha256"])
                if path.suffix == ".png" and asset["format"] == "jpeg":
                    self.assertIn("JPEG", asset["notes"])
        self.assertEqual(paths, {
            path for folder in ("branding", "research")
            for path in (ROOT / folder).iterdir()
            if path.suffix.lower() in {".png", ".jpeg", ".jpg"}
        })
