
# INDUSTRIA AI - System Architecture

INDUSTRIA AI is an open-source industrial data annotation and quality intelligence prototype.

## Architecture Overview

```mermaid
flowchart TD
    U["User"] --> FE["Frontend - Cloudflare Pages"]
    FE --> API["FastAPI Backend"]
    
    API --> AUTH["Authentication and API Security"]
    API --> DB["Supabase PostgreSQL"]
    API --> STORAGE["Supabase Storage"]

    API --> DATA["Dataset Management"]
    DATA --> ANALYSIS["Sensor CSV Analysis"]
    DATA --> ANNOTATION["Image and Video Annotation"]

    ANNOTATION --> YOLO["YOLOv8n ONNX Runtime"]
    ANALYSIS --> QA["Data Quality Checks"]

    API --> AI["AI Assistant Service"]
    AI --> OR["OpenRouter API"]

    QA --> DB
    ANNOTATION --> DB
    AI --> DB
```

## Main Components

| Component | Technology | Responsibility |
|---|---|---|
| Frontend | HTML, CSS, JavaScript | User interface |
| Backend | Python, FastAPI | API and application logic |
| Database | Supabase PostgreSQL | Structured data storage |
| File Storage | Supabase Storage | Dataset file storage |
| Object Detection | YOLOv8n ONNX | General object detection |
| Model Runtime | ONNX Runtime | Model inference |
| Sensor Analysis | Python data processing | CSV analysis and quality checks |
| AI Assistant | OpenRouter | AI-powered assistance |
| Frontend Hosting | Cloudflare Pages | Public frontend deployment |
| Backend Connectivity | Cloudflare Tunnel | Public access to local backend |

## Data Flow

1. Users access the application through the web frontend.
2. The frontend communicates with the FastAPI backend.
3. The backend authenticates users and processes requests.
4. Dataset files are stored in Supabase Storage.
5. Dataset metadata and application records are stored in PostgreSQL.
6. Image annotation uses the YOLOv8n ONNX model.
7. Sensor datasets undergo analysis and data quality checks.
8. The AI assistant communicates through OpenRouter.

## Current Deployment Limitation

The frontend is hosted on Cloudflare Pages. The backend currently runs on the developer's computer and is exposed through a Cloudflare Quick Tunnel. Backend availability therefore depends on the computer, internet connection, backend process, and tunnel remaining active.

## Model Limitation

The current YOLOv8n model is a general COCO object detector. It is not an industrial defect detection model and has not been validated for safety-critical inspection.
