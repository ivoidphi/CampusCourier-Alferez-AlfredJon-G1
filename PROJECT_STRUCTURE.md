# CampusCourier — Project Brief (for Claude)

Django 5.2 peer-to-peer campus delivery web app. Students register as **Customer** or **Courier**; an admin verifies student accounts. Customers post delivery requests; couriers claim them and move them through a fixed status flow. Server-rendered Django templates, one custom CSS file, no JavaScript framework, no REST API.

Repo root: `C:\Users\mintv\Desktop\CampusCourier-Alferez-AlfredJon-G1`

## Tech stack
- Python 3.10+, Django 5.2.19
- PostgreSQL originally (Supabase, SSL required); local dev now uses SQLite
- `python-dotenv` for `.env`, `Pillow` for profile photo uploads
- Django template language + `static/css/style.css`
- Tests use Django `TestCase` with in-memory SQLite

## Directory tree (excluding `.git`, `.venv`, `__pycache__`, `staticfiles`)

```text
CampusCourier-Alferez-AlfredJon-G1/
├── manage.py
├── requirements.txt
├── README.md
├── .env.example
├── .env                         # local only, gitignored
├── .gitignore
├── db.sqlite3                   # local only, gitignored
├── seed_demo.py                 # local-only demo data seeding
├── campuscourier/               # project config package
│   ├── __init__.py
│   ├── settings.py
│   ├── dev_settings.py          # local SQLite override
│   ├── test_settings.py         # in-memory SQLite for tests
│   ├── urls.py
│   ├── asgi.py
│   └── wsgi.py
├── accounts/                    # users, roles, dashboards, verification
│   ├── __init__.py
│   ├── models.py                # CustomUser
│   ├── forms.py                 # registration + profile forms
│   ├── views.py                 # dashboards, verification, profile
│   ├── urls.py
│   ├── admin.py                 # CustomUser admin
│   ├── apps.py
│   ├── tests.py
│   └── migrations/
│       ├── 0001_initial.py
│       └── 0002_alter_customuser_options.py
├── deliveries/                  # delivery request CRUD + fulfillment
│   ├── __init__.py
│   ├── models.py                # DeliveryRequest
│   ├── forms.py                 # DeliveryRequestForm
│   ├── views.py                 # list/detail/create/edit/delete/accept/status
│   ├── urls.py
│   ├── admin.py                 # DeliveryRequest admin
│   ├── apps.py
│   ├── tests.py
│   └── migrations/
│       └── 0001_initial.py
├── templates/
│   ├── base.html                # navbar, messages, block content
│   ├── accounts/
│   │   ├── login.html
│   │   ├── register.html
│   │   ├── profile.html
│   │   ├── customer_dashboard.html
│   │   ├── courier_dashboard.html
│   │   └── admin_dashboard.html
│   └── deliveries/
│       ├── request_list.html
│       ├── request_form.html
│       ├── request_detail.html
│       ├── request_confirm_delete.html
│       └── available_deliveries.html
├── static/
│   └── css/
│       └── style.css            # entire design system (CSS variables, responsive)
└── docs/
    └── CampusCourier-Alferez-AlfredJon-G1-PD2.pdf   # school project report
```

## What each part does

### `campuscourier/` (config)
- `settings.py`: reads `.env`; requires `SECRET_KEY`; PostgreSQL settings from `DB_NAME/DB_USER/DB_PASSWORD/DB_HOST/DB_PORT`; SSL `require`; `AUTH_USER_MODEL = accounts.CustomUser`; timezone `Asia/Manila`; static/media config; login/logout redirects.
- `dev_settings.py`: local-only override replacing PostgreSQL with SQLite at `BASE_DIR / db.sqlite3`.
- `test_settings.py`: swaps DB to in-memory SQLite for tests (still imports `settings.py`, so `.env` values must exist).
- `urls.py`: mounts `accounts.urls` at `/`, `deliveries.urls` at `/deliveries/`, and Django admin at `/django-admin/`.

### `accounts/`
- `models.py`: `CustomUser(AbstractUser)` with unique `email`, `role` (`CUSTOMER`/`COURIER`/`ADMIN`), unique `student_id`, `contact_number`, `campus_building_or_dept`, `is_verified_student`, optional `profile_photo`. Custom manager forces superusers to `ADMIN` + verified. `display_name` property falls back to username.
- `forms.py`: `CampusRegistrationForm` (public roles only; unique email/student ID), `StudentProfileUpdateForm` (profile fields + photo).
- `views.py`: `role_required` decorator; register; role-based redirect; customer/courier/admin dashboards; POST-only student verification; profile edit.
- `urls.py`: `/`, `/register/`, `/login/`, `/logout/`, `/dashboard/`, `/dashboard/customer/`, `/dashboard/courier/`, `/dashboard/admin/`, `/verify-student/<id>/`, `/profile/`.
- `admin.py`: Django admin listing for `CustomUser`, including CampusCourier fields.

