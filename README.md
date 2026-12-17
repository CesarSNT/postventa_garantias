# Garantías postventa - sistema web (Django + MySQL)

Registers, classifies by urgency and tracks PQR / post-sale warranty claims of a construction company.

## 1. Database (MySQL, persistent, CRUD through the Django ORM)
Requires MySQL 8.0+ (or MariaDB 10.5+). Create the database and user once:

    mysql -u root -p < database/00_create_database.sql

Defaults (override with env vars `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT`):
database `postventa`, user `postventa`, password `postventa_pass`, 127.0.0.1:3306.

## 2. Run (Windows PowerShell)
    python -m venv .venv
    .venv\Scripts\Activate.ps1
    pip install -r requirements.txt
    python manage.py migrate
    python manage.py seed_demo       # demo data, development only
    python manage.py runserver

Open http://127.0.0.1:8000/

| Who | How to enter |
|---|---|
| Owner | Home > "Reportar un daño". Test data: Torre 1, apto 101, documento 1012345678 |
| Engineer | /acceso/ with `ingeniero1` / `Cambiar123*` |
| Postventa admin | /acceso/ with `admin` / `Cambiar123*` (change these passwords) |

## 3. What each role can do
- **Owner (no login, tracking code):** report a damage with photos; look up the case with the code
  (`GAR-2026-00001-AB3K`); rate the repair (closes the case) or reopen it if the problem persists.
- **Engineer:** priority queue (urgent first, then earliest deadline) with their cases and unassigned
  ones; take a case; set "En reparación" / "Reparado" with comments and evidence photos.
- **Admin:** all of the above plus assign/reassign, reject with a reason, close, indicators
  (`/panel/indicadores/`), CSV export, and the rules in `/admin/` (categories, keyword rules, response times).

## 4. Urgency engine
`score = base points of the category (Baja 1, Media 3, Alta 5, Crítica 8) + points of each active keyword found`.
Total >= 8 Crítica, >= 5 Alta, >= 3 Media, otherwise Baja. Response times per level are editable
(`SlaPolicy`, defaults 4 h / 24 h / 72 h / 240 h). Every claim stores a readable explanation of how it was classified.

## 5. Project layout
    accounts/        staff users and roles
    properties/      projects, towers, apartments, owners
    claims/          claims, photos, history, ratings; workflow.py (business rules), reports.py (indicators)
    classification/  keyword rules, response-time policies, scoring engine
    templates/ static/ database/ docs/

## 6. Tests
    python manage.py test        # 31 tests (needs a MySQL user that can create `test_postventa`)

## 7. Sprints
- [x] Sprint 0: setup, MySQL, models, admin
- [x] Sprint 1: owner portal (report, photos, unique code, tracking)
- [x] Sprint 2: classification engine + engineer panel (priority queue)
- [x] Sprint 3: assignment, rejection, closure, owner rating / reopen
- [x] Sprint 4: indicators, CSV export, test suite, validation report (`docs/informe_validacion.md`)
- [x] Sprint 5: hardening (non-guessable codes, env-based secrets, security headers), pagination, documentation

## 8. Before using it for real
Set `DJANGO_SECRET_KEY`, `DJANGO_DEBUG=0`, `DJANGO_ALLOWED_HOSTS`, change the demo passwords, serve `media/`
through the web server and run behind HTTPS. Not included yet: e-mail/WhatsApp notifications and rate limiting
of code look-ups.
