from pathlib import Path
from threading import Lock

import cv2
import numpy as np
import onnxruntime as ort


MODEL_PATH = (
    Path(__file__).resolve().parents[2]
    / "models"
    / "pretrained"
    / "yolov8n.onnx"
)

INPUT_SIZE = 640
CONFIDENCE_THRESHOLD = 0.25
IOU_THRESHOLD = 0.45
MAX_DETECTIONS = 100

COCO_CLASSES = [
    "person", "bicycle", "car", "motorcycle", "airplane",
    "bus", "train", "truck", "boat", "traffic light",
    "fire hydrant", "stop sign", "parking meter", "bench",
    "bird", "cat", "dog", "horse", "sheep", "cow",
    "elephant", "bear", "zebra", "giraffe", "backpack",
    "umbrella", "handbag", "tie", "suitcase", "frisbee",
    "skis", "snowboard", "sports ball", "kite", "baseball bat",
    "baseball glove", "skateboard", "surfboard", "tennis racket",
    "bottle", "wine glass", "cup", "fork", "knife", "spoon",
    "bowl", "banana", "apple", "sandwich", "orange", "broccoli",
    "carrot", "hot dog", "pizza", "donut", "cake", "chair",
    "couch", "potted plant", "bed", "dining table", "toilet",
    "tv", "laptop", "mouse", "remote", "keyboard", "cell phone",
    "microwave", "oven", "toaster", "sink", "refrigerator",
    "book", "clock", "vase", "scissors", "teddy bear",
    "hair drier", "toothbrush",
]

_session = None
_session_lock = Lock()


def _get_session():
    global _session

    if _session is None:
        with _session_lock:
            if _session is None:
                if not MODEL_PATH.is_file():
                    raise FileNotFoundError(
                        f"YOLO model not found: {MODEL_PATH}"
                    )

                options = ort.SessionOptions()
                options.intra_op_num_threads = 2
                options.inter_op_num_threads = 1

                _session = ort.InferenceSession(
                    str(MODEL_PATH),
                    sess_options=options,
                    providers=["CPUExecutionProvider"],
                )

                input_shape = _session.get_inputs()[0].shape

                if input_shape != [1, 3, 640, 640]:
                    raise RuntimeError(
                        f"Unexpected model input shape: {input_shape}"
                    )

    return _session


def _letterbox(image):
    height, width = image.shape[:2]

    scale = min(
        INPUT_SIZE / width,
        INPUT_SIZE / height,
    )

    new_width = round(width * scale)
    new_height = round(height * scale)

    resized = cv2.resize(
        image,
        (new_width, new_height),
        interpolation=cv2.INTER_LINEAR,
    )

    pad_x = (INPUT_SIZE - new_width) / 2
    pad_y = (INPUT_SIZE - new_height) / 2

    left = round(pad_x - 0.1)
    right = round(pad_x + 0.1)
    top = round(pad_y - 0.1)
    bottom = round(pad_y + 0.1)

    padded = cv2.copyMakeBorder(
        resized,
        top,
        bottom,
        left,
        right,
        cv2.BORDER_CONSTANT,
        value=(114, 114, 114),
    )

    return padded, scale, left, top


def _iou(box, boxes):
    x1 = np.maximum(box[0], boxes[:, 0])
    y1 = np.maximum(box[1], boxes[:, 1])
    x2 = np.minimum(box[2], boxes[:, 2])
    y2 = np.minimum(box[3], boxes[:, 3])

    intersection = (
        np.maximum(0, x2 - x1)
        * np.maximum(0, y2 - y1)
    )

    area_box = (
        (box[2] - box[0])
        * (box[3] - box[1])
    )

    area_boxes = (
        (boxes[:, 2] - boxes[:, 0])
        * (boxes[:, 3] - boxes[:, 1])
    )

    union = area_box + area_boxes - intersection

    return intersection / np.maximum(union, 1e-7)


def _nms(boxes, scores, threshold):
    order = np.argsort(scores)[::-1]
    kept = []

    while order.size > 0:
        current = order[0]
        kept.append(current)

        if order.size == 1:
            break

        remaining = order[1:]
        overlaps = _iou(boxes[current], boxes[remaining])

        order = remaining[overlaps <= threshold]

    return kept


def detect_objects(
    image_path: str | Path,
    confidence_threshold: float = CONFIDENCE_THRESHOLD,
    iou_threshold: float = IOU_THRESHOLD,
):
    if not 0 < confidence_threshold <= 1:
        raise ValueError("Confidence threshold must be between 0 and 1.")

    if not 0 < iou_threshold <= 1:
        raise ValueError("IoU threshold must be between 0 and 1.")

    image_path = Path(image_path)

    image = cv2.imread(str(image_path))

    if image is None:
        raise ValueError("Could not read the supplied image.")

    original_height, original_width = image.shape[:2]

    padded, scale, pad_x, pad_y = _letterbox(image)

    rgb = cv2.cvtColor(padded, cv2.COLOR_BGR2RGB)

    tensor = (
        rgb.astype(np.float32) / 255.0
    )

    tensor = np.transpose(tensor, (2, 0, 1))
    tensor = np.expand_dims(tensor, axis=0)

    session = _get_session()

    output = session.run(
        ["predictions"],
        {"images": tensor},
    )[0]

    predictions = output[0].T

    if predictions.shape[1] != 84:
        raise RuntimeError(
            f"Unexpected YOLO output shape: {predictions.shape}"
        )

    boxes_xywh = predictions[:, :4]
    class_scores = predictions[:, 4:]

    class_ids = np.argmax(class_scores, axis=1)
    scores = np.max(class_scores, axis=1)

    valid = scores >= confidence_threshold

    boxes_xywh = boxes_xywh[valid]
    class_ids = class_ids[valid]
    scores = scores[valid]

    if len(scores) == 0:
        return []

    center_x = boxes_xywh[:, 0]
    center_y = boxes_xywh[:, 1]
    widths = boxes_xywh[:, 2]
    heights = boxes_xywh[:, 3]

    boxes = np.column_stack((
        center_x - widths / 2,
        center_y - heights / 2,
        center_x + widths / 2,
        center_y + heights / 2,
    ))

    boxes[:, [0, 2]] = (
        boxes[:, [0, 2]] - pad_x
    ) / scale

    boxes[:, [1, 3]] = (
        boxes[:, [1, 3]] - pad_y
    ) / scale

    boxes[:, [0, 2]] = np.clip(
        boxes[:, [0, 2]], 0, original_width
    )

    boxes[:, [1, 3]] = np.clip(
        boxes[:, [1, 3]], 0, original_height
    )

    results = []

    for class_id in np.unique(class_ids):
        indices = np.where(class_ids == class_id)[0]

        class_boxes = boxes[indices]
        class_scores_subset = scores[indices]

        kept = _nms(
            class_boxes,
            class_scores_subset,
            iou_threshold,
        )

        for index in kept:
            x1, y1, x2, y2 = class_boxes[index]

            if x2 <= x1 or y2 <= y1:
                continue

            results.append({
                "class_name": COCO_CLASSES[int(class_id)],
                "confidence": round(
                    float(class_scores_subset[index]), 4
                ),
                "x_min": round(float(x1 / original_width), 6),
                "y_min": round(float(y1 / original_height), 6),
                "x_max": round(float(x2 / original_width), 6),
                "y_max": round(float(y2 / original_height), 6),
            })

    results.sort(
        key=lambda item: item["confidence"],
        reverse=True,
    )

    return results[:MAX_DETECTIONS]
