
import numpy as np
import pytest

from app.services.ai_detection_service import (
    detect_objects,
    _nms,
)


@pytest.mark.parametrize("confidence", [0, -0.1, 1.1])
def test_rejects_invalid_confidence_threshold(confidence):
    with pytest.raises(ValueError):
        detect_objects("unused.jpg", confidence_threshold=confidence)


@pytest.mark.parametrize("iou", [0, -0.1, 1.1])
def test_rejects_invalid_iou_threshold(iou):
    with pytest.raises(ValueError):
        detect_objects("unused.jpg", iou_threshold=iou)


def test_rejects_unreadable_image(tmp_path):
    image_path = tmp_path / "invalid.jpg"
    image_path.write_text("not a valid image")

    with pytest.raises(ValueError, match="Could not read"):
        detect_objects(image_path)


def test_nms_suppresses_overlapping_boxes():
    boxes = np.array([
        [0, 0, 10, 10],
        [1, 1, 9, 9],
        [20, 20, 30, 30],
    ], dtype=np.float32)

    scores = np.array([0.9, 0.8, 0.7])

    kept = _nms(boxes, scores, 0.5)

    assert kept == [0, 2]
