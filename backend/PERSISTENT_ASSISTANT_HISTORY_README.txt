INDUSTRIA AI — Persistent Assistant History (Backend Update)

What changed:
- Added assistant_conversations and assistant_messages database tables.
- Conversations are scoped to the authenticated user.
- Existing POST /api/v1/assistant/chat now saves both the user's message and assistant reply.
- Added conversation list, create, open, rename, delete, and clear-all endpoints.

API endpoints (all require the existing Bearer token):
GET    /api/v1/assistant/conversations
POST   /api/v1/assistant/conversations              {"title": "New chat"}
GET    /api/v1/assistant/conversations/{id}
PATCH  /api/v1/assistant/conversations/{id}         {"title": "Renamed chat"}
DELETE /api/v1/assistant/conversations/{id}
DELETE /api/v1/assistant/conversations
POST   /api/v1/assistant/chat                      accepts optional conversation_id

Database:
- Uses the existing SQLAlchemy engine and DATABASE_URL.
- The existing startup Base.metadata.create_all() creates the two new tables on startup.
- Existing records and tables are not intentionally modified.
- For production, use Alembic migrations rather than relying on create_all for future schema changes.

Important:
The backend is updated, but the visible chat-history sidebar/buttons still need to be connected in the frontend.
This ZIP does not include frontend changes.