### `deliveries/`
- `models.py`: `DeliveryRequest` with `customer` FK, nullable `courier` FK, item/pickup/dropoff/notes, `delivery_fee`, `status`, timestamps. Status choices: `PENDING`, `ACCEPTED`, `IN_TRANSIT`, `DELIVERED`, `CANCELLED`.
- `forms.py`: `DeliveryRequestForm` exposes item, pickup, dropoff, fee, notes; validates fee > 0 and pickup != dropoff (case-insensitive).
- `views.py`:
  - `my_deliveries`: customers see own requests; couriers see claimed jobs; admin sees all.
  - `create_delivery`: customers only.
  - `delivery_detail`: owner, assigned courier, any courier for pending jobs, any customer for open pending jobs, or admin.
  - `edit_delivery` / `delete_delivery`: owner only, `PENDING` only.
  - `available_deliveries`: pending + unassigned, excludes own requests; customers and couriers may browse.
  - `accept_delivery`: courier only, POST only, atomic filter+update, cannot accept own.
  - `update_delivery_status`: courier only, POST only, only `ACCEPTED -> IN_TRANSIT -> DELIVERED`.
- `urls.py` (prefix `/deliveries/`): `` (list), `available/`, `create/`, `<pk>/`, `<pk>/edit/`, `<pk>/delete/`, `<pk>/accept/`, `<pk>/status/`.
- `admin.py`: admin list/filter/search for delivery requests.

### `templates/` and `static/`
- `base.html` is the shared shell: brand, role-aware navbar, Django messages, `{% block content %}`.
- Accounts templates render the three role dashboards, login, registration, profile.
- Delivery templates render list/table, create/edit form, detail with action buttons, delete confirmation, and open jobs.
- `style.css` is the only asset: CSS custom properties, cards, tables, badges, forms, alerts, responsive breakpoint at 600px.
- No CDN, no images, no JavaScript files.

## URL map (actual routes)

| URL | View | Notes |
|---|---|---|
| `/` | `home` | redirects to login or role dashboard |
| `/register/` | `register_view` | public sign-up |
| `/login/` | Django `LoginView` | **actual login** (README says `/accounts/login/`, which is wrong) |
| `/logout/` | Django `LogoutView` | POST from navbar |
| `/dashboard/` | `dashboard_redirect_view` | role-based redirect |
| `/dashboard/customer/` | customer dashboard | customer role only |
| `/dashboard/courier/` | courier dashboard | courier role only |
| `/dashboard/admin/` | admin dashboard | admin role only |
| `/verify-student/<id>/` | verification | admin, POST only |
| `/profile/` | profile edit | any logged-in user |
| `/deliveries/` | `my_deliveries` | role-scoped list |
| `/deliveries/available/` | open jobs | pending, unassigned, not own |
| `/deliveries/create/` | create request | customer only |
| `/deliveries/<pk>/` | detail | permission-checked |
| `/deliveries/<pk>/edit/` | edit | owner + pending only |
| `/deliveries/<pk>/delete/` | delete | owner + pending only |
| `/deliveries/<pk>/accept/` | accept | courier + POST only |
| `/deliveries/<pk>/status/` | status update | courier + POST only |
| `/django-admin/` | Django admin | staff/superuser |

## Current local setup (important context)
- The Supabase database in `.env.example` no longer exists; connecting returns `tenant/user ... not found`.
- Local run uses `campuscourier/dev_settings.py` (SQLite) instead of PostgreSQL.
- Run commands:
  ```powershell
  .\.venv\Scripts\python.exe manage.py migrate --settings=campuscourier.dev_settings
  .\.venv\Scripts\python.exe manage.py runserver 127.0.0.1:8000 --settings=campuscourier.dev_settings
  ```
- Tests:
  ```powershell
  .\.venv\Scripts\python.exe manage.py test --settings=campuscourier.test_settings
  ```
- `seed_demo.py` creates three users and three pending delivery requests:
  - `StudentCustomer` / `ProjectDevelopment2` (customer)
  - `StudentCourier` / `ProjectDevelopment2` (courier)
  - `Superman` / `123` (admin, staff + superuser)
- App is verified working at `http://127.0.0.1:8000/login/`.

## Test coverage
- `accounts/tests.py`: public registration creates unverified students; admin role cannot be self-selected; superuser becomes verified admin; role dashboard access control; dashboard redirects; customer dashboard counts/rows; admin verification permissions and POST-only enforcement.
- `deliveries/tests.py`: fee/location validation; create request; role-scoped lists; browsing open jobs; detail permissions; accepting jobs; CSRF-enabled accept; first courier wins; cannot accept own; POST/role enforcement; valid status transitions only; unassigned courier cannot update.

## Known gaps / inconsistencies to be aware of
1. **Courier dashboard is a placeholder**: `courier_dashboard_view` passes no context and `courier_dashboard.html` shows hardcoded `0` for ongoing runs, completed runs, and total earned. README claims live counts and active claimed deliveries — not implemented.
2. **README route mismatch**: README lists `/accounts/login/` and `/accounts/register/`, but the app actually serves `/login/` and `/register/`.
3. **No real-time behavior** despite README wording: no websockets, polling, or JS.
4. **`CANCELLED` status is defined but unreachable**: no view, URL, or button sets it.
5. **Customers can browse open requests** (`/deliveries/available/` and open detail), which is unusual for the customer role but is covered by tests and appears intentional.
6. **`requirements.txt` is UTF-16 encoded**, which can make some tools treat it as binary.
7. **Tests still require `.env`**: `test_settings.py` imports `settings.py`, which raises if `SECRET_KEY` or `DB_*` values are missing, even though tests use SQLite.
8. **No API, no JavaScript, no external assets**; currency is shown as `₱` and timezone is `Asia/Manila`.
