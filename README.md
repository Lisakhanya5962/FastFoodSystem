# FastFoodSystem

A Flask-based restaurant management system designed to simplify daily fast-food restaurant operations through a centralised management platform.

## Overview

FastFoodSystem provides restaurant administrators and kitchen staff with tools to manage orders, menu items, inventory, sales and expenses.

The application includes a public landing page and a staff authentication system with role-based access.

## Features

### Authentication and Access Control
- Staff login and logout.
- Administrator and kitchen staff roles.
- Role-based dashboard access.
- Protected management routes.
- Secure password hashing.

### Dashboard
- Overview of restaurant operations.
- Order and product statistics.
- Quick access to management modules.

### Menu Management
- Create and manage menu categories.
- Add, edit and view products.
- Upload product images.
- Manage product availability.

### Order Management
- Create and view customer orders.
- Manage order statuses.
- Record customer and order information.
- Track payment status and payment methods.

### Kitchen Management
- Dedicated kitchen dashboard.
- View incoming orders.
- Manage order preparation stages.
- Track orders ready for collection.

### Inventory Management
- Manage ingredients.
- Monitor quantities and reorder levels.
- Identify low-stock and out-of-stock ingredients.
- Review stock information.

### Sales and Reporting
- View sales summaries.
- Track cash and card transactions.
- Filter sales transactions.
- Generate date-based sales reports.
- Export sales reports to CSV.

### Expense Management
- Record business expenses.
- View expense history.
- Filter expenses by date.
- Monitor expense totals.

## Technology Stack

| Area | Technologies |
|---|---|
| Backend | Python, Flask |
| Database | SQLAlchemy, SQLite |
| Database migrations | Flask-Migrate, Alembic |
| Authentication | Flask-Login |
| Forms and security | Flask-WTF, WTForms |
| Frontend | HTML, CSS, JavaScript, Bootstrap |
| Templates | Jinja2 |
| Environment configuration | python-dotenv |
| Version control | Git |

## Project Structure

```text
FastFoodSystem/
│
├── app/
│   ├── models/
│   ├── routes/
│   ├── static/
│   │   ├── css/
│   │   ├── icons/
│   │   ├── images/
│   │   ├── js/
│   │   └── uploads/
│   ├── templates/
│   │   ├── auth/
│   │   ├── dashboard/
│   │   ├── expenses/
│   │   ├── inventory/
│   │   ├── kitchen/
│   │   ├── menu/
│   │   ├── orders/
│   │   └── sales/
│   ├── extensions.py
│   └── __init__.py
│
├── migrations/
├── config.py
├── create_admin.py
├── create_staff.py
├── reset_admin.py
├── requirements.txt
├── run.py
├── .env.example
└── .gitignore
```

## Installation and Setup

### 1. Clone the repository

```bash
git clone YOUR_GITHUB_REPOSITORY_URL
cd FastFoodSystem
```

Replace `YOUR_GITHUB_REPOSITORY_URL` with the actual repository URL.

### 2. Create a virtual environment

```bash
python -m venv .venv
```

Activate it on Windows:

```bash
.venv\Scripts\activate
```

### 3. Install dependencies

```bash
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### 4. Configure environment variables

Create your local environment file:

```bash
copy .env.example .env
```

Open `.env` and replace the placeholder secret with a secure random value.

Example:

```env
APP_ENV=development
SECRET_KEY=replace-with-your-own-secure-secret
DATABASE_URL=
```

Keep your actual `.env` file private. Never commit secret keys or production credentials.

When `DATABASE_URL` is left blank, the application uses its configured local database.

### 5. Apply database migrations

```bash
python -m flask --app run.py db upgrade
```

### 6. Create an administrator account

```bash
python create_admin.py
```

Follow the prompts to enter the administrator's details and password.

### 7. Create a kitchen staff account

```bash
python create_staff.py
```

Follow the prompts to create a kitchen staff account.

### 8. Run the application

```bash
python run.py
```

Open your browser:

```text
http://127.0.0.1:5000/
```

## Account Management

The project includes the following account-management scripts:

| Script | Purpose |
|---|---|
| `create_admin.py` | Create the initial administrator account |
| `create_staff.py` | Create a kitchen staff account |
| `reset_admin.py` | Reset an administrator password |

These scripts request passwords interactively rather than storing them in source code.

## Security Considerations

- Environment variables are used for application configuration.
- Production configuration requires a secret key.
- Passwords are stored as hashes.
- Protected routes enforce access permissions.
- Local databases, uploaded files and environment secrets are excluded from version control.

For production deployment, configure a secure secret key, production database, HTTPS and appropriate hosting settings.

## Project Status

FastFoodSystem is an ongoing development project. Its core restaurant management modules include authentication, menu management, orders, kitchen operations, inventory, sales and expenses.

## Author

**Lisakhanya Mbusi**

GitHub: [Lisakhanya5962](https://github.com/Lisakhanya5962)

Portfolio: [View Portfolio](https://lisakhanya5962.github.io/Portfolio/)