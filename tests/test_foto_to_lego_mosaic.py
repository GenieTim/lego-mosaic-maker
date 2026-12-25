from datetime import datetime

import numpy as np
import pytest
from PIL import Image

import foto_to_lego_mosaic as mosaic

YEAR = datetime.now().year


@pytest.fixture
def lego_data(tmp_path, monkeypatch):
    """A tiny parts database in the format of the Rebrickable downloads."""
    data = tmp_path / "data"
    data.mkdir()
    (data / "colors.csv").write_text(
        "id,name,rgb,is_trans,num_parts,num_sets,y1,y2\n"
        f"0,Black,05131D,False,1,1,1957,{YEAR}\n"
        f"4,Red,C91A09,False,1,1,1957,{YEAR}\n"
        f"15,White,FFFFFF,False,1,1,1957,{YEAR}\n"
        f"36,Trans-Red,C91A09,True,1,1,1957,{YEAR}\n"
        "99,Retired Blue,0055BF,False,1,1,1957,1990\n"
        f"100,Brick Only Green,237841,False,1,1,1957,{YEAR}\n"
    )
    (data / "part_categories.csv").write_text(
        "id,name\n11,Bricks\n14,Plates\n19,Tiles\n"
    )
    (data / "parts.csv").write_text(
        "part_num,name,part_cat_id,part_material\n"
        "3005,Brick 1 x 1,11,Plastic\n"
        "3024,Plate 1 x 1,14,Plastic\n"
        "3070b,Tile 1 x 1,19,Plastic\n"
    )
    (data / "inventory_parts.csv").write_text(
        "inventory_id,part_num,color_id,quantity,is_spare,img_url\n"
        "1,3024,0,1,False,\n"
        "1,3070b,4,1,False,\n"
        "1,3024,15,1,False,\n"
        "1,3024,36,1,False,\n"
        "1,3024,99,1,False,\n"
        "1,3005,100,1,False,\n"
    )
    monkeypatch.chdir(tmp_path)
    return tmp_path


def test_load_lego_colors_filters_colors(lego_data):
    colors = mosaic.load_lego_colors()

    assert {color["name"] for color in colors.values()} == {"Black", "Red", "White"}
    assert colors[4]["rgb"] == (201, 26, 9)


def test_rgb_to_lab_reference_values():
    assert mosaic.rgb_to_lab((255, 255, 255)) == pytest.approx([100, 0, 0], abs=0.05)
    assert mosaic.rgb_to_lab((255, 0, 0)) == pytest.approx([53.2, 80.1, 67.2], abs=0.2)


def test_find_closest_lego_color(lego_data):
    colors = mosaic.load_lego_colors()

    assert mosaic.find_closest_lego_color((220, 30, 20), colors)["name"] == "Red"
    assert mosaic.find_closest_lego_color((10, 10, 10), colors)["name"] == "Black"
    assert mosaic.find_closest_lego_color((240, 240, 240), colors)["name"] == "White"


def test_resize_image_keeps_aspect_ratio():
    image = Image.new("RGB", (100, 50))

    assert mosaic.resize_image(image, target_width=20).size == (20, 10)
    assert mosaic.resize_image(image, target_height=20).size == (40, 20)


def test_quantize_image_limits_colors():
    pixels = np.random.default_rng(0).integers(0, 256, (32, 32, 3), dtype=np.uint8)

    quantized = mosaic.quantize_image(Image.fromarray(pixels), max_colors=8)

    assert quantized.mode == "RGB"
    assert len(quantized.getcolors()) <= 8


def test_create_mosaic_writes_images_and_report(lego_data):
    photo = Image.new("RGB", (80, 40), (215, 30, 15))
    photo.paste((250, 250, 250), (40, 0, 80, 40))
    photo.save(lego_data / "photo.png")
    output = lego_data / "output"
    output.mkdir()

    mosaic.create_mosaic(
        str(lego_data / "photo.png"),
        str(output),
        mosaic.load_lego_colors(),
        target_width=8,
    )

    (small,) = output.glob("photo_mosaic_8x4_*.png")
    with Image.open(small) as image:
        assert image.size == (8, 4)
        assert image.getpixel((0, 0)) == (201, 26, 9)
        assert image.getpixel((7, 3)) == (255, 255, 255)
    (large,) = output.glob("photo_mosaic_large_8x4_*.png")
    with Image.open(large) as image:
        assert image.size == (80, 40)
    (report,) = output.glob("photo_color_report_*.txt")
    text = report.read_text()
    assert "Total pieces: 32\n" in text
    assert "Red (#C91A09): 16 pieces\n" in text
    assert "White (#FFFFFF): 16 pieces\n" in text
