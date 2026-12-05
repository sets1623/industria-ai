from pathlib import Path
import cv2
import numpy as np

from app.services.ai_detection_service import (
    _get_session,
    _letterbox,
    COCO_CLASSES,
)

path = Path("storage/uploads/221a98cedf884769b75e44b55f66cc06.png")

image = cv2.imread(str(path))

padded, scale, pad_x, pad_y = _letterbox(image)

rgb = cv2.cvtColor(padded, cv2.COLOR_BGR2RGB)
tensor = rgb.astype(np.float32) / 255.0
tensor = np.transpose(tensor, (2, 0, 1))[None, ...]

session = _get_session()

output = session.run(
    ["predictions"],
    {"images": tensor},
)[0]

predictions = output[0].T

scores = predictions[:, 4:]
class_ids = np.argmax(scores, axis=1)
confidence = np.max(scores, axis=1)

order = np.argsort(confidence)[::-1][:10]

print("\n===== PREPROCESSING =====")
print("Original:", image.shape)
print("Model input:", tensor.shape)
print("Letterbox scale:", scale)
print("Padding:", pad_x, pad_y)
print("Tensor range:", float(tensor.min()), float(tensor.max()))

print("\n===== TOP 10 RAW PREDICTIONS =====")

for rank, index in enumerate(order, start=1):
    class_id = int(class_ids[index])
    print(
        rank,
        COCO_CLASSES[class_id],
        round(float(confidence[index]), 5),
        "Box:",
        np.round(predictions[index, :4], 2).tolist(),
    )

