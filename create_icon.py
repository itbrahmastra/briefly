#!/usr/bin/env python3
"""
Generate an Apple-style macOS app icon (.icns) for Intelligence RSS Reader.
"""
import os
import shutil
import subprocess
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter

def create_mac_icon():
    size = 1024
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    
    # Outer margin for standard macOS squircle (macOS icons have ~10% padding for squircle bounds)
    pad = 80
    box = [pad, pad, size - pad, size - pad]
    radius = 185

    # 1. Base Squircle Mask
    mask = Image.new("L", (size, size), 0)
    mask_draw = ImageDraw.Draw(mask)
    mask_draw.rounded_rectangle(box, radius=radius, fill=255)

    # 2. Rich Multi-stop Gradient Background
    # Deep midnight indigo to vibrant electric cobalt blue
    grad = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    grad_draw = ImageDraw.Draw(grad)
    for y in range(box[1], box[3]):
        ratio = (y - box[1]) / (box[3] - box[1])
        # Smooth interpolation
        r = int(18 + (0 - 18) * ratio)
        g = int(18 + (113 - 18) * ratio)
        b = int(32 + (227 - 32) * ratio)
        grad_draw.line([(box[0], y), (box[2], y)], fill=(r, g, b, 255))

    # Apply squircle mask to gradient
    app_icon = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    app_icon.paste(grad, (0, 0), mask=mask)

    # 3. Inner border / subtle rim light
    border_img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    b_draw = ImageDraw.Draw(border_img)
    b_draw.rounded_rectangle(box, radius=radius, outline=(255, 255, 255, 55), width=4)
    app_icon = Image.alpha_composite(app_icon, border_img)

    # 4. Center Intelligence Emblem: Lightning Spark / Neural Node (Crisp Geometry)
    draw = ImageDraw.Draw(app_icon)
    cx, cy = size // 2, size // 2

    # Draw modern stylized lightning bolt / radar spark
    # Coordinates centered at (cx, cy)
    points = [
        (cx + 40, cy - 250),
        (cx - 150, cy + 20),
        (cx - 10, cy + 20),
        (cx - 40, cy + 250),
        (cx + 150, cy - 20),
        (cx + 10, cy - 20),
    ]

    # Subtle drop shadow for the emblem
    shadow = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    s_draw = ImageDraw.Draw(shadow)
    s_points = [(x + 4, y + 10) for x, y in points]
    s_draw.polygon(s_points, fill=(0, 0, 0, 100))
    shadow = shadow.filter(ImageFilter.GaussianBlur(12))
    app_icon = Image.alpha_composite(app_icon, shadow)

    # Draw vibrant white/cyan emblem with gradient feel
    draw = ImageDraw.Draw(app_icon)
    draw.polygon(points, fill=(255, 255, 255, 250))

    # Add three intelligence/radar satellite rings in background
    ring_layer = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    r_draw = ImageDraw.Draw(ring_layer)
    for r_radius in (320, 240, 160):
        r_draw.arc(
            [cx - r_radius, cy - r_radius, cx + r_radius, cy + r_radius],
            start=210, end=330, fill=(255, 255, 255, 40), width=6
        )
    ring_layer = Image.composite(ring_layer, Image.new("RGBA", (size, size), (0, 0, 0, 0)), mask)
    app_icon = Image.alpha_composite(ring_layer, app_icon)

    # 5. Export to .iconset
    iconset_dir = Path("Intelligence.iconset")
    if iconset_dir.exists():
        shutil.rmtree(iconset_dir)
    iconset_dir.mkdir(parents=True, exist_ok=True)

    sizes = [
        ("icon_16x16.png", 16),
        ("icon_16x16@2x.png", 32),
        ("icon_32x32.png", 32),
        ("icon_32x32@2x.png", 64),
        ("icon_128x128.png", 128),
        ("icon_128x128@2x.png", 256),
        ("icon_256x256.png", 256),
        ("icon_256x256@2x.png", 512),
        ("icon_512x512.png", 512),
        ("icon_512x512@2x.png", 1024),
    ]

    for filename, s in sizes:
        resized = app_icon.resize((s, s), Image.Resampling.LANCZOS)
        resized.save(iconset_dir / filename)

    # 6. Run iconutil to create .icns
    out_icns = Path("static/icon.icns")
    out_icns.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["iconutil", "-c", "icns", str(iconset_dir), "-o", str(out_icns)], check=True)
    
    # Also save standard 512x512 png in static for web/PWA
    app_icon.resize((512, 512), Image.Resampling.LANCZOS).save("static/icon.png")

    shutil.rmtree(iconset_dir)
    print(f"✅ Generated {out_icns} and static/icon.png successfully!")

if __name__ == "__main__":
    create_mac_icon()
