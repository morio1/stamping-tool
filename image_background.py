"""Local paper/uniform-background removal for stamp and signature images."""
from statistics import median

from PIL import Image, ImageChops, ImageOps


def read_image(path):
    with Image.open(path) as source:
        return ImageOps.exif_transpose(source).convert("RGBA")


def remove_background(image, strength=35, mode="white", feather=20):
    """Remove matching colour everywhere, including inside closed stamp outlines."""
    if not 0 <= strength <= 120 or mode not in ("white", "border") or feather < 1:
        raise ValueError("Invalid background removal settings")
    image = image.convert("RGBA")
    background = (255, 255, 255)
    if mode == "border":
        w, h = image.size
        samples = []
        for i in range(32):
            x, y = round((w-1)*i/31), round((h-1)*i/31)
            for point in ((x, 0), (x, h-1), (0, y), (w-1, y)):
                pixel = image.getpixel(point)
                if pixel[3] > 200:
                    samples.append(pixel[:3])
        if samples:
            background = tuple(round(median(p[channel] for p in samples)) for channel in range(3))
    channels = ImageChops.difference(image.convert("RGB"), Image.new("RGB", image.size, background)).split()
    distance = ImageChops.lighter(ImageChops.lighter(channels[0], channels[1]), channels[2])
    mask = distance.point([round(255 * max(0, min(1, (value-strength)/feather))) for value in range(256)])
    result = image.copy()
    result.putalpha(ImageChops.multiply(image.getchannel("A"), mask))
    if result.getbbox() is None:
        raise ValueError("These settings remove the entire image. Reduce the strength or choose another background mode.")
    return result
