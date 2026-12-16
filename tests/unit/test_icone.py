# -*- coding: utf-8 -*-
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[2]


def test_icone_assets_existem_e_sao_validos():
    png = ROOT / "assets" / "prof_iseduc.png"
    ico = ROOT / "assets" / "prof_iseduc.ico"
    assert png.exists() and ico.exists()
    with Image.open(png) as im:
        assert im.size == (1024, 1024)
        assert im.format == "PNG"
    with Image.open(ico) as im:
        assert im.format == "ICO"
        assert im.size[0] >= 256
