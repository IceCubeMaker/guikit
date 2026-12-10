"""The generated API index must match the source (gen-api.py --check)."""

import os
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class ApiIndexTest(unittest.TestCase):
    def test_api_md_is_up_to_date(self):
        env = dict(os.environ)
        env.pop("PYTHONPATH", None)
        proc = subprocess.run(
            [sys.executable, str(ROOT / "gen-api.py"), "--check"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            env=env,
            timeout=120,
        )
        self.assertEqual(
            proc.returncode,
            0,
            "API.md is stale; run `python3 gen-api.py` and commit the result.\n"
            + (proc.stdout + proc.stderr)[-2000:],
        )


class WebLayerTest(unittest.TestCase):
    def test_web_assets_exist(self):
        for name in ("guikit-web.css", "guikit-web.js", "guikit_web.py", "gallery.html"):
            self.assertTrue((ROOT / "web" / name).is_file(), f"web/{name} is missing")

    def test_css_and_js_expose_the_gk_layer(self):
        css = (ROOT / "web" / "guikit-web.css").read_text()
        js = (ROOT / "web" / "guikit-web.js").read_text()
        for token in ("gk-", "--gk-"):
            self.assertIn(token, css)
        self.assertIn("gk", js)


if __name__ == "__main__":
    unittest.main()
