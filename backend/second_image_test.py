from pathlib import Path
from app.services.ai_detection_service import detect_objects

image_path = Path("backend/test-image-preview.png")

print("\n===== SECOND IMAGE DETECTION TEST =====")
print("Image:", image_path)

results = detect_objects(
    image_path,
    confidence_threshold=0.10,
)

print("Detections:", len(results))

for index, item in enumerate(results[:15], start=1):
    print(
        f"{index}. {item['class_name']} | "
        f"Confidence: {item['confidence']} | "
        f"Box: "
        f"({item['x_min']}, {item['y_min']}, "
        f"{item['x_max']}, {item['y_max']})"
    )

