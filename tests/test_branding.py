"""Keep the entity-page wordmark horizontal and compact icons square."""

from pathlib import Path
import struct
import base64
import xml.etree.ElementTree as ET
import unittest

BRAND = Path(__file__).resolve().parents[1] / "custom_components/noma_connect/brand"


def dimensions(name):
    data = (BRAND / name).read_bytes()
    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    return struct.unpack(">II", data[16:24])


class BrandingTests(unittest.TestCase):
    def test_header_logos_are_horizontal(self):
        for name in ["logo.png", "dark_logo.png", "logo@2x.png", "dark_logo@2x.png"]:
            with self.subTest(name=name):
                width, height = dimensions(name)
                self.assertGreater(width / height, 4)
                self.assertGreaterEqual(height, 128)

    def test_compact_icons_remain_square(self):
        for name in ["icon.png", "dark_icon.png", "icon@2x.png", "dark_icon@2x.png"]:
            with self.subTest(name=name):
                width, height = dimensions(name)
                self.assertEqual(width, height)

    def test_high_density_logos_are_double_size(self):
        width, height = dimensions("logo.png")
        self.assertEqual(dimensions("logo@2x.png"), (width * 2, height * 2))
        self.assertEqual(dimensions("dark_logo.png"), (width, height))
        self.assertEqual(dimensions("dark_logo@2x.png"), (width * 2, height * 2))

    def test_svg_assets_embed_the_approved_clean_wordmark_directly(self):
        source = (BRAND / "noma-wordmark.png").read_bytes()
        self.assertEqual(dimensions("noma-wordmark.png"), (535, 105))
        for name in ("logo.svg", "icon.svg"):
            with self.subTest(name=name):
                root = ET.fromstring((BRAND / name).read_text())
                self.assertFalse(
                    list(root.iter("{http://www.w3.org/2000/svg}clipPath"))
                )
                artwork = next(root.iter("{http://www.w3.org/2000/svg}image"))
                encoded = artwork.attrib["{http://www.w3.org/1999/xlink}href"].split(
                    ",", 1
                )[1]
                self.assertEqual(base64.b64decode(encoded), source)
