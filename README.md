CVTS Service Desk
A multi-tenant IT Service Management (ITSM) platform — an in-house replacement for Freshservice, built for CVTS and designed to support additional subscribing organisations.

Status: Active development. Core ticket workflow, transactional email, and AI ticket-assist backend are verified working. The AI assist frontend panel is not yet built.

Stack
Layer	Technology
API	FastAPI 0.165 · async SQLAlchemy 2.1 · Pydantic 2.14 · Python 3.12
Web	React 18 · Vite 6 · Tailwind CSS · @dnd-kit (drag-and-drop board)
Data	PostgreSQL 16 (Supabase local stack)
Auth	Supabase Auth (ES256 / HS256 JWT)
Email	SMTP (local dev via Mailpit); Resend API supported
AI	Provider-agnostic: disabled / openai / anthropic / ollama (local, free)
Feature status
Area	Status
Authentication (Supabase JWT, roles)	✅ Working
Tickets — CRUD, workflow, 8 statuses, SLA, activity timeline	✅ Working
Drag-and-drop board — 5 columns, transition-guarded, ReasonModal	✅ Built
Transactional email — SMTP → Mailpit	✅ Verified end-to-end
Knowledge base — draft → review → published → retired, versioned, audiences	✅ Working
Service requests — submission, approval, fulfilment	✅ Working
Customers, groups, catalogue, audit log	✅ Working
AI ticket-assist — backend	✅ Built and verified
AI ticket-assist — frontend panel	❌ Not yet built
assistant_suggestions persistence table	❌ Not yet created
AI ticket assist (in progress)
The backend is complete and verified. A staff member requests assistance for a ticket; the backend loads it securely, retrieves relevant context, and returns a structured troubleshooting suggestion. Nothing on the ticket is changed — the endpoint is read-only and writes only an audit row.

Endpoint: POST /tickets/{ticket_id}/suggest — staff-only, returns:

json
{
  "summary": "...",
  "likely_cause": "...",
  "steps": ["...", "..."],
  "kb_articles": [{ "article_id": "...", "title": "..." }],
  "similar_tickets": [{ "ticket_id": "...", "reference": "1003", "title": "...", "resolution_summary": "..." }],
  "draft_reply": "...",
  "provider": "ollama",
  "model": "llama3.2"
}
Context assembly (app/services/retrieval.py):

Ticket fields (title, description, priority, impact, urgency, requester)

Recent activity (public replies + internal notes — staff caller)

Published KB articles matching the ticket's keywords, respecting audience rules (everyone, internal, and customer_specific scoped to the ticket's customer)

Similar resolved tickets in the same tenant, keyword-matched

Provider client (app/services/assistant.py) mirrors the EMAIL_PROVIDER pattern: disabled (returns None, endpoint responds 503), openai, anthropic, or ollama (local, zero-cost). All calls use httpx; no SDK dependency. Provider errors are logged and never raised to the caller.

Zero-cost path: set ASSISTANT_PROVIDER=ollama and ASSISTANT_MODEL=llama3.2 with Ollama running locally. Ticket data never leaves the machine.

Repository layout
text
cvts-service-desk/
├── apps/
│   ├── api/                         # FastAPI backend
│   │   ├── app/
│   │   │   ├── auth.py              # JWT verification, CurrentUser
│   │   │   ├── permissions.py       # Role gates (require_staff, require_admin)
│   │   │   ├── config.py            # pydantic-settings
│   │   │   ├── main.py              # App + router registration
│   │   │   ├── models/              # SQLAlchemy models
│   │   │   ├── routers/             # tickets, service_requests, knowledge, …
│   │   │   ├── schemas/             # Pydantic response/request models
│   │   │   └── services/
│   │   │       ├── workflow.py      # Ticket state machine
│   │   │       ├── notifications.py # Email builders + send_email
│   │   │       ├── retrieval.py     # AI context gathering
│   │   │       └── assistant.py     # AI provider client
│   │   ├── migrations/              # Raw SQL migrations (0001–…)
│   │   └── pyproject.toml
│   └── web/                         # React frontend
│       ├── src/
│       │   ├── components/
│       │   │   ├── ui/              # ReasonModal, TicketFilters, …
│       │   │   └── tickets/         # TicketBoard, TicketCard, StatusColumn
│       │   ├── lib/                 # api client, workflow constants, format
│       │   └── pages/               # agent / customer / shared / admin
│       └── package.json
└── README.md
Local setup
Prerequisites: Python 3.12, Node 22, Docker, Supabase CLI.

