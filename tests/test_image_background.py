import io

import pytest
from PIL import Image, ImageDraw

from image_background import remove_background
from stamper import stamp_bytes


def test_removes_paper_inside_and_outside_stamp_outline():
    image = Image.new("RGBA", (120, 80), (245, 240, 230, 255))
    draw = ImageDraw.Draw(image)
    draw.rectangle((20,20,100,60), outline=(20,40,180,255), width=4)
    cleaned = remove_background(image)
    assert cleaned.getpixel((0,0))[3] == 0
    assert cleaned.getpixel((60,40))[3] == 0
    assert cleaned.getpixel((20,40)) == (20,40,180,255)
    assert image.getpixel((0,0))[3] == 255


def test_border_colour_mode_removes_uniform_coloured_paper():
    image = Image.new("RGBA", (100,100), (210,220,190,255))
    ImageDraw.Draw(image).line((25,50,75,50), fill=(10,20,80,255), width=4)
    cleaned = remove_background(image, mode="border")
    assert cleaned.getpixel((50,10))[3] == 0
    assert cleaned.getpixel((50,50))[3] == 255


def test_existing_transparency_preserved_and_opacity_applied_once(tmp_path):
    image = Image.new("RGBA", (20,20), (0,30,90,128))
    path = tmp_path / "stamp.png"
    image.save(path)
    with Image.open(io.BytesIO(stamp_bytes(path, opacity=.5))) as result:
        assert result.getpixel((10,10))[3] == 64
    cleaned = remove_background(image)
    assert cleaned.getpixel((10,10))[3] == 128


def test_all_removed_is_rejected_and_strength_can_be_reduced():
    image = Image.new("RGBA", (10,10), (230,230,230,255))
    with pytest.raises(ValueError, match="entire"):
        remove_background(image, strength=35)
    assert remove_background(image, strength=0).getpixel((5,5))[3] == 255


def test_jpeg_white_background_export_is_transparent(tmp_path):
    path = tmp_path / "stamp.jpg"
    image = Image.new("RGB", (100,70), "white")
    ImageDraw.Draw(image).rectangle((20,20,80,50), outline="blue", width=6)
    image.save(path, quality=95)
    with Image.open(io.BytesIO(stamp_bytes(path, remove_white=True))) as cleaned:
        assert cleaned.mode == "RGBA"
        assert cleaned.getpixel((cleaned.width//2, cleaned.height//2))[3] == 0
        assert cleaned.getchannel("A").getextrema()[1] > 200
