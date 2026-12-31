# Lemon Code — Client Training & User Guide

**Product:** Lemon Code — AI-powered developer collaboration and project management
**Audience:** Client administrators, project managers, developers and new team members
**Version:** 1.0 (matches repository branch `feat/lemon-code-saas`)
**Applies to:** local development, Docker Compose and production deployments

This document is the complete step-by-step training manual. Follow it in order the first
time, then keep it as a reference. Every screen and button mentioned here exists in the
application — if something differs from this guide, the guide is out of date and should be
updated with the release.

**Contents**

1. What Lemon Code does
2. Roles and permissions
3. Getting started (local setup, Docker, environment reference)
4. Demo accounts and your first login
5. Module training (step-by-step exercises)
   - 5.1 Account, profile and password
   - 5.2 Dashboard
   - 5.3 Projects
   - 5.4 Tasks, comments and attachments
   - 5.5 Teams and invitations
   - 5.6 Code snippet library
   - 5.7 GitHub integration
   - 5.8 AI assistant
   - 5.9 Reports and CSV export
   - 5.10 Notifications and activity log
   - 5.11 Django admin panel
6. REST API quickstart
7. Configuration reference
8. Day-to-day runbook
9. Troubleshooting and FAQ
10. New-team training plan (3-day agenda)
11. Go-live / acceptance checklist
12. Glossary
11. Go-live / acceptance checklist
12. Glossary

---

## 1. What Lemon Code does

Lemon Code is a web application (Django 5, Django REST Framework, Bootstrap 5) where a
software team can:

- **Plan work** — projects with deadlines, priority, status and progress tracking
- **Run tasks** — a kanban board (To Do → In Progress → Review → Done), priorities, due
  dates, assignees, comments, private file attachments and an activity timeline
- **Collaborate** — teams, team invitations, project membership, in-app notifications
- **Keep knowledge** — a searchable code snippet library with syntax highlighting
- **Connect GitHub** — link repositories to projects and read branch/commit data
- **Ask an AI assistant** — explain code, draft task descriptions, suggest debugging steps,
  summarise project activity (works offline with a local fallback when no API key is set)
- **Report** — project completion, developer workload, monthly productivity and overdue
  tasks, exported to CSV
- **Administer** — a Django admin panel for users, teams, projects, snippets and activity

Every module enforces role-based permissions on the server (not only in the UI), so a
developer cannot see or change a project they are not a member of.

---

## 2. Roles and permissions

Lemon Code has three roles, stored on the user record (`accounts.User.role`):

| Role | Badge | What they can do |
| --- | --- | --- |
| **Admin** | Admin | Everything: all projects, teams, snippets, reports, admin panel. Also the Django superuser. |
| **Project Manager** (`manager`) | Manager | Create/edit/archive/delete projects they own; manage project members; create and manage tasks in projects they manage; create teams and invite members; see reports for their projects. |
| **Developer** (`developer`) | Developer | See projects they are a member of; create/edit tasks in those projects (if project allows contribution); comment, attach files, change task status; own snippets; see their notifications and activity. |

**Rules that are enforced everywhere**

- A user only sees projects they own, are a member of, or whose team they belong to.
- Only **Admin** and **Manager** can open `/projects/create/`. A developer sees a friendly
  403 page instead (and the "New project" button is hidden from them).
- Only the project owner, an admin, or a project member with the `manager` project role
  can edit or archive a project; only the owner or an admin can delete it.
- Archived projects are read-only: tasks cannot be changed until the project is restored.
- Snippets have an `is_public` flag; private snippets are visible only to their owner
  (and admins).
- Task attachments live outside the web root and are streamed only through a
  permission-checked download URL.

---

## 3. Getting started

### 3.1 Option A — Run locally with SQLite (fastest, for demo and training)

Prerequisites: **Python 3.12+** and **Git**. No database server is needed; SQLite is used
by default.

```powershell
# 1. Open a terminal in the project folder
cd "C:\Users\anand\Lemon Code\e08297f79051454594f42d6a2b599fed"

# 2. Create and activate a virtual environment
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# 3. Install dependencies
pip install -r requirements.txt

# 4. Copy the environment template (never commit the .env file)
Copy-Item .env.example .env

# 5. Create the database schema
python manage.py migrate

# 6. Load demo data (users, teams, projects, tasks, snippets)
python manage.py seed_demo

# 7. Start the development server
python manage.py runserver
```

