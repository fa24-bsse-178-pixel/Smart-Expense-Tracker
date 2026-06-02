# Smart Expense Tracker with AI Insights 🧠💸

Smart Expense Tracker with AI Insights is a premium, enterprise-grade, fully functional financial intelligence SaaS application. Built using a robust Python Flask backend and a modern, breathtakingly beautiful dark-themed glassmorphism HTML5/CSS3/JavaScript frontend. It features built-in statistical AI spending behavior tracking, budget overrun warnings, interactive dynamic charts (Chart.js), high-fidelity PDF report exports, administrative portals, session/JWT authentication, and full Docker container support.

---

## Key Feature Architectural Pillars

1. **Dashboard & Analytics:** Modern glassmorphism UI offering glanceable liquid balance metric cards, SVG dynamic circular habit score gauges, MoM spending comparisons, and interactive Chart.js line, pie, and bar charts.
2. **AI Spending Analysis Engine:** Fully dynamic statistical engine tracking category shifts, linear forecasting calculations, MoM category spikes (>25%), and standard deviation-based anomaly detection rules. Easily upgradeable to OpenAI GPT-4 or Gemini 1.5.
3. **Budget Alert System:** Capped budget targets per category (Food, Transport, Bills, Entertainment, etc.) that monitor expenditures and trigger real-time system alerts at 80% and 100% threshold depletions.
4. **Professional Reports Generator:** Dynamic exports supporting instant CSV ledger compilation and beautiful, stylized, page-numbered PDF statement reports built using ReportLab, complete with AI highlights.
5. **Session & JWT Authentication:** Enterprise authentication middleware supporting standard stateful session cookies for browser clients, and stateless JWT Bearer token headers for REST API clients.
6. **Administrative Console:** Portal restricted to users with administrative roles to manage global registers, view system average aggregates, and track security audit trails.

---

## Project Repository Architecture

```
/project-root
│
├── app/
│   ├── __init__.py          # Flask factory, LoginManager, Global sidebar context registers
│   ├── config.py            # Local SQLite & production PostgreSQL environment config
│   ├── models.py            # SQLAlchemy Database schemas (User, Expense, Budget, etc.)
│   ├── routes/
│   │   ├── __init__.py
│   │   ├── auth.py          # Web Session & API JWT auth routes
│   │   ├── main.py          # Dashboard, Expenses page, Settings, Reports views
│   │   └── api.py           # REST API CRUD controllers & Chart data hooks
│   ├── services/
│   │   ├── __init__.py
│   │   ├── ai_service.py    # MoM calculations, linear budgeting, and anomalies rules
│   │   └── report_service.py# CSV string generator & ReportLab PDF statement builder
│   ├── templates/
│   │   ├── base.html        # Shared layout, glowing spots, real-time alert logs dropdown
│   │   ├── dashboard.html   # Aggregates, charts, quick add modal, AI feeds list
│   │   ├── expenses.html    # CRUD expense listing, category filters, receipts uploads
│   │   ├── budgets.html     # Capped budget forms and progress trackers
│   │   ├── reports.html     # Statement aggregates summary, download handles
│   │   ├── ai_insights.html # Habit score dials, MoM shift analysis, observations grid
│   │   ├── settings.html    # Profile configurations and passwords modifier
│   │   ├── admin.html       # Global stats registers and security audit feeds
│   │   └── auth/
│   │       ├── login.html   # Glassmorphic session sign-in form
│   │       └── register.html# Workspace sign-up form
│   └── static/
│       ├── css/
│       │   └── style.css    /* Premium stylesheet, variables, blurs, micro-animations */
│       └── js/
│           ├── app.js       /* Theme switcher, toasts notifications, modal triggers */
│           └── charts.js    /* Chart.js endpoints rendering & SVG score dials fill */
│
├── requirements.txt         # Declared python packages dependencies
├── run.py                   # App entry script (Seeds mock data automatically on first run!)
├── .env                     # Local environment settings
├── Dockerfile               # Production WSGI gunicorn container definition
├── docker-compose.yml       # Production Compose template (Flask + PostgreSQL)
└── README.md                # Full setup & developer documentation
```

---

## Quickstart Setup & Launch

### Prerequisites
- Python 3.11+ installed.
- Git (optional).

### 1. Set Up Virtual Environment
On Windows, open PowerShell in your workspace directory:
```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```

### 2. Install Project Dependencies
```powershell
pip install -r requirements.txt
```

### 3. Run Development Server
```powershell
python run.py
```
*Note: The application checks the database on boot. If empty, it automatically seeds it with rich multi-month transactions, budgets, notifications, and AI analysis records for testing!*