1. Start Supabase
bash
supabase start
Ports: 54321 (Kong API), 54322 (Postgres), 54323 (Studio), 54324 (Mailpit UI for Supabase Auth).

2. Configure the API
bash
cd apps/api
python -m venv .venv
.\.venv\Scripts\Activate.ps1     # Windows
# source .venv/bin/activate      # macOS/Linux
pip install -e .
Create apps/api/.env (copy from .env.example and fill in):

dotenv
APP_ENV=local
APP_CORS_ORIGINS=http://localhost:5173
APP_WEB_URL=http://localhost:5173

DATABASE_URL=postgresql+asyncpg://postgres:postgres@127.0.0.1:54322/postgres
SUPABASE_URL=http://127.0.0.1:54321
SUPABASE_SERVICE_KEY=<from `supabase status`>
SUPABASE_JWT_SECRET=<from `supabase status`>

# Email (local Mailpit)
EMAIL_PROVIDER=smtp
EMAIL_FROM=servicedesk@cvts.local
SMTP_HOST=127.0.0.1
SMTP_PORT=1025
SMTP_USE_TLS=false
SMTP_USERNAME=
SMTP_PASSWORD=

# AI assist (zero-cost local provider)
ASSISTANT_PROVIDER=disabled
ASSISTANT_MODEL=gpt-4o-mini
OPENAI_API_KEY=
OLLAMA_URL=http://127.0.0.1:11434
Never commit .env — it contains the service key and JWT secret. .gitignore excludes it.

3. Start the API
bash
cd apps/api
python -m uvicorn app.main:app --reload
API at http://127.0.0.1:8000 · docs at /docs.

4. Start the web app
bash
cd apps/web
npm install
npm run dev
Web at http://localhost:5173.

5. Start Mailpit (for app transactional email)
bash
docker run -d --name mailpit -p 1025:1025 -p 8025:8025 axllent/mailpit
UI at http://localhost:8025. Supabase's own Mailpit (Auth emails — password resets, magic links) is at http://localhost:54324.

Verification
Email delivery — create a ticket with a requester email, or resolve a ticket. Expect an email in Mailpit (http://localhost:8025) with subject [Ticket #…] ….

AI assist (backend) — with ASSISTANT_PROVIDER=disabled, the endpoint returns 503 AI assist is not configured. With ASSISTANT_PROVIDER=ollama and ollama serve running:

powershell
$token = "<staff bearer token from browser>"
curl.exe -X POST "http://127.0.0.1:8000/tickets/<ticket_uuid>/suggest" `
  -H "Authorization: Bearer $token" -H "Content-Type: application/json"
Expect a 200 with the suggestion JSON. Staff-only — a customer token returns 403.

Drag-and-drop board — open /agent/tickets → Board toggle. Drag a card between columns. Resolved, Waiting, and Cancelled drops open a modal for the required reason/summary. Invalid transitions (per app/services/workflow.py) are rejected client-side.

Known limitations
ticket.reference is integer in the database (not string); frontend helpers must coerce for display.

Knowledge retrieval uses ILIKE keyword matching — no tsvector index yet. Swap in when volume warrants.

similar_tickets is empty on low-volume tenants until resolved tickets with matching keywords exist.

No rate limit on POST /tickets/{id}/suggest.

AI suggestions are not persisted (audit row only); the assistant_suggestions table is not yet created.

The AI assist frontend panel is not yet built — the endpoint is API-only.

Roadmap
AI assist frontend panel (drag ticket onto panel → suggestion)

assistant_suggestions migration + 👍/👎 feedback loop

Postgres tsvector full-text search for KB and similar-ticket retrieval

Rate limiting on AI endpoints

Email intake channel

Reporting and SLA dashboards

Security notes
Every record lookup is tenant-scoped and role-checked server-side (require_tenant, require_staff, require_admin).

_get_ticket_for_user gates all ticket access: tenant match, customer-manager scope, requester-own-ticket, and internal-activity exclusion for customers.

Internal notes and unpublished knowledge are never returned to requesters.

.env files and .venv/, node_modules/, __pycache__/, dist/, build/ are excluded from version control.

AI provider calls are staff-only; ticket data is only sent to the configured provider (use ollama to keep it fully local).

License
Internal — CVTS. Not for public distribution.
