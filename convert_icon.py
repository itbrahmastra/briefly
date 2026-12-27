#!/usr/bin/env python3
"""
Convert static/Glossy RSS News Reader Icon.png into static/icon.icns and icon.png
"""
import shutil
import subprocess
from pathlib import Path
from PIL import Image

def convert():
    src_path = Path("static/Glossy RSS News Reader Icon.png")
    if not src_path.exists():
        raise FileNotFoundError(f"{src_path} not found")
        
    img = Image.open(src_path).convert("RGBA")
    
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
        resized = img.resize((s, s), Image.Resampling.LANCZOS)
        resized.save(iconset_dir / filename, format="PNG")
        
    out_icns = Path("static/icon.icns")
    subprocess.run(["iconutil", "-c", "icns", str(iconset_dir), "-o", str(out_icns)], check=True)
    
    # Save standard 512x512 icon.png
    img.resize((512, 512), Image.Resampling.LANCZOS).save("static/icon.png", format="PNG")
    
    shutil.rmtree(iconset_dir)
    print(f"✅ Successfully converted {src_path} into {out_icns} and static/icon.png!")

if __name__ == "__main__":
    convert()
