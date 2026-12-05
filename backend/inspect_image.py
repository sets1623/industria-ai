from pathlib import Path
from PIL import Image, ImageStat
import cv2

from app.services.ai_detection_service import detect_objects

image_path = Path("storage/uploads/221a98cedf884769b75e44b55f66cc06.png")

print("\n===== IMAGE INFORMATION =====")

im = Image.open(image_path).convert("RGB")

print("Format:", Image.open(image_path).format)
print("Dimensions:", im.size)
print("Colour mode:", im.mode)
print("Average RGB:", tuple(round(v, 2) for v in ImageStat.Stat(im).mean))
print("Image extrema:", ImageStat.Stat(im).extrema)

print("\n===== IMAGE CONTENT SAMPLE =====")

small = im.resize((8, 8))
pixels = list(small.getdata())

for row in range(8):
    print(pixels[row * 8:(row + 1) * 8])

print("\n===== YOLO PREDICTIONS =====")

results = detect_objects(image_path)

print("Total detections:", len(results))

for result in results:
    print(result)

print("\n===== IMAGE FILE SIZE =====")
print(round(image_path.stat().st_size / 1024, 2), "KB")
