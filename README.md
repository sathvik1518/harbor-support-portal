# Harbor Help Center — Customer Support Portal

Customers submit tickets, attach files and track status. Support **agents** (human staff) answer tickets and manage the queue. Admins also manage users. A CMS-managed FAQ and knowledge base is public.

**Live demo:** https://harbor-support-portal.vercel.app (use the demo sign-in buttons on the login page)

**Stack:** React (Vite, React Router) · FastAPI · PostgreSQL (SQLAlchemy) · JWT + role-based access control · Playwright end-to-end tests

## Roles

| Role | Can do |
|---|---|
| Customer | Register, open tickets, attach files, reply, close own ticket, see only own tickets |
| Agent | Everything in the queue: view all tickets, assign, change status/priority, reply, write internal notes, manage FAQ/KB content |
| Admin | Agent rights + change user roles |

## Run it (Windows, PowerShell)

Needs Python 3.11+, Node 18+, Docker Desktop.

```
# 1. Database (PostgreSQL on port 5433)
docker compose up -d
docker compose exec db psql -U portal -d support_portal -c "create database support_portal_test"   # first time only

# 2. Backend  → http://localhost:8000/docs
cd backend
pip install -r requirements-dev.txt
python -m uvicorn main:app --port 8000

# 3. Frontend → http://localhost:5173   (new terminal)
cd frontend
npm install
npm run dev
```

Demo logins (password `Passw0rd!`): `customer@example.com`, `agent@example.com`, `admin@example.com`.
Tables and demo data are created automatically on first start.

## Tests

```
cd backend && python -m pytest tests -q      # 13 API tests (own test database, never touches demo data)
python -m pytest e2e -q                      # browser end-to-end test; needs steps 1–3 running
```

The browser test drives the real UI: public pages → register → ticket with upload → blocked file type → agent assigns, internal note, public reply, resolves → agent publishes a FAQ → customer sees reply (not the note) and the FAQ → admin roles page.

## Security design

- **Passwords:** bcrypt hashes; never returned by the API.
- **JWT:** signed, 60-minute expiry. The role is re-read from the database on every request, so a role change applies at once.
- **RBAC:** `require_roles(...)` dependency on every staff/admin route. Customers asking for someone else's ticket or file get **404** (ids don't leak). Registration always creates a `customer`; the role can't be sent by the client.
- **Internal notes** are filtered out on the server for customers, not just hidden in the UI.
- **Upload validation (server side):** extension allow-list (png, jpg, pdf, docx, txt) → size limit (5 MB, read in chunks) → magic-number check so a renamed program fails → filename sanitised (no `../`) → stored under a random name outside any public folder → downloaded as an attachment with `nosniff`. Max 10 files per ticket. The browser repeats the checks only for friendlier messages.
- **XSS:** CMS text is rendered by React as text; no `dangerouslySetInnerHTML`.
- **Atomic status change:** an automatic status change on reply is a conditional `UPDATE`, so it can't overwrite an agent's change made at the same moment.

## Data model

```
users 1──* tickets (customer_id)      users 1──* tickets (assignee_id, optional)
tickets 1──* comments (internal flag) tickets 1──* attachments
users 1──* comments                   users 1──* articles (kind = faq | article, published flag)
```

## Known limits (honest list)

- No password reset, email notifications or login rate limiting.
- Uploads are stored on local disk; production would use object storage plus antivirus scanning.
- Tables are created with `create_all`; a production system would use Alembic migrations.
- JWT is kept in `localStorage`; an httpOnly cookie would be safer against XSS.
