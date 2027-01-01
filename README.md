# Lemon Code

Lemon Code is an AI-powered developer collaboration and project management SaaS built with Django 5, Django REST Framework, PostgreSQL-ready configuration, Celery + Redis, and a responsive Bootstrap 5 interface with light and dark modes.

**Live demo:** <https://lemon-code.onrender.com> (free Render instance, sleeps after 15 minutes of inactivity — first load can take ~30 s). Demo accounts are listed under [Demo accounts](#demo-accounts-sample-credentials-local-use-only).

## Features

- **Authentication & users** - sign up, login/logout (POST), email verification, resend verification, password reset, profile with avatar, roles Admin / Project Manager / Developer.
- **Dashboard** - total, active, overdue task counts, recent activity, project progress and monthly charts.
- **Projects** - create, update, archive/restore, delete, deadlines, priority, status, team members, search/filter, progress derived from tasks.
- **Tasks** - To Do / In Progress / Review / Done, priorities Low→Critical, assignee, due dates, comments, private attachments (served only through permission-checked downloads), activity timeline, kanban board on the project page.
- **Teams** - create teams, invitations by email with accept/revoke, team-based project access.
- **Code snippets** - Python, Django, JavaScript, SQL, HTML, CSS, Bash with Pygments highlighting, tags, categories, public/private visibility.
- **GitHub integration** - OAuth connect (token kept in server-side session), link repositories to projects, repository info, branches and recent commits, sync, graceful error/rate-limit handling.
- **AI assistant** - explain code, generate task descriptions, debugging steps, project summaries using any OpenAI-compatible provider; automatic local fallback when `AI_API_KEY` is missing or the call fails.
- **Reports** - project completion, developer workload, monthly productivity, overdue tasks, CSV export (UTF-8 BOM, spreadsheet formula-injection guarded).
- **REST API** - token + session auth, per-object permissions, filtering/search/ordering, pagination, throttling, Swagger & ReDoc at `/api/docs/` and `/api/redoc/`, schema `/api/schema/`.
- **Admin** - Django admin at `/django-admin/` with activity log (read-only).

## Technology

Python 3.12, Django 5.2, Django REST Framework 3.16, drf-spectacular, django-filter, Pillow, Pygments, Celery 5 + Redis, PostgreSQL (production) / SQLite (local default), Bootstrap 5.3 (vendored locally), pytest + pytest-django.

## Architecture

```
Browser (Bootstrap 5, app.js, syntax.css)
        |
        v
Django (config/)  --  Nginx (deploy/nginx.conf)  --  Gunicorn
  |-- accounts/     auth, profile, email verification, password reset
  |-- core/         landing, dashboard, notifications, permissions.py, services.py, storage.py, seed_demo
  |-- teams/        Team, TeamMembership, TeamInvitation
  |-- projects/     Project, ProjectMembership, ActivityLog, Notification
  |-- tasks/        Task, TaskComment, TaskAttachment (+ signals updating project progress)
  |-- snippets/     CodeSnippet (Pygments highlighting)
  |-- integrations/ GitHub OAuth + repository linking/sync (stdlib urllib client)
  |-- assistant/    AI provider client + local fallbacks
  |-- reports/      analytics services + CSV exports
  |-- api/          DRF serializers, viewsets, permissions, schema
        |
        v
PostgreSQL (prod) / SQLite (dev)     Redis -> Celery worker (core.send_email, sync fallback)
```

Authorization lives in `core/permissions.py` and is shared by HTML views and the API. Side effects (activity log, notifications, email) go through `core/services.py` and `core/tasks.py`.

### Database schema

`User (accounts)` 1:1 `UserProfile`; `Team` 1:N `TeamMembership` / `TeamInvitation`; `Project` (FK owner, team) 1:N `ProjectMembership`, `Task`, `GitHubRepository`, `ActivityLog`, `Notification`; `Task` (FK project, assignee, created_by) 1:N `TaskComment`, `TaskAttachment`; `CodeSnippet` (FK owner). Migrations are committed for every app.

