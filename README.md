# INDUSTRIA AI

**From Industrial Data to Trusted AI.**

Universal Industrial Data Annotation & Quality Intelligence Platform.

[![Live Demo](https://img.shields.io/badge/Live-Demo-blue)](https://industria-ai.pages.dev/)
[![License: Apache 2.0](https://img.shields.io/badge/License-Apache%202.0-green.svg)](LICENSE)

**Live Application:** https://industria-ai.pages.dev/
**GitHub Repository:** https://github.com/sets1623/industria-ai

## Overview

INDUSTRIA AI is an open-source prototype designed to transform industrial images, videos and sensor datasets into structured, AI-ready data.

It combines AI-assisted annotation, dataset analysis, quality checks and human review in a unified web platform.

The project focuses on industrial applications such as transformers, motors, switchgear, manufacturing inspection, renewable energy and automation.

## Key Features

### Dataset Management
- Create and manage projects.
- Upload and organize datasets.
- Support for images, videos, sensor CSV files and documents.
- Database-backed dataset management.

### AI-Assisted Annotation
- YOLOv8n ONNX-based object detection.
- Automatic image annotation suggestions.
- Manual annotation editing and saving.
- YOLO-format dataset export.

**Important:** The current YOLOv8n model is a general COCO object detector, not a specialized industrial defect detection model.

### Dataset Intelligence
- Dataset analysis and quality scoring.
- Missing-value and duplicate checks.
- Sensor-data validation.
- Statistical anomaly indicators.
- Engineering-limit validation where configured.

Statistical anomalies are review indicators, not automatic diagnoses of equipment faults.

### AI Assistant
- AI-powered conversational assistance.
- Dataset-aware context for supported workflows.
- OpenRouter model integration.

### Security
- User authentication.
- Protected API endpoints.
- Server-side authorization.
- Configurable CORS restrictions.
- Rate limiting for authentication endpoints.
- Private Supabase storage configuration.

## Technology Stack

| Component | Technology |
|---|---|
| Frontend | HTML, CSS, JavaScript |
| Backend | Python, FastAPI |
| Database | PostgreSQL, Supabase |
| Storage | Supabase Storage |
| AI Integration | OpenRouter |
| Object Detection | YOLOv8n ONNX |
| Data Processing | NumPy, Pandas, scikit-learn |
| Computer Vision | OpenCV, ONNX Runtime |
| Deployment | Cloudflare Pages, Cloudflare Tunnel |

## Architecture

```text
                 INDUSTRIA AI
                       |
          +------------+------------+
          |                         |
      Frontend                  Backend
   Cloudflare Pages           FastAPI
          |                         |
          +------------ API --------+
                                    |
                    +---------------+---------------+
                    |               |               |
                 Supabase       AI Services      Storage
                 Database       OpenRouter       Supabase
                                YOLO ONNX
```

**Detailed architecture:** [View System Architecture](docs/architecture/system-architecture.md)

## Live Demo

Visit: https://industria-ai.pages.dev/

The frontend is publicly accessible. The current backend uses a Cloudflare Quick Tunnel connected to the developer's computer.

**Availability note:** The backend requires the host computer, internet connection and tunnel process to remain active. The Quick Tunnel URL may change after restarting the tunnel.

## Local Development

### Requirements

- Python 3.12
- Git
- Node.js (for optional frontend tooling)
- Supabase project
- OpenRouter API key for AI assistant functionality

### Clone the Repository

```bash
git clone https://github.com/sets1623/industria-ai.git
cd industria-ai
```

### Create a Virtual Environment

Windows PowerShell:

```powershell
python -m venv backend/.venv
```

### Activate Environment

```powershell
.\backend\.venv\Scripts\Activate.ps1
```

### Install Dependencies

```powershell
pip install -r backend/requirements.txt
```

### Configure Environment

Create a local `.env` file using `.env.example` as a reference.

Configure the required database, application security, storage and AI provider settings.

Never commit `.env` files, passwords, API keys or service-role credentials.

### Run the Backend

```powershell
python -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
```

Backend health endpoint:

```text
http://127.0.0.1:8000/health
```

## Testing

Run the automated test suite:

```powershell
.\backend\.venv\Scripts\python.exe -m pytest -q
```

## Project Structure

```text
industria-ai/
├── ai_engine/
├── annotation/
├── backend/
├── database/
├── docs/
├── frontend/
├── quality/
├── scripts/
├── security/
├── storage/
├── tests/
├── .env.example
├── .gitignore
├── LICENSE
├── Makefile
├── pyproject.toml
└── README.md
```

## Current Development Status

INDUSTRIA AI is an actively developed public prototype.

Implemented capabilities include:
- Project and dataset management.
- Image and video upload workflows.
- Sensor CSV analysis.
- AI assistant integration.
- AI-assisted object detection.
- Manual annotation and YOLO export.
- Database and cloud storage integration.
- Authentication and security controls.

Further development is focused on industrial-specific AI models, real-world validation, expanded QA workflows, monitoring and deployment reliability.

## Limitations

- Current object detection uses a general-purpose COCO model.
- Industrial defect detection requires specialized datasets and models.
- Statistical anomaly indicators require engineering review.
- Backend availability depends on the current tunnel host.
- This prototype has not yet been validated as a safety-critical industrial inspection system.

## Roadmap

- [ ] Industrial-specific object detection.
- [ ] Advanced sensor anomaly intelligence.
- [ ] Expanded annotation formats.
- [ ] Enhanced review and collaboration workflows.
- [ ] Monitoring and backup automation.
- [ ] Real-world industrial pilot testing.
- [ ] More reliable independent backend hosting.

## Contributing

Contributions, feedback and suggestions are welcome.

Please open an issue to discuss proposed changes before submitting major contributions.

## License

This project is licensed under the Apache License 2.0. See [LICENSE](LICENSE) for details.

---

**INDUSTRIA AI — From Industrial Data to Trusted AI.**