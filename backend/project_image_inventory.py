import os
from pathlib import Path
from PIL import Image

root = Path.cwd()

skip = {
    ".venv", "node_modules", ".git",
    "__pycache__", "site-packages"
}

extensions = {".png", ".jpg", ".jpeg", ".bmp", ".webp"}

print("\n===== PROJECT IMAGE INVENTORY =====")

found = 0

for current, dirs, files in os.walk(root):
    dirs[:] = [
        d for d in dirs
        if d not in skip
    ]

    for filename in files:
        path = Path(current) / filename

        if path.suffix.lower() not in extensions:
            continue

        try:
            with Image.open(path) as im:
                print(
                    f"{path.relative_to(root)} | "
                    f"{im.width}x{im.height} | "
                    f"{path.stat().st_size:,} bytes"
                )
                found += 1

                if found >= 50:
                    break
        except Exception:
            pass

    if found >= 50:
        break

print("\nTotal images listed:", found)
