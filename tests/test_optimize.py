import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from PIL import Image

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "optimize.py"


class OptimizeTests(unittest.TestCase):
    def test_batch_report_and_originals(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source = root / "input"
            source.mkdir()
            Image.new("RGBA", (20, 10), (255, 0, 0, 128)).save(source / "商品.png")
            Image.new("RGB", (15, 25), "blue").save(source / "商品.jpg")
            Image.new("RGB", (10, 10)).save(source / "skip.gif")
            (source / "broken.png").write_bytes(b"not an image")
            before = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in source.iterdir()}
            output = root / "output"
            result = subprocess.run([sys.executable, str(SCRIPT), "--input", str(source),
                                     "--output", str(output), "--format", "jpeg",
                                     "--size", "100x100", "--max-kb", "1"], capture_output=True)
            self.assertEqual(result.returncode, 1)
            report = json.loads((output / "report.json").read_text(encoding="utf-8"))
            self.assertEqual(report["summary"]["success"], 2)
            self.assertEqual(report["summary"]["skipped"], 1)
            self.assertEqual(report["summary"]["failed"], 1)
            for entry in report["files"]:
                if entry["status"] == "ok":
                    with Image.open(output / entry["output"]) as image:
                        self.assertEqual(image.size, (100, 100))
                        self.assertEqual(image.format, "JPEG")
                        self.assertGreater(min(image.getpixel((0, 0))), 245)
                    self.assertEqual(entry["within_limit"], entry["output_bytes"] <= 1024)
            self.assertEqual(before, {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in source.iterdir()})

    def test_output_guards(self):
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "input"
            source.mkdir()
            for output in [source, source / "nested"]:
                result = subprocess.run([sys.executable, str(SCRIPT), "--input", str(source),
                                         "--output", str(output)], capture_output=True)
                self.assertEqual(result.returncode, 2)
            self.assertFalse((source / "nested").exists())

    def test_webp_transparency_and_png_limit(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source = root / "input"
            source.mkdir()
            Image.new("RGBA", (64, 32), (255, 0, 0, 0)).save(source / "transparent.png")
            for fmt in ["webp", "png"]:
                output = root / fmt
                result = subprocess.run([sys.executable, str(SCRIPT), "--input", str(source),
                                         "--output", str(output), "--format", fmt], capture_output=True)
                self.assertEqual(result.returncode, 0, result.stderr)
                path = next(output.glob(f"*.{fmt}"))
                with Image.open(path) as image:
                    self.assertEqual(image.size, (64, 32))
                    self.assertEqual(image.convert("RGBA").getpixel((0, 0))[3], 0)


if __name__ == "__main__":
    unittest.main()
