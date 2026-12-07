import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from PIL import Image

from app import load_cad, make_sprite, write_sample_stl


class TestCad(unittest.TestCase):
    def test_sample_stl_bounding_box(self):
        with tempfile.TemporaryDirectory() as tmp:
            stl_path = os.path.join(tmp, "robot.stl")
            write_sample_stl(stl_path, length=0.8, width=0.6, height=0.5)
            cad = load_cad(stl_path)
            self.assertAlmostEqual(cad["length"], 0.8, places=3)
            self.assertAlmostEqual(cad["width"], 0.6, places=3)
            self.assertAlmostEqual(cad["height"], 0.5, places=3)
            self.assertEqual(cad["format"], "stl")

    def test_sprite_is_real_image(self):
        with tempfile.TemporaryDirectory() as tmp:
            stl_path = os.path.join(tmp, "robot.stl")
            png_path = os.path.join(tmp, "sprite.png")
            write_sample_stl(stl_path, length=0.8, width=0.6, height=0.5)
            cad = load_cad(stl_path)
            make_sprite(cad, png_path)
            self.assertTrue(os.path.getsize(png_path) > 100)
            img = Image.open(png_path)
            self.assertEqual(img.size, (256, 256))
            alpha = img.getchannel("A")
            self.assertGreater(max(alpha.getdata()), 0)

    def test_obj_parsing(self):
        with tempfile.TemporaryDirectory() as tmp:
            obj_path = os.path.join(tmp, "robot.obj")
            with open(obj_path, "w") as f:
                f.write("v 0 0 0\nv 0.9 0 0\nv 0.9 0.7 0\nv 0 0.7 0\n"
                        "v 0 0 0.6\nv 0.9 0 0.6\nv 0.9 0.7 0.6\nv 0 0.7 0.6\n")
            cad = load_cad(obj_path)
            self.assertAlmostEqual(cad["length"], 0.9, places=3)
            self.assertAlmostEqual(cad["width"], 0.7, places=3)
            self.assertAlmostEqual(cad["height"], 0.6, places=3)

    def test_unsupported_format_rejected(self):
        with self.assertRaises(ValueError):
            load_cad(os.path.join(os.path.dirname(__file__), "test_cad.py"))


if __name__ == "__main__":
    unittest.main()
