"""Draw the integration icon. Run: python3 scripts/make_icon.py"""

from pathlib import Path

from PIL import Image, ImageDraw

SIZE = 2048  # drawn large and scaled down for smooth edges
OUT = Path(__file__).parent.parent / "custom_components" / "kulutusvaikutus" / "brand"

BACKGROUND = (22, 50, 79)      # deep blue
BOLT = (255, 200, 61)          # yellow
BASELINE = (255, 255, 255, 110)
CHEAPER = (62, 207, 142)       # green: impact lowers the price
PRICIER = (255, 107, 94)       # red: impact raises the price


def scale(points):
    return [(x * SIZE, y * SIZE) for x, y in points]


image = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
draw = ImageDraw.Draw(image, "RGBA")

draw.rounded_rectangle((0, 0, SIZE - 1, SIZE - 1), radius=SIZE * 0.22, fill=BACKGROUND)

# The monthly average price as a dashed baseline.
dash, gap, y, height = 0.07, 0.045, 0.5, 0.022
x = 0.09
while x < 0.91:
    draw.rounded_rectangle(
        (x * SIZE, (y - height / 2) * SIZE, min(x + dash, 0.91) * SIZE, (y + height / 2) * SIZE),
        radius=height * SIZE / 2,
        fill=BASELINE,
    )
    x += dash + gap

# Lightning bolt.
draw.polygon(
    scale([(0.56, 0.10), (0.27, 0.55), (0.46, 0.55), (0.40, 0.90), (0.71, 0.43), (0.52, 0.43)]),
    fill=BOLT,
)

# Above the average costs more, below it costs less.
draw.polygon(scale([(0.80, 0.17), (0.90, 0.33), (0.70, 0.33)]), fill=PRICIER)
draw.polygon(scale([(0.20, 0.83), (0.10, 0.67), (0.30, 0.67)]), fill=CHEAPER)

OUT.mkdir(parents=True, exist_ok=True)
for name, size in (("icon.png", 256), ("icon@2x.png", 512)):
    image.resize((size, size), Image.LANCZOS).save(OUT / name, optimize=True)
    print(OUT / name)