### 4. Log In with Pre-seeded Credentials
Access `http://127.0.0.1:5000` on your web browser:
- **Standard User Workspace:**
  - **Email:** `user@tracker.com` (or username `alex_stone`)
  - **Password:** `user123`
- **Admin Portal Workspace:**
  - **Email:** `admin@tracker.com` (or username `admin_workspace`)
  - **Password:** `admin123`

---

## Detailed REST API Documentation

Stateful AJAX calls or Stateless REST clients (e.g. Mobile Apps) can authorize calls by fetching a JWT Token and appending the header:
`Authorization: Bearer <your-jwt-token>`

### 1. Authentication Endpoints
- **POST `/api/jwt-auth`**
  - **Body (JSON):** `{"email": "user@tracker.com", "password": "user123"}`
  - **Returns:** `{ "token": "<jwt-token-string>", "expires_in_seconds": 7200, "user_id": 2 }`

### 2. Expenses CRUD Endpoints
- **GET `/api/expenses`**
  - Fetch user expenses ledger (returns top 50). Optional parameter: `?category=Food`.
- **POST `/api/expenses`**
  - **Body (JSON):** `{"title": "Organic Coffee", "amount": 6.80, "category": "Food", "date": "2026-05-23", "notes": "Roastery visit"}`
  - **Returns:** JSON object of the created expense.
- **DELETE `/api/expenses/<id>`**
  - Deletes transaction record and refunds running liquid balance.

### 3. Category Budgets Endpoints
- **GET `/api/budgets`**
  - Returns array of active monthly budget limit settings.
- **POST `/api/budgets`**
  - **Body (JSON):** `{"category": "Entertainment", "limit_amount": 250.00}`

### 4. Live Visual Analytics Endpoints (Used by Chart.js)
- **GET `/api/analytics/category-distribution`**
  - Returns sum aggregates grouped by categories.
- **GET `/api/analytics/monthly-trend`**
  - Returns 6-month historical outgoing trends.
- **GET `/api/analytics/budget-adherence`**
  - Returns limits vs actual spending arrays per category for bar chart rendering.

---

## AI Analytics Engine Customizing

### Statistical Engine Framework (`app/services/ai_service.py`)
- **MoM Category Spike Detection:** Compares the sum spent on category $X$ in the current month against the previous month. If spending has increased by more than **25%** MoM, a custom warning insight is generated.
- **Standard Deviation Anomaly Rule:** Historically computes the average transaction amount per category for the user. If a new transaction exceeds the historical average by more than **2.5 standard deviations** (minimum threshold of $100), an anomaly warning triggers.
- **Linear Outgoing Forecasting:** Pulls the last 3 months of outgoing totals, calculates a rolling moving average, computes a trend factor based on the direction of last month's spending, and forecasts next month's total cost.

### Upgrading to Gemini 1.5 / OpenAI GPT-4
The architecture is designed to be highly modular. To upgrade to Gemini 1.5, simply replace the placeholder inside `AIService.integrate_with_llm`:
```python
import google.generativeai as genai

def generate_llm_insights(user_id):
    user = User.query.get(user_id)
    raw_data = serialize_user_financials(user)
    
    # Configure Gemini SDK
    genai.configure(api_key=os.environ["GEMINI_API_KEY"])
    model = genai.GenerativeModel('gemini-1.5-flash')
    
    prompt = f"Analyze this user's transactional data and return 3 concise saving tips in JSON: {raw_data}"
    response = model.generate_content(prompt)
    
    return parse_json_to_insights(response.text)
```

---

## Production Deployment with Docker

The project is fully pre-configured for a PostgreSQL production multi-container setup.

### 1. Build and Run Container Service
Ensure you have Docker and Docker Compose installed, then execute:
```bash
docker-compose up --build
```
This builds the Flask application container, launches a persistent PostgreSQL 15-alpine server container, binds standard ports, and configures environment parameters seamlessly.

### 2. File Uploading Restrictions
Files uploaded via the browser (e.g. receipt invoices) are protected by a maximum file size restriction of **5MB** (`MAX_CONTENT_LENGTH`) and checked against standard allowed extensions: `.png, .jpg, .jpeg, .gif, .pdf`.

---

## Security Verification Framework

- **CSRF Protection:** Managed via standard global WTForms CSRF middleware, preventing cross-site scripting submissions.
- **Password Protection:** Handled via Werkzeug secure hashing protocols (`pbkdf2:sha256` iterations), protecting databases.
- **SQL Injection Prevention:** Enforced by using SQLAlchemy Object-Relational Mapping (ORM) parameterized bindings on all queries.
- **Stateless Session Guarding:** Enforced by verifying JWT Bearer token payloads via custom decorators on all sensitive REST endpoints.
