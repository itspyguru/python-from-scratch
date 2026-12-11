import io

from PIL import Image, ImageChops, ImageFilter


def cut_out(image):
    image = image.convert("RGBA")
    r, g, b, _ = image.split()
    greenness = ImageChops.subtract(g, ImageChops.lighter(r, b))
    alpha = greenness.point(lambda v: 0 if v > 90 else (255 if v < 40 else 255 - (v - 40) * 5))
    g = ImageChops.darker(g, ImageChops.lighter(r, b))
    return Image.merge("RGBA", (r, g, b, alpha))


def add_outline(image, width=14):
    shape = image.getchannel("A").point(lambda v: 255 if v > 128 else 0)
    bigger = shape.filter(ImageFilter.MaxFilter(width * 2 + 1))
    outline = Image.new("RGBA", image.size, "white")
    outline.putalpha(bigger)
    outline.alpha_composite(image)
    return outline


def fit(image, size=512, margin=16):
    image = image.crop(image.getbbox())
    image.thumbnail((size - 2 * margin, size - 2 * margin))
    canvas = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    canvas.alpha_composite(image, ((size - image.width) // 2, (size - image.height) // 2))
    return canvas


def to_webp(image, max_kb=100):
    for quality in (90, 80, 70, 60, 50):
        buffer = io.BytesIO()
        image.save(buffer, "WEBP", quality=quality)
        if buffer.tell() <= max_kb * 1024:
            break
    return buffer.getvalue()


def make_sticker(raw_png):
    image = Image.open(io.BytesIO(raw_png))
    return fit(add_outline(cut_out(image)))
