from pathlib import Path
from PIL import Image
import numpy as np

from app.services.ai_detection_service import (
    _get_session,
    _letterbox,
    COCO_CLASSES,
)

path = Path("backend/test-image-preview.png")

with Image.open(path) as im:
    print("\n===== IMAGE DETAILS =====")
    print("Dimensions:", im.size)
    print("Format:", im.format)
    print("Mode:", im.mode)
    print("Metadata:", im.info)

image = np.array(Image.open(path).convert("RGB"))
import cv2

image = cv2.cvtColor(image, cv2.COLOR_RGB2BGR)

padded, scale, pad_x, pad_y = _letterbox(image)
rgb = cv2.cvtColor(padded, cv2.COLOR_BGR2RGB)

tensor = rgb.astype(np.float32) / 255.0
tensor = np.transpose(tensor, (2, 0, 1))[None, ...]

session = _get_session()
output = session.run(["predictions"], {"images": tensor})[0]

predictions = output[0].T
scores = predictions[:, 4:]

class_ids = np.argmax(scores, axis=1)
confidence = np.max(scores, axis=1)

order = np.argsort(confidence)[::-1][:15]

print("\n===== TOP RAW PREDICTIONS =====")

for rank, index in enumerate(order, 1):
    print(
        rank,
        COCO_CLASSES[int(class_ids[index])],
        round(float(confidence[index]), 5),
        "Raw box:",
        np.round(predictions[index, :4], 2).tolist(),
    )

print("\n===== PREPROCESSING DETAILS =====")
print("Input tensor:", tensor.shape)
print("Scale:", scale)
print("Padding:", pad_x, pad_y)
print("Tensor min/max:", float(tensor.min()), float(tensor.max()))

