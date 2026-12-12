"""
从 src-tauri/icons/icon.svg 生成 LoArchive 全套应用图标（PNG / ICO / ICNS / Favicon）。
依赖 rsvg-convert（librsvg2-bin）或 cairosvg 进行高质量 SVG 栅格化。
"""

import io
import os
import shutil
import subprocess
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent
SVG_SOURCE = ROOT / "src-tauri" / "icons" / "icon.svg"


def rasterize_svg(svg_path: Path, size: int = 1024) -> Image.Image:
    """将 SVG 源文件栅格化为高分辨率 RGBA 图像。"""
    if shutil.which("rsvg-convert"):
        result = subprocess.run(
            ["rsvg-convert", "-w", str(size), "-h", str(size), str(svg_path)],
            check=True,
            capture_output=True,
        )
        return Image.open(io.BytesIO(result.stdout)).convert("RGBA")

    import cairosvg

    png_bytes = cairosvg.svg2png(url=str(svg_path), output_width=size, output_height=size)
    return Image.open(io.BytesIO(png_bytes)).convert("RGBA")


def resize_icon(master: Image.Image, size: int) -> Image.Image:
    if master.size == (size, size):
        return master.copy()
    return master.resize((size, size), Image.Resampling.LANCZOS)


def generate_all_icons() -> None:
    """从 SVG 源文件生成 Tauri 与前端所需的全部图标。"""
    if not SVG_SOURCE.exists():
        raise FileNotFoundError(f"未找到 SVG 源文件: {SVG_SOURCE}")

    master = rasterize_svg(SVG_SOURCE, size=1024)

    icons_dir = ROOT / "src-tauri" / "icons"
    os.makedirs(icons_dir, exist_ok=True)

    sizes = {
        "32x32.png": 32,
        "128x128.png": 128,
        "128x128@2x.png": 256,
        "256x256.png": 256,
        "256x256@2x.png": 512,
        "512x512.png": 512,
        "icon.png": 512,
        "Square30x30Logo.png": 30,
        "Square44x44Logo.png": 44,
        "Square71x71Logo.png": 71,
        "Square89x89Logo.png": 89,
        "Square107x107Logo.png": 107,
        "Square142x142Logo.png": 142,
        "Square150x150Logo.png": 150,
        "Square284x284Logo.png": 284,
        "Square310x310Logo.png": 310,
        "StoreLogo.png": 50,
    }

    for filename, size in sizes.items():
        filepath = icons_dir / filename
        resize_icon(master, size).save(filepath, "PNG")
        print(f"OK {filepath.relative_to(ROOT)}")

    # 多分辨率 Windows ICO（以最大尺寸作为基底，确保全部尺寸嵌入）
    ico_sizes = [(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]
    ico_path = icons_dir / "icon.ico"
    resize_icon(master, 256).save(ico_path, format="ICO", sizes=ico_sizes)
    print(f"OK {ico_path.relative_to(ROOT)}")

    # macOS ICNS
    icns_path = icons_dir / "icon.icns"
    resize_icon(master, 512).save(icns_path, format="ICNS")
    print(f"OK {icns_path.relative_to(ROOT)}")

    # 前端 public favicon
    public_dir = ROOT / "frontend" / "public"
    os.makedirs(public_dir, exist_ok=True)
    shutil.copyfile(SVG_SOURCE, public_dir / "favicon.svg")
    resize_icon(master, 256).save(public_dir / "favicon.png", "PNG")
    resize_icon(master, 64).save(
        public_dir / "favicon.ico",
        format="ICO",
        sizes=[(16, 16), (32, 32), (48, 48)],
    )
    print("OK frontend/public/favicon.{svg,png,ico}")


if __name__ == "__main__":
    generate_all_icons()
