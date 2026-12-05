from pathlib import Path
import cv2

from app.services.ai_detection_service import detect_objects

image_path = (
    Path(__file__).resolve().parents[1]
    / "storage"
    / "uploads"
    / "221a98cedf884769b75e44b55f66cc06.png"
)

print("\n===== REAL IMAGE DETECTION TEST =====")

image = cv2.imread(str(image_path))

if image is None:
    raise RuntimeError(f"Cannot read image: {image_path}")

print("Image:", image_path.name)
print("Dimensions:", image.shape[1], "x", image.shape[0])

results = detect_objects(image_path)

print("Detections:", len(results))

for index, result in enumerate(results, start=1):
    print(
        f"{index}. {result['class_name']} | "
        f"Confidence: {result['confidence']} | "
        f"Box: ({result['x_min']}, {result['y_min']}, "
        f"{result['x_max']}, {result['y_max']})"
    )

