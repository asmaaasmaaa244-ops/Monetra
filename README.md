# 💰 Monetra — Personal Finance Tracker
### Track · Plan · Grow

Monetra is a full-stack personal finance management web application designed to help users track income and expenses, manage budgets, monitor financial activities, and make smarter financial decisions.

It provides an interactive dashboard, transaction management, financial reports, budgeting tools, and useful financial calculators through a responsive and user-friendly interface.

## 🚀 Live Demo

**Live Application:** [Monetra](https://monetra-app-production.up.railway.app/)

**GitHub Repository:** [Monetra](https://github.com/asmaaasmaaa244-ops/Monetra)

---
## 🎥 How to Use Monetra

Watch our application walkthrough to explore Monetra's features and learn how to use the platform.

[▶️ Watch Monetra Demo Video](./How%20To%20Use%20MONETRA.mp4)

---
## ✨ Features

### 📊 Dashboard
- Financial overview and summary cards.
- Income and expense tracking.
- Spending visualization.
- Budget alerts.
- Saving goals and progress tracking.
- Recent transactions.

### 💳 Transactions Management
- Add, edit, and delete transactions.
- Income and expense categorization.
- Search and filter transactions.
- Wallet management.
- Recurring transactions.

### 🎯 Budgets & Goals
- Monthly spending limits.
- Category-based budgets.
- Budget alerts.
- Saving goals management.
- Track saving contributions.

### 📈 Financial Reports
- Spending analysis by category.
- Income vs. expense comparisons.
- Interactive charts.
- CSV export.
- Print-to-PDF functionality.

### 🛠️ Financial Tools
- Student allowance calculator.
- Bill splitting calculator.
- Gam3eya calculator.
- Freelancer reserve calculator.
- Business profit calculator.
- Currency conversion helper.

### 🌐 User Experience
- Responsive interface.
- English and Arabic language support.
- RTL layout support.
- Light and dark themes.
- User authentication.

---

## 🧰 Tech Stack

### Frontend
- HTML5
- CSS3
- Bootstrap 5
- Vanilla JavaScript
- Chart.js
- Bootstrap Icons

### Backend
- Python
- FastAPI
- Uvicorn
- SQLAlchemy
- Pydantic
- PyJWT

### Database
- SQLite
- PostgreSQL
- Psycopg

### Testing & Deployment
- Pytest
- HTTPX
- Docker
- Railway
- Git & GitHub

---

## 📁 Project Structure

```text
Monetra/
│
├── frontend/
│   ├── index.html
│   ├── register.html
│   ├── dashboard.html
│   ├── transactions.html
│   ├── budgets.html
│   ├── reports.html
│   ├── account.html
│   ├── tools.html
│   ├── app.js
│   ├── style.css
│   ├── auth.css
│   └── assets/
│
├── backend/
│   ├── app/
│   │   ├── routers/
│   │   ├── services/
│   │   ├── config.py
│   │   ├── database.py
│   │   ├── main.py
│   │   ├── models.py
│   │   ├── schemas.py
│   │   └── security.py
│   │
│   ├── tests/
│   ├── requirements.txt
│   └── monetra.db
│
├── Dockerfile
├── .dockerignore
├── .gitignore
└── README.md
```

---

## ⚙️ Installation & Setup

### 1. Clone the Repository

```bash
git clone https://github.com/asmaaasmaaa244-ops/Monetra.git
cd Monetra
```

### 2. Backend Setup

Navigate to the backend directory:

```bash
cd backend
```

Create a virtual environment:

```bash
python -m venv .venv
```

Activate it on Windows:

```bash
.venv\Scripts\activate
```

Install dependencies:

```bash
pip install -r requirements.txt
```

### 3. Run the Backend

Start the FastAPI server:

```bash
uvicorn app.main:app --reload
```

The API will be available at:

`http://127.0.0.1:8000`

### 4. API Documentation

FastAPI automatically provides interactive API documentation:

- Swagger UI: `http://127.0.0.1:8000/docs`
- ReDoc: `http://127.0.0.1:8000/redoc`

### 5. Frontend Setup

Open the `frontend` directory and run the application using a local development server.

---

## 🧪
