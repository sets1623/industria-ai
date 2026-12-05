from datetime import datetime
from pydantic import BaseModel, ConfigDict

class DatasetResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    project_id: int
    name: str
    original_filename: str
    data_type: str
    content_type: str
    file_size: int
    description: str
    created_at: datetime
