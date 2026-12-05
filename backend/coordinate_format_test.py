from pathlib import Path
import cv2
import numpy as np

from app.services.ai_detection_service import (
    _get_session,
    _letterbox,
    COCO_CLASSES,
)

path = Path("backend/test-image-preview.png")

image = cv2.imread(str(path))
padded, scale, pad_x, pad_y = _letterbox(image)

rgb = cv2.cvtColor(padded, cv2.COLOR_BGR2RGB)
tensor = rgb.astype(np.float32) / 255.0
tensor = np.transpose(tensor, (2, 0, 1))[None, ...]

session = _get_session()
output = session.run(["predictions"], {"images": tensor})[0]

predictions = output[0].T

boxes = predictions[:, :4]
scores = predictions[:, 4:]

class_ids = np.argmax(scores, axis=1)
confidence = np.max(scores, axis=1)

print("\n===== RAW COORDINATE RANGES =====")

for i, name in enumerate(["Coordinate 1", "Coordinate 2", "Coordinate 3", "Coordinate 4"]):
    print(
        name,
        "| min:", float(boxes[:, i].min()),
        "| max:", float(boxes[:, i].max()),
        "| mean:", float(boxes[:, i].mean()),
    )

print("\n===== TOP FIVE BOXES: RAW FORMAT =====")

for index in np.argsort(confidence)[::-1][:5]:
    print(
        "Class:", COCO_CLASSES[int(class_ids[index])],
        "| Score:", round(float(confidence[index]), 5),
        "| Values:", np.round(boxes[index], 3).tolist(),
    )

print("\n===== COORDINATE INTERPRETATION CHECK =====")

for index in np.argsort(confidence)[::-1][:5]:
    a, b, c, d = boxes[index]

    # Interpretation A: center_x, center_y, width, height
    center_box = (a-c/2, b-d/2, a+c/2, b+d/2)

    # Interpretation B: x_min, y_min, x_max, y_max
    corner_box = (a, b, c, d)

    print("\nConfidence:", round(float(confidence[index]), 5))
    print("Center format:", np.round(center_box, 2).tolist())
    print("Corner format:", np.round(corner_box, 2).tolist())

print("\n===== MODEL OUTPUT CHECK =====")
print("Output shape:", output.shape)
print("Finite values:", bool(np.isfinite(output).all()))

