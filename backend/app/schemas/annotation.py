from datetime import datetime
from pydantic import BaseModel, Field, ConfigDict, model_validator

class AnnotationCreate(BaseModel):
    dataset_id: int
    class_name: str = Field(min_length=1, max_length=120)
    x_min: float = Field(ge=0, le=1)
    y_min: float = Field(ge=0, le=1)
    x_max: float = Field(gt=0, le=1)
    y_max: float = Field(gt=0, le=1)

    @model_validator(mode="after")
    def validate_box(self):
        if self.x_max <= self.x_min or self.y_max <= self.y_min:
            raise ValueError("Bounding box must have positive width and height.")
        return self

class AnnotationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    dataset_id: int
    class_name: str
    x_min: float
    y_min: float
    x_max: float
    y_max: float
    created_at: datetime
