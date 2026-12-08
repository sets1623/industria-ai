from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.security import get_current_user
from app.database.session import get_db
from app.models.user import User
from app.services.dataset_service import get_dataset
from app.services.ai_detection_service import detect_objects
from app.services.upload_service import get_file_path


router = APIRouter()


class AIPrediction(BaseModel):
    class_name: str
    confidence: float = Field(ge=0, le=1)
    x_min: float = Field(ge=0, le=1)
    y_min: float = Field(ge=0, le=1)
    x_max: float = Field(ge=0, le=1)
    y_max: float = Field(ge=0, le=1)


class AutoAnnotationResponse(BaseModel):
    dataset_id: int
    model_name: str
    model_scope: str
    prediction_count: int
    predictions: list[AIPrediction]


@router.post(
    "/{dataset_id}/predict",
    response_model=AutoAnnotationResponse,
)
def predict_dataset(
    dataset_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    dataset = get_dataset(db, dataset_id, current_user.id)

    if dataset is None:
        raise HTTPException(
            status_code=404,
            detail="Dataset not found.",
        )

    if dataset.data_type != "image":
        raise HTTPException(
            status_code=415,
            detail="AI object detection is available only for image datasets.",
        )

    try:
        with get_file_path(dataset.stored_filename) as image_path:
            try:
                predictions = detect_objects(image_path)
            except FileNotFoundError:
                raise HTTPException(
                    status_code=503,
                    detail="The YOLO model file is unavailable.",
                )

    except FileNotFoundError:
        raise HTTPException(
            status_code=404,
            detail="Stored image file not found.",
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=422,
            detail=str(exc),
        )
    except Exception:
        raise HTTPException(
            status_code=500,
            detail="AI detection failed. Check the backend logs.",
        )

    return AutoAnnotationResponse(
        dataset_id=dataset_id,
        model_name="YOLOv8n",
        model_scope="COCO 80-class general object detection; not an industrial defect model.",
        prediction_count=len(predictions),
        predictions=predictions,
    )