## Local setup (Windows PowerShell)

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env        # optional; sensible local defaults work without it
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py seed_demo
.\.venv\Scripts\python.exe manage.py runserver
```

Open http://127.0.0.1:8000/ (landing page) or http://127.0.0.1:8000/dashboard/ after login.

### Demo accounts (sample credentials, local use only)

All demo users share the password `LemonCode!2026` locally. On a hosted deployment the
password is whatever you set in the `DEMO_PASSWORD` environment variable (if unset, the
default below is used):

| Username | Email | Role |
| --- | --- | --- |
| `admin` | admin@lemoncode.dev | Admin |
| `pm_priya` | pm@lemoncode.dev | Project Manager |
| `dev_arjun` | arjun@lemoncode.dev | Developer |
| `dev_neha` | neha@lemoncode.dev | Developer |
| `dev_sam` | sam@lemoncode.dev | Developer |

`python manage.py seed_demo` is idempotent and creates a team, four active/planning/completed projects plus an archived one, tasks across all statuses (including overdue), comments, notifications, activity and code snippets.

## Configuration

All settings are environment driven - copy `.env.example` to `.env`. Never commit `.env`. In production set `DJANGO_DEBUG=False`, a strong `DJANGO_SECRET_KEY`, `DJANGO_ALLOWED_HOSTS`, `DB_ENGINE=postgres` with `POSTGRES_*`, an SMTP `EMAIL_BACKEND`, and `CELERY_TASK_ALWAYS_EAGER=False`. With `DEBUG=False` Django refuses to start without `DJANGO_SECRET_KEY`; WhiteNoise serves compressed static files (run `collectstatic`).

### Optional external credentials

- **GitHub OAuth** - set `GITHUB_CLIENT_ID`, `GITHUB_CLIENT_SECRET`, `GITHUB_REDIRECT_URI`. The Integration page explains the missing configuration when unset.
- **AI provider** - set `AI_API_KEY` (plus optional `AI_API_BASE_URL`, `AI_MODEL`, `AI_TIMEOUT`). Without it the assistant returns local analysis results with a visible notice.
- **SMTP** - by default verification and reset emails print to the console.
- **Redis / Celery** - `celery -A config worker -l info`. If Redis is unreachable, `core.tasks.queue_email` falls back to synchronous sending.

## Docker

```powershell
Copy-Item .env.example .env   # edit DJANGO_SECRET_KEY / DJANGO_DEBUG
docker compose up --build
```

Stack: `web` (Gunicorn, runs migrations + collectstatic via `docker-entrypoint.sh`), `db` (PostgreSQL 16), `redis`, `worker` (Celery), `nginx` on port 80 serving `/static/` and `/media/` and proxying the app.

> Note: Docker, PostgreSQL and Redis server binaries were not installed on the development machine used to build this project, so the Docker stack has not been executed locally. Local development and all tests run against SQLite.

## Deploy to Render (one-click, free tier)

The repository contains a Render Blueprint, [`render.yaml`](render.yaml), which creates a
free PostgreSQL database and a free Python web service (Gunicorn + WhiteNoise) in the
Singapore region.

**Blueprint (dashboard):** open
<https://render.com/deploy?repo=https://github.com/anandgombo/lemon-code> → sign in with
GitHub → **Apply**. Render generates `DJANGO_SECRET_KEY` and `DEMO_PASSWORD` for you; read
the values under **Environment** in the dashboard.

**API:** the same blueprint values can be created through the Render API with a Render API
key (Postgres database + Python web service pointing at this public repository), useful
for scripted or repeatable deploys.

What Render does on every deploy:

- `buildCommand`: `pip install -r requirements.txt && python manage.py collectstatic --noinput`
- `startCommand`: `python manage.py migrate --noinput && python manage.py seed_demo && gunicorn config.wsgi:application --bind 0.0.0.0:$PORT --workers 2 --timeout 60`

The settings auto-detect Render: `DATABASE_URL` is parsed for PostgreSQL, and
`RENDER_EXTERNAL_HOSTNAME` is added to `ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS` and
`SITE_URL`. Without `DATABASE_URL` the service falls back to SQLite on the ephemeral
disk (works for a demo, data resets on each restart); to persist data, create a free
PostgreSQL in the Render dashboard (New + → Postgres) and add its internal connection
string as the `DATABASE_URL` environment variable on the web service, then redeploy.
`DEBUG=False` turns on HTTPS redirect, secure cookies, HSTS and the WhiteNoise
manifest storage. Free instances sleep after 15 minutes of inactivity (first load is slow)
and have no persistent disk, so uploaded attachments are lost on restart; the demo seed
re-creates the workspace data on each start. Celery runs in eager mode (no worker), and
email uses the console backend (verification links appear in the Render logs).

## Tests

```powershell
.\.venv\Scripts\python.exe -m pytest
```

The suite covers sign-up validation and verification links, login/logout, password reset, role-based HTML permissions, project CRUD/archive/delete, task status rules and viewer restrictions, comments + notifications, API token auth, object-scoped querysets, API guards, schema rendering, snippet visibility/highlighting, CSV exports/injection guard, reports per role and AI fallback. Configuration is in `pytest.ini` and fixtures in `conftest.py`.

## REST API

- Base URL: `/api/`
- Auth: `POST /api/auth/token/` with `{ "username", "password" }` returns `{ "token": ... }`; send `Authorization: Token <key>`. Session auth also works for the browsable UI.
- Current user: `GET /api/auth/me/`
- Resources (viewset collections): `users`, `teams`, `team-members`, `projects`, `project-members`, `tasks`, `comments`, `attachments`, `snippets`, `notifications`, `activity`, `github-repositories`.
- Features: pagination (`?page=`, `?page_size=` up to 100), filtering/search/ordering per endpoint, throttling (`anon 60/min`, `user 2000/hour`, `ai 30/hour`, `auth 20/min`), error envelope with a `code` key.
- Assistant: `POST /api/assistant/` with `action` (`explain`, `task_description`, `debug`, `summarize_project`) and fields `code`, `topic`, `language`, `project`.
- Interactive docs: `/api/docs/` (Swagger UI), `/api/redoc/`, schema `/api/schema/`.

Example:

```powershell
$token = (Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/api/auth/token/ -ContentType application/json -Body '{"username":"admin","password":"LemonCode!2026"}').token
Invoke-RestMethod -Uri http://127.0.0.1:8000/api/projects/ -Headers @{ Authorization = "Token $token" }
```

## Security notes

- CSRF middleware enabled on all state-changing form posts; logout is POST-only.
- Passwords hashed by Django's PBKDF2 hasher, validated by AUTH_PASSWORD_VALIDATORS.
- Object access always goes through `core/permissions.py` / `visible_*` querysets.
- Task attachments are stored under `private_media/` (not served by static/media routes) and streamed with `FileResponse` only after permission checks; uploads validated for extension and size (`MAX_ATTACHMENT_SIZE` 5 MB).
- GitHub access tokens are kept in server-side sessions, never in templates or logs.
- CSV exports prefix cells beginning with `=`, `+`, `-`, `@` to prevent formula injection.
- Secrets come only from environment variables; `.env` is git-ignored.

## Screenshots

Capture these for a portfolio or interview after `seed_demo`: landing page, dashboard (light and dark), project kanban detail, task detail with comments and attachment, snippet library with highlighted code, reports page with charts, Swagger UI (/api/docs/). Save them in `docs/screenshots/` and reference them here.

## Client training guide

[`docs/CLIENT_GUIDE.md`](docs/CLIENT_GUIDE.md) is the complete step-by-step user and training manual: roles and permissions, setup, demo logins, every module walked through screen by screen, API quickstart, configuration reference, admin runbook, troubleshooting FAQ, a 3-day training agenda and a go-live checklist.

## Known limitations

- Docker/PostgreSQL/Redis deployment files are provided and syntax-reviewed but not executed on the build machine (binaries not installed).
- GitHub OAuth and hosted AI calls require your own credentials and were verified only through their local fallback paths.
- Email delivers through the console backend locally; configure SMTP for real delivery.