Open **http://127.0.0.1:8000/** in a browser. That is the public landing page; use
**Sign in** to enter the application.

> **Emails in local development** go to the `console` backend: verification and password
> reset links are printed in the terminal running `runserver`, not sent to a real inbox.
> Copy the link from that terminal into the browser to complete the action.

### 3.2 Option B — Run everything with Docker Compose

Prerequisites: **Docker Desktop** running, and (for the default compose file) nothing else.

```powershell
Copy-Item .env.example .env      # adjust secrets / hosts in .env
docker compose up --build -d     # web (Gunicorn), worker (Celery), db (PostgreSQL), redis, nginx
docker compose exec web python manage.py migrate
docker compose exec web python manage.py seed_demo
docker compose exec web python manage.py collectstatic --noinput
```

Open **http://localhost/** (nginx proxies to Gunicorn). Useful commands:

```powershell
docker compose logs -f web       # application logs
docker compose ps                # service status
docker compose down              # stop everything (add -v to also drop the local database volume)
```

The compose file reads its configuration from `.env`; the production settings switch to
PostgreSQL when `DB_ENGINE=postgres`, turn on secure cookies, HSTS and
`DEBUG=False`, and serve static files through nginx.

### 3.3 Minimum environment changes for any non-local deployment

Set these in `.env` (or your hosting provider's environment) before going live:

| Variable | Production value | Why |
| --- | --- | --- |
| `DJANGO_DEBUG` | `False` | Hides stack traces, enables HSTS and secure cookies |
| `DJANGO_SECRET_KEY` | long random string (50+ chars) | Session signing; rotate after any leak |
| `DJANGO_ALLOWED_HOSTS` | `your-domain.com` | Host header validation |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | `https://your-domain.com` | CSRF protection over HTTPS |
| `SITE_URL` | `https://your-domain.com` | Links inside verification / reset emails |
| `DB_ENGINE` | `postgres` | PostgreSQL in production |
| `POSTGRES_*` | your database credentials | Connection to PostgreSQL |
| `EMAIL_BACKEND` | `django.core.mail.backends.smtp.EmailBackend` (+ SMTP settings) | Real email delivery |

**Never commit `.env`.** It is listed in `.gitignore`; only `.env.example` belongs in Git.

---

## 4. Demo accounts and your first login

`python manage.py seed_demo` creates a realistic dataset: users, a team, projects,
tasks with comments, snippets and notifications. The command is idempotent — running it
again only fills in what is missing.

| Username | Role | Password | Use it to test |
| --- | --- | --- | --- |
| `admin` | Admin / superuser | `LemonCode!2026` | Everything, including `/django-admin/` |
| `pm_priya` | Project Manager | `LemonCode!2026` | Creating and managing projects, teams, reports |
| `dev_arjun` | Developer | `LemonCode!2026` | Seeing only assigned projects; task work; 403 on `/projects/create/` |
| `dev_neha` | Developer | `LemonCode!2026` | Collaboration, comments, attachments |
| `dev_sam` | Developer | `LemonCode!2026` | Overdue/assigned task scenarios |

> **Security note:** the demo password is for local training only. On a shared or
> production instance, change it immediately (`python manage.py changepassword admin`) or
> create real users and delete the demo accounts.

**Recommended first steps (5 minutes):**

1. Open http://127.0.0.1:8000/ — skim the landing page.
2. Click **Sign in**, log in as `pm_priya`.
3. Look at the dashboard: totals, overdue tasks, recent activity, project progress chart.
4. Open **Projects**, click the first project, and walk through its kanban board.
5. Log out (sidebar → **Sign out**) and log in as `dev_arjun`; compare what is visible and
   what is blocked.

---

## 5. Module training (step-by-step exercises)

Each exercise has a **Goal**, **Steps** and a **Check** (what you should see). Do them in
order. Use `pm_priya` unless a step says otherwise.

### 5.1 Account, profile and password

**Goal:** create an account, verify the email, edit the profile and reset a password.

**Sign up**

1. Open http://127.0.0.1:8000/accounts/signup/ (or click **Create account** on the landing page).
2. Fill in first name, last name, username, email, choose a role, pick a strong password
   and tick the terms checkbox.
3. Press **Create account**. Lemon Code sends a verification email and shows the
   *"check your inbox"* page.
4. **Local only:** look at the terminal running `runserver` and copy the
   `http://127.0.0.1:8000/accounts/verify-email/...` link into the browser.
   **With SMTP configured:** open the link from your inbox.
5. The account is marked verified and you can sign in.

**Check:** you land on the dashboard after verification. An expired or reused link shows
the friendly *"This verification link is invalid"* page with a form to resend.

> Until the email is verified, logging in shows a warning ("Your email is not verified
> yet...") and a **resend verification** link (`/accounts/verify-email/resend/`).

**Profile and avatar**

1. Click your name in the sidebar → **Profile** (or go to `/accounts/profile/`).
2. Edit your name, job title, location, website, GitHub username and bio.
3. Upload an avatar image (PNG/JPG/GIF/WebP, validated by Pillow).
4. **Save changes** → the avatar appears in the top bar and sidebar.

**Password reset**

1. Sign out, open `/accounts/password-reset/`, enter your email.
2. Open the reset link (terminal in local dev, inbox with SMTP).
3. Set and confirm the new password → the *"password reset complete"* page appears.
4. Sign in with the new password.

**Forgot username?** Login accepts either username or email address.

### 5.2 Dashboard

**Goal:** read the workspace health at a glance.

1. Log in as `pm_priya` and open **Dashboard** (`/dashboard/`).
2. Read the stat cards: **Total projects, Active projects, Completed tasks, Pending tasks,
   Overdue tasks**.
3. Scroll to **Project progress** — one bar per visible project with % complete.
4. Scroll to **Recent activity** — the latest events from your visible projects.
5. Look at the **Overdue tasks** list on the right; click a task to open it.
6. Use the **New project** and **New task** buttons in the page header. (Developers do not
   see *New project*.)

**Check:** as `pm_priya` you see 4–5 projects and several tasks. As `dev_arjun` you see
only projects he belongs to, and the *New project* button is absent.

> Empty states: a fresh account with no projects shows "No projects to chart yet" with a
> single call-to-action (or, for a developer, a note that a manager will add them).

### 5.3 Projects

**Goal:** create a project, add members, track progress, archive and restore.

**Create a project**

1. Sidebar → **Projects** → **New project** (`/projects/create/`).
2. Fill in: title, optional team, description, status (`planning`, `active`, `on_hold`,
   `completed`), priority (`low`, `medium`, `high`, `critical`), start date and deadline.
   The URL slug is generated automatically from the title.
3. **Create project** → you are taken to the project detail page.

**Check:** the detail page shows the header (status, priority, deadline, progress bar),
the kanban board (To Do / In Progress / Review / Done), the **Team members** card and the
activity list.

**Add team members**

1. On the project page, open the **Team members** card → choose a user, pick the project
   role (`manager` or `member`) → **Add member**.
2. Add `dev_arjun` as `member`, then log in as `dev_arjun` — the project now appears in
   his list and dashboard.

**Progress tracking**

1. Move a task to **Done** on the kanban board (or edit its status).
2. **Check:** the project progress bar and `Done tasks` counter update immediately —
   progress is recalculated by task signals, not stored by hand.

**Search, filter and sort**

1. On `/projects/` use the search box (title, description, team name), filter by status
   and priority, and change the sort order. Archived projects stay in the list with an
   *Archived* badge until you restore them.

**Archive, restore, delete**

1. At the bottom of the project page choose **Archive project**. The project becomes
   read-only (the *Add task* button disappears, tasks can no longer be changed) and shows
   an *Archived* badge in the list.
2. **Restore project** brings it back to active.
3. **Delete project** (owner or admin only) asks for confirmation and permanently removes
   the project and its tasks, comments and attachments.

**Check (permissions):** as `dev_arjun`, opening `/projects/create/` returns
**403 — "Your role cannot open this page"**; opening another team's project returns 404.

### 5.4 Tasks, comments and attachments

**Goal:** run a task through the whole lifecycle.

**Create and assign**

1. From the project page press **Add task** (or sidebar **Tasks** → **New task**).
2. Choose the project (only projects you can contribute to are listed), title,
   description, status `To Do`, priority, assignee and due date.
3. **Save** → you are taken to the task detail page.

**Move it along**

1. On the task page use the **Change status** dropdown + **Update status** button to move
   it to `In Progress`, then `Review`, then `Done` (or use the kanban board on the
   project page).
2. Every change is written to the **activity timeline** at the bottom of the task page.

**Discuss**

1. In **Comments**, write a message (mentions, code, decisions — whatever the team needs)
   and press **Post comment**.
2. Comment authors (or managers/admins) can delete their own comments.

**Attach a file**

1. In **Attachments**, choose a file and press **Upload file**.
   Allowed extensions: pdf, png, jpg, jpeg, gif, webp, txt, md, csv, json, zip, doc, docx,
   xls, xlsx, py, js, sql, html, css. Maximum size: 5 MB (`MAX_ATTACHMENT_SIZE` in bytes).
2. **Check:** the file name and uploader appear in the list.
3. Press **Download**. The file is streamed only after a permission check — the upload
   directory (`private_media/`) is never served by the web server.
4. Uploading an executable (e.g. `.exe`) or a >5 MB file is rejected with a clear error.

**Overdue visibility**

1. Create a task with a due date in the past and status not `Done`.
2. **Check:** it appears in the dashboard **Overdue tasks** card, in `/tasks/` when the
   **Overdue** filter checkbox is ticked, and in the **Overdue tasks** report.

**Developer restrictions:** a developer can update tasks only in projects they are a
member of; tasks in projects they are not part of return 404, not 403, so nothing about
them is leaked.

### 5.5 Teams and invitations

**Goal:** structure the company into teams and invite a new colleague.

**Create a team**

1. Sidebar → **Teams** → **New team** (`/teams/create/`).
2. Name, description, and optionally add existing users with a team role
   (`owner`, `manager`, `member`). Save.

**Invite someone who has no account yet**

1. On the team page, open **Invitations** → type their email → **Send invitation**.
2. **Local dev:** copy the `.../teams/invitations/<token>/accept/` link from the terminal
   and open it in a new private window. With SMTP it arrives by email.
3. The invitee creates an account (or logs in) and is added to the team.
4. Pending invitations can be **revoked** by the team owner/manager.

**Team-based project access**

1. Create a project and set **Team** to that team.
2. **Check:** team members can view the project; non-members cannot.

**Remove a member**

1. Team page → **Members** → **Remove** next to a member (owner/manager only).

---

### 5.6 Code snippet library

**Goal:** save and find reusable code.

1. Sidebar → **Snippets** → **New snippet**.
2. Fields: title, description, language (Python, Django, JavaScript, SQL, HTML, CSS,
   Bash), category (Authentication, Database, Frontend, API, DevOps, Utility, Other),
   comma-separated tags, the code itself, and the **Public** toggle.
3. Save — the detail page shows the code with syntax highlighting (Pygments).
4. On `/snippets/` search by title/tag/code and filter by language or category.
5. Toggle a private snippet: it disappears for other users, stays visible to its owner.

**Check:** creating a snippet with `is_public=False` as `dev_arjun` hides it from
`dev_neha`; a public snippet is visible to everyone.

### 5.7 GitHub integration

**Goal:** connect a GitHub account and link a repository to a project.

1. Sidebar → **GitHub** (`/integrations/github/`).
2. If the server has no GitHub OAuth app configured you will see *"GitHub OAuth is not
   configured on this server"* — this is expected in local development. To enable it:
   create a GitHub OAuth App (Settings → Developer settings → OAuth Apps) with callback
   URL `http://localhost:8000/integrations/github/callback/` (or your production domain),
   then set `GITHUB_CLIENT_ID`, `GITHUB_CLIENT_SECRET` and `GITHUB_REDIRECT_URI` in
   `.env` and restart the server.
3. Press **Connect GitHub** → GitHub asks for permission → you are returned to Lemon Code.
   The access token is kept in the server-side session only; it is never shown in the UI
   or logged.
4. In **Your GitHub repositories** find a repository, choose a project from the dropdown
   and press **Link**.
5. In **Linked repositories** press **Sync now** to refresh branches and recent commits.
   The last sync time is shown next to each repository.
6. **Unlink** removes the link from Lemon Code without changing anything on GitHub.

**Error handling**

- GitHub rate limits or network problems show a red message on the page and keep the
  previously synced data — nothing crashes.
- Linking the same repository to a second project is refused with a clear message.
- The linked repository also appears on the project detail page.

### 5.8 AI assistant

**Goal:** use the assistant with the local fallback, then with a real provider.

1. Sidebar → **AI Assistant** (`/assistant/`).
2. Pick an action:
   - **Explain code** — paste code, choose the language, optionally add a question.
   - **Generate task description** — give a task title and an optional project.
   - **Suggest debugging steps** — describe the problem and paste the code/error.
   - **Summarize project** — choose a project; Lemon Code builds a fact sheet from real
     project data and asks the model for a short status summary.
3. Press **Run assistant**. The result appears on the right with a badge showing whether it
   came from the AI provider or the **local fallback**.
4. With no `AI_API_KEY` set (default), the fallback produces a helpful, deterministic
   answer and clearly says the provider is not configured.
5. To use a real model, set in `.env` and restart:
   ```
   AI_API_KEY=sk-...
   AI_API_BASE_URL=https://api.openai.com/v1
   AI_MODEL=gpt-4o-mini
   AI_TIMEOUT=30
   ```
   Any OpenAI-compatible chat-completions endpoint works. If the provider errors or
   times out, the page shows the error and falls back gracefully.

### 5.9 Reports and CSV export

**Goal:** read the four reports and export them.

1. Sidebar → **Reports** (`/reports/`).
2. Review the four sections:
   - **Project completion** — progress %, tasks total/done, deadline, overdue flag
   - **Developer tasks** — per developer totals, status breakdown, overdue, completion %
   - **Monthly productivity** — tasks completed per month for the last 12 months
   - **Overdue tasks** — task, project, assignee, priority, due date, days overdue
3. Press **Export CSV** next to any section. The file downloads as
   `lemoncode-<name>-<YYYY-MM-DD>.csv` (UTF-8 with BOM, opens cleanly in Excel).
   Cells starting with `= + - @` are neutralised to prevent spreadsheet formula injection.
4. Reports respect permissions: a developer sees only their projects and their own tasks.

### 5.10 Notifications and activity log

1. The bell in the top bar shows unread notifications; open **Notifications** from the
   sidebar or the bell.
2. Use the **All** / **Unread** tabs, press **Open** or **Mark read** on a notification,
   and **Mark all as read** to clear the badge.
3. Notifications are created automatically on: project membership changes, task assignment,
   comments on your tasks, and team invitations.
4. The **activity timeline** on a project or task page lists who did what and when. The
   global history is also visible in the Django admin under **Activity logs**.

### 5.11 Django admin panel

1. Log in as `admin` and open http://127.0.0.1:8000/django-admin/.
2. From here an administrator can manage:
   - **Users** (role, email verification, active/staff flags) and profiles
   - **Teams, memberships and invitations**
   - **Projects, memberships and tasks**
   - **Snippets**, **notifications**, **activity logs**, **GitHub repositories**
   - Platform usage statistics at the top of the index page.
3. Non-staff users are redirected to the admin login page and cannot enter.

---

## 6. REST API quickstart

The API uses Django REST Framework with token authentication, per-user object scoping and
throttling. Interactive documentation:

- Swagger UI: http://127.0.0.1:8000/api/docs/
- ReDoc: http://127.0.0.1:8000/api/redoc/
- OpenAPI schema: http://127.0.0.1:8000/api/schema/

**Get a token**

```powershell
$token = (Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/api/auth/token/ -ContentType 'application/json' -Body '{"username":"pm_priya","password":"LemonCode!2026"}').token
```

**List projects you can see**

```powershell
Invoke-RestMethod -Uri http://127.0.0.1:8000/api/projects/ -Headers @{ Authorization = "Token $token" } | ConvertTo-Json -Depth 4
```

**Create a project**

```powershell
$body = @{ title = 'API demo project'; description = 'Created through the REST API'; status = 'active'; priority = 'medium' } | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/api/projects/ -Headers @{ Authorization = "Token $token" } -ContentType 'application/json' -Body $body
```

**Update a task**

```powershell
Invoke-RestMethod -Method Patch -Uri http://127.0.0.1:8000/api/tasks/1/ -Headers @{ Authorization = "Token $token" } -ContentType 'application/json' -Body '{"status":"done"}'
```

**Ask the assistant**

```powershell
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/api/assistant/ -Headers @{ Authorization = "Token $token" } -ContentType 'application/json' -Body '{"action":"task_description","topic":"Add CSV export to reports"}'
```

**Resources:** `users`, `teams`, `team-members`, `projects`, `project-members`, `tasks`,
`comments`, `attachments`, `snippets`, `notifications`, `activity`,
`github-repositories`; plus `auth/token/`, `auth/me/`, `assistant/`.

**Conventions:** list endpoints are paginated (`?page=`), support `?search=` and
`?ordering=` where documented, return `404` for objects you may not see and `403` for
actions your role does not allow. Unauthenticated requests get `403` with
`"Authentication credentials were not provided."`.

---

## 7. Configuration reference

All settings come from environment variables (loaded from `.env` by `python-dotenv`; see
`.env.example` for the complete template). No secret is ever hard-coded in the source.

| Variable | Default | Purpose |
| --- | --- | --- |
| `DJANGO_DEBUG` | `True` | Debug mode; must be `False` in production |
| `DJANGO_SECRET_KEY` | dev fallback | Django secret; set a long random value in production |
| `DJANGO_ALLOWED_HOSTS` | `localhost,127.0.0.1` | Comma-separated allowed hosts |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | empty | Comma-separated HTTPS origins for CSRF |
| `DJANGO_TIME_ZONE` | `Asia/Kolkata` | Server timezone |
| `SITE_URL` | `http://localhost:8000` | Base URL used in emails |
| `DB_ENGINE` | `sqlite` | `sqlite` for local dev, `postgres` for production |
| `POSTGRES_DB/USER/PASSWORD/HOST/PORT` | `lemoncode` / ... / `localhost` / `5432` | PostgreSQL connection (only used when `DB_ENGINE=postgres`) |
| `EMAIL_BACKEND` | console | Console for dev, SMTP for production |
| `EMAIL_HOST/PORT/USER/PASSWORD/USE_TLS` | empty / `587` / ... / `True` | SMTP settings |
| `DEFAULT_FROM_EMAIL` | `Lemon Code <no-reply@lemoncode.local>` | Sender address |
| `EMAIL_VERIFICATION_TIMEOUT` | `259200` (3 days) | Verification link lifetime in seconds |
| `CELERY_BROKER_URL` / `CELERY_RESULT_BACKEND` | Redis localhost | Celery broker/result backend |
| `CELERY_TASK_ALWAYS_EAGER` | `True` | Run tasks inline (email falls back to `send_mail`); `False` in production with a worker |
| `MAX_ATTACHMENT_SIZE` | `5242880` | Max task attachment size in **bytes** (5 MB) |
| `GITHUB_CLIENT_ID` / `GITHUB_CLIENT_SECRET` | empty | GitHub OAuth app credentials |
| `GITHUB_REDIRECT_URI` | `http://localhost:8000/integrations/github/callback/` | OAuth callback URL |
| `GITHUB_API_URL` | `https://api.github.com` | GitHub API base (override for GitHub Enterprise) |
| `AI_API_KEY` | empty | AI provider key; empty = local fallback |
| `AI_API_BASE_URL` | `https://api.openai.com/v1` | OpenAI-compatible base URL |
| `AI_MODEL` | `gpt-4o-mini` | Model name |
| `AI_TIMEOUT` | `30` | Request timeout in seconds |

---

## 8. Day-to-day runbook (administrator)

**Start the dev server**

```powershell
.\.venv\Scripts\Activate.ps1
python manage.py runserver
```

**Create a superuser for a new environment**

```powershell
python manage.py createsuperuser
```

**Create a normal user without the signup flow**

```powershell
python manage.py shell -c "from accounts.models import User; u = User.objects.create_user(username='newdev', email='newdev@example.com', password='ChangeMe!123', first_name='New', last_name='Dev', role='developer'); u.email_verified = True; u.save(); print('created', u.username)"
```

**Reset a password from the terminal**

```powershell
python manage.py changepassword admin
```

**Back up the database**

```powershell
# SQLite (default local setup) — copy the file while the server is stopped
Copy-Item db.sqlite3 "db.sqlite3.backup-$(Get-Date -Format yyyyMMdd-HHmm)"
# PostgreSQL (Docker)
docker compose exec db pg_dump -U lemoncode lemoncode | Out-File -Encoding utf8 backup-$(Get-Date -Format yyyyMMdd).sql
```

**Reset the demo data completely** (destroys all data — local/dev only)

```powershell
python manage.py flush --noinput
python manage.py seed_demo
```

**Production deploy checklist (Docker)**

```powershell
docker compose up --build -d
docker compose exec web python manage.py migrate
docker compose exec web python manage.py collectstatic --noinput
docker compose exec web python manage.py seed_demo        # first deploy only, then delete/rename demo users
docker compose exec web python manage.py createsuperuser  # your real admin account
```

Before exposing the site: set `DJANGO_DEBUG=False`, a strong `DJANGO_SECRET_KEY`,
your real `DJANGO_ALLOWED_HOSTS` / `DJANGO_CSRF_TRUSTED_ORIGINS` / `SITE_URL`,
PostgreSQL credentials, SMTP settings and HTTPS at nginx. Verify:
`/accounts/login/` loads over HTTPS and the session cookie is `Secure`.

**Rotate secrets after any leak:** change `DJANGO_SECRET_KEY` (logs everyone out),
the database password, SMTP password, `GITHUB_CLIENT_SECRET` and `AI_API_KEY`, then
restart all services.

---

## 9. Troubleshooting and FAQ

| Symptom | Cause | Fix |
| --- | --- | --- |
| **403 Forbidden on `/projects/create/`** | You are signed in as a **developer**. Project creation is limited to Admin and Project Manager. | Sign out and log in as `admin` or `pm_priya`. The UI no longer shows the *New project* button to developers, and the page now shows a friendly *"Your role cannot open this page"* explanation. |
| **403 Forbidden (CSRF verification failed)** | Missing/expired CSRF cookie — usually after the server restarted with a different `SECRET_KEY`, or a form was left open a long time. | Reload the page and submit again. Behind HTTPS ensure `DJANGO_CSRF_TRUSTED_ORIGINS` includes your https origin, and `DJANGO_DEBUG=False` is used with https. |
| **Signup says "verify your email", nothing arrives** | Default email backend is `console`. | Look in the terminal that runs `runserver` for the `verify-email/...` link, or set SMTP settings in `.env` (`EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend`). |
| **Login refused: "email is not verified"** | The account has not clicked its verification link yet. | Open the link from the email/terminal, or use the **resend verification** link on the login page. |
| **Project URL gives 404** | Project URLs use the slug (`/projects/my-project/`), not the numeric id; or the project belongs to another team. | Use the link from the project list. A 404 for a project you do not belong to is intentional — it does not reveal that the project exists. |
| **Attachment upload rejected** | Extension not in the allow-list or file larger than `MAX_ATTACHMENT_SIZE` (5 MB default). | Use one of: pdf, png, jpg, jpeg, gif, webp, txt, md, csv, json, zip, doc, docx, xls, xlsx, py, js, sql, html, css, or raise the limit in `.env`. |
| **Static CSS/JS missing after `DJANGO_DEBUG=False`** | Static files were not collected. | `python manage.py collectstatic --noinput` (Docker does this in the entrypoint; nginx serves `staticfiles/`). |
| **GitHub page: "OAuth is not configured"** | `GITHUB_CLIENT_ID` / `GITHUB_CLIENT_SECRET` are empty. | Create a GitHub OAuth App with callback URL `<your-site>/integrations/github/callback/`, put the credentials in `.env`, restart. |
| **GitHub page shows an API rate-limit error** | Unauthenticated or low GitHub quota (60/h unauthenticated, 5000/h authenticated). | Wait for the reset time; previously synced repository data is kept and still shown. |
| **Assistant answers say "local fallback"** | `AI_API_KEY` is empty or the provider call failed. | Set `AI_API_KEY` (and `AI_API_BASE_URL` / `AI_MODEL` for another provider) in `.env`, restart. The fallback is intentional so the feature never breaks. |
| **`docker compose up` fails on `db`** | PostgreSQL volume from an incompatible earlier run, or port 5432 already in use. | `docker compose down -v` (drops the local compose DB) then `docker compose up --build -d`; or stop the other PostgreSQL service. |
| **`disallowed host` error** | The browser uses a hostname not listed in `DJANGO_ALLOWED_HOSTS`. | Add it to `DJANGO_ALLOWED_HOSTS` in `.env` and restart. |
| **Token API returns 403** | Missing `Authorization: Token <token>` header or invalid token. | Get a token from `/api/auth/token/` and send the `Authorization` header on every request. |
| **`django-admin/` redirects to a login page** | Your user is not staff/superuser. | Log in as `admin` (the seeded superuser), or set `is_staff=True` on the user in the shell. |

---

## 10. New-team training plan (3-day agenda)

Use the demo accounts and this guide as the workbook. Each session ends with a short
hands-on exercise that the trainee completes alone.

### Day 1 — Foundations (about 2 hours)

| Time | Topic | Exercise |
| --- | --- | --- |
| 00:00 | What Lemon Code is; roles and the permission matrix | Skim section 1–2, list three things a Developer cannot do |
| 00:20 | Setup: start the app, log in as each demo account | Run the five first-step exercises in section 4 |
| 00:45 | Account and profile | Create your own account, verify it, upload an avatar (5.1) |
| 01:05 | Dashboard | Identify the 3 most urgent tasks from the dashboard (5.2) |
| 01:25 | Projects | Create a project, add `dev_arjun`, archive and restore it (5.3) |

### Day 2 — Daily work (about 2 hours)

| Time | Topic | Exercise |
| --- | --- | --- |
| 00:00 | Task lifecycle: board, comments, attachments | Move a task To Do → Done with a comment and a PDF attachment (5.4) |
| 00:40 | Overdue tasks and notifications | Create an overdue task; see the notification and dashboard card (5.4, 5.10) |
| 01:00 | Teams and invitations | Create a team, invite a new email, accept the invitation as the new user (5.5) |
| 01:30 | Snippet library | Save two snippets (one public, one private) and find them by tag (5.6) |

### Day 3 — Integrations, reporting and admin (about 2 hours)

| Time | Topic | Exercise |
| --- | --- | --- |
| 00:00 | GitHub integration (or the not-configured state) | Connect, link a repository, sync, unlink (5.7) |
| 00:25 | AI assistant | Run all four actions; note the fallback badge (5.8) |
| 00:50 | Reports and CSV | Export all four CSVs and open them in a spreadsheet (5.9) |
| 01:10 | Django admin | Change a task status via the admin and confirm it on the dashboard (5.11) |
| 01:25 | REST API | Get a token and list projects with PowerShell (section 6) |
| 01:45 | Q&A and sign-off | Complete the checklist in section 11 |

**Trainer tips:** always have the terminal visible during Day 1 so trainees see the
verification/reset emails; demonstrate the 403 on `/projects/create/` as a developer to
show that permissions are enforced on the server, not just hidden in the UI.

---

## 11. Go-live / acceptance checklist

Tick each item when observed on the trained environment.

- [ ] Landing page loads and the **Sign in** / **Create account** buttons work
- [ ] Signup + email verification + login work end-to-end (console or SMTP)
- [ ] Password reset works end-to-end
- [ ] Profile edit and avatar upload work
- [ ] Dashboard shows correct totals, overdue tasks, activity and progress bars
- [ ] Project create/edit/archive/restore/delete works for Admin and Manager
- [ ] Developer gets the friendly 403 page on `/projects/create/` and sees no *New project* button
- [ ] Developer cannot see or open projects they are not a member of (404)
- [ ] Task create, status change, comment, attachment upload/download/delete work
- [ ] Attachment with a disallowed extension or >5 MB is rejected
- [ ] Team create, add member, invite, accept, revoke and remove work
- [ ] Private snippet is hidden from other users; public snippet is visible with highlighting
- [ ] GitHub page degrades gracefully without credentials; works after adding credentials
- [ ] AI assistant works with fallback (no key) and with a provider key
- [ ] All four report CSVs export and open in a spreadsheet
- [ ] Notifications mark-read works and the bell badge updates
- [ ] Django admin is reachable for the superuser and blocked for others
- [ ] `/api/docs/` and `/api/schema/` load; token API returns scoped data
- [ ] `pytest` passes (38 tests) and `python manage.py check` reports no issues
- [ ] Production `.env` has `DJANGO_DEBUG=False`, a new `DJANGO_SECRET_KEY`, real hosts and HTTPS
- [ ] Demo users removed or their passwords changed on the shared/production instance

---

## 12. Glossary

| Term | Meaning in Lemon Code |
| --- | --- |
| **Role** | A user-level permission: Admin, Project Manager or Developer |
| **Project role** | A per-project permission in a membership: `manager` or `member` |
| **Membership** | The record linking a user to a team or project (with a role) |
| **Slug** | URL-safe identifier of a project generated from its title (e.g. `lemon-api-build`) |
| **Kanban board** | The four-column task view: To Do, In Progress, Review, Done |
| **Progress** | Percentage of a project's tasks that are Done — recalculated automatically |
| **Overdue** | A task whose due date has passed and whose status is not Done |
| **Activity log** | The audit trail of who created/updated what and when |
| **Token** | The value returned by `/api/auth/token/` and sent as `Authorization: Token <value>` |
| **Local fallback** | The built-in, offline answer the AI assistant gives when no provider key is configured |
| **Private media** | Task attachments stored in `private_media/` and served only through a permission-checked download URL |

---

*Lemon Code v1.0 — client training and user guide. Keep this file in `docs/` and update it
with every release that changes a screen, button or setting.*
