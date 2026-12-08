# CampusCourier

CampusCourier is a peer-to-peer campus delivery web application built with Django and PostgreSQL (with a local SQLite fallback for development). It enables verified students to request item pickups and deliveries across campus buildings while fellow student couriers accept and fulfill those requests.

## Deployment

- **Live Deployment Link:** `https://campuscourier-afnt.onrender.com`
- **GitHub Repository:** `https://github.com/ivoidphi/CampusCourier-Alferez-AlfredJon-G1`

### Deployment Steps Followed
1. **Hosted Database:** Configured a hosted PostgreSQL database on Supabase (with SSL enabled) and verified all migrations are applied.
2. **Production Environment Variables:** Set `SECRET_KEY`, `DEBUG=False`, `ALLOWED_HOSTS=campuscourier-afnt.onrender.com`, `CSRF_TRUSTED_ORIGINS=https://campuscourier-afnt.onrender.com`, and Supabase database credentials on Render.
3. **Static Files & WSGI Server:** Configured WhiteNoise middleware and `STATIC_ROOT` so `python manage.py collectstatic --noinput` serves CSS, JS, and assets over HTTPS, running the app with `gunicorn` instead of `runserver`.
4. **Post-Deploy Verification:** Opened `https://campuscourier-afnt.onrender.com` in an incognito window to test role logins, core delivery flows, sample data, and custom error pages.

## Core Features

### Role-Based Access & Dashboards
- **Student Customer (`/dashboard/customer/`):** Auto-refreshes every 30 seconds and displays **Active Requests** and **Completed Deliveries** counts, the latest five delivery requests, and quick actions to create or manage requests.
- **Student Courier (`/dashboard/courier/`):** Displays **Accepted**, **In Transit**, and **Delivered** counts for the logged-in courier.
- **Admin (`/dashboard/admin/` & `/django-admin/`):** Verifies registered student accounts and manages users and delivery records.

### Delivery Request & Fulfillment Workflow
- **Customers** can create delivery requests (item description, pickup location, drop-off location, delivery fee, and optional notes), view request details, edit or delete requests while their status is **Pending**, and cancel requests while their status is **Pending** or **Accepted**.
- **Couriers** can browse open **Pending** requests from other users (`/deliveries/available/`), claim jobs, and progress deliveries through **Accepted → In Transit → Delivered**.
- **Server-Side Validation:** Enforces positive delivery fees, distinct pickup and drop-off locations, role-based permissions, and valid state transitions.

### Key Routes
- `/` — Role-based dashboard redirect
- `/register/` & `/login/` — Student registration and authentication
- `/logout/` — End the current session
- `/dashboard/customer/`, `/dashboard/courier/`, `/dashboard/admin/` — Role dashboards
- `/profile/` — Student profile
- `/deliveries/` — User delivery requests and claimed deliveries
- `/deliveries/create/` — Post a new delivery request (Customers)
- `/deliveries/available/` — Browse open campus delivery jobs (Couriers)
- `/django-admin/` — Django administration panel

## Tech Stack
- **Backend:** Python 3.10+, Django
- **Database:** PostgreSQL (Supabase with SSL required), with a local SQLite fallback when database settings are omitted
- **Frontend:** Django Templates, HTML5, CSS3

## Local Setup (Windows PowerShell)

1. **Clone the repository and navigate to the project folder:**
   ```powershell
   git clone [https://github.com/ivoidphi/CampusCourier-Alferez-AlfredJon-G1.git](https://github.com/ivoidphi/CampusCourier-Alferez-AlfredJon-G1.git)
   cd CampusCourier-Alferez-AlfredJon-G1
   ```

2. **Create and activate a virtual environment, then install dependencies:**
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   python -m pip install -r requirements.txt
   ```

3. **Configure environment variables:**
   Copy `.env.example` to `.env` and set your `SECRET_KEY`. Leave the database values blank to use the local SQLite fallback, or fill in the PostgreSQL credentials (`DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT`). Keep `.env` private and never commit it to Git.

4. **Apply database migrations and create an admin user:**
   ```powershell
   python manage.py migrate
   python manage.py createsuperuser
   ```

5. **Run the development server:**
   ```powershell
   python manage.py runserver
   ```
   Open `http://127.0.0.1:8000/` in your browser. Keep using `127.0.0.1` consistently when submitting forms to avoid stale CSRF cookies.

## Test Accounts

| Role | Username | Password |
| :--- | :--- | :--- |
| **Student Customer** | `StudentCustomer` | `ProjectDevelopment2` |
| **Student Courier** | `StudentCourier` | `ProjectDevelopment2` |
| **Admin** | `Superman` | `123` |

## Running Tests

Run the automated test suite with no extra settings flag:

```powershell
python manage.py test
```