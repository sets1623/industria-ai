# Architecture Overview

INDUSTRIA AI uses a modular architecture.

Frontend -> FastAPI API -> Services -> Database / Storage / AI Engine.

Core domains:
- Workspaces and projects
- Datasets and uploads
- Annotation tasks
- Human review and quality
- AI-assisted suggestions
- Exports and dataset versioning

All private resources must be protected by server-side authorization.
