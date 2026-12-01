# FastFoodSystem

A Flask-based fast-food restaurant management and customer ordering system designed to simplify daily restaurant operations. The platform provides tools for administrators and kitchen staff while allowing customers to register, browse the menu and place collection orders.

**Repository:** [FastFoodSystem on GitHub](https://github.com/Lisakhanya5962/FastFoodSystem)

---

## Overview

FastFoodSystem is a web-based restaurant management application built with Python and Flask.

It brings restaurant administration, kitchen operations, inventory management and customer ordering together in one platform.

The system uses role-based access control to provide different functionality to administrators, kitchen staff and customers.

## Key Features

### 1. Authentication and User Management
- Secure user registration and login.
- Administrator, Kitchen Staff and Customer roles.
- Password hashing.
- Role-based access control.
- Forgot-password and password-reset functionality.
- Email-based password reset links.
- Protected application routes.

### 2. Customer Portal
- Customer account registration and login.
- Browse available menu products.
- View product information and prices.
- Place food orders for collection.
- View order history.
- Track individual order details and status.
- Access only the customer's own orders.

### 3. Administrator Dashboard
- Overview of restaurant operations.
- Order and product statistics.
- Access to management modules.
- Centralised restaurant administration.

### 4. Menu Management
- Create and manage menu categories.
- Add, edit and view products.
- Upload product images.
- Manage product availability.
- Configure product recipes and batch yields.

### 5. Order Management
- Create and view customer orders.
- Manage order statuses.
- Record order information and items.
- Track payment status and payment methods.
- Enforce payment requirements before collection.

### 6. Kitchen Management
- Dedicated kitchen dashboard.
- View incoming orders.
- Accept and prepare orders.
- Update preparation stages.
- Mark orders as ready for collection.
- Track order progress.

### 7. Inventory Management
- Manage ingredients.
- Record stock purchases.
- Manage suppliers.
- Monitor ingredient quantities.
- Configure reorder levels.
- Identify low-stock ingredients.
- Record stock movements.

### 8. Sales and Reporting
- View sales summaries.
- Track cash and card transactions.
- Filter sales transactions.
- Generate date-based sales reports.
- Export sales reports to CSV.

### 9. Expense Management
- Record business expenses.
- View expense history.
- Filter expenses by date.
- Monitor expense totals.

---

## User Roles and Permissions

| Role | Main permissions |
|---|---|
| Administrator | Manage menu, inventory, suppliers, purchases, expenses, orders and payments |
| Kitchen Staff | View orders and manage kitchen preparation stages |
| Customer | Register, browse the menu, place orders and view personal order history |

Access to protected functionality is controlled through role-based permissions.

## Technology Stack

| Area | Technologies |
|---|---|
| Backend | Python, Flask |
| Database | SQLite, SQLAlchemy |
| Database migrations | Flask-Migrate, Alembic |
| Authentication | Flask-Login |
| Forms and security | Flask-WTF, WTForms |
| Frontend | HTML, CSS, JavaScript, Bootstrap |
| Templates | Jinja2 |
| Email | Flask-Mail, SMTP |
| Environment configuration | python-dotenv |
| Testing | pytest |
| Version control | Git, GitHub |

## Project Structure

```text
FastFoodSystem/
│
├── app/
│   ├── models/
│   ├── routes/
│   │   ├── auth.py
│   │   ├── customer.py
│   │   ├── inventory.py
│   │   ├── menu.py
│   │   └── orders.py
│   │
│   ├── templates/
│   │   ├── auth/
│   │   ├── customer/
│   │   ├── dashboard/
│   │   ├── expenses/
│   │   ├── inventory/
│   │   ├── kitchen/
│   │   ├── menu/
│   │   ├── orders/
│   │   └── sales/
│   │
│   ├── static/
│   ├── utils/
│   ├── extensions.py
│   └── __init__.py
│
├── migrations/
│   └── versions/
│
├── tests/
│   ├── conftest.py
│   ├── test_app.py
│   └── test_auth.py
│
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
git clone https://github.com/Lisakhanya5962/FastFoodSystem.git
cd FastFoodSystem
```

### 2. Create a virtual environment

```bash
python -m venv .venv
```

Activate it on Windows:

```powershell
.venv\Scripts\Activate.ps1
```

### 3. Install dependencies

```bash
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### 4. Configure environment variables

Create your local environment file:

```powershell
Copy-Item .env.example .env
```

Open `.env` and configure the required values using `.env.example` as a reference.

Example:

```env
APP_ENV=development
SECRET_KEY=replace-with-a-secure-random-secret
DATABASE_URL=
```

Configure the SMTP settings required for password-reset emails if you want to use that functionality.

**Important:** Never commit your actual `.env` file, secret keys, email credentials or production database credentials.

### 5. Apply database migrations

```bash
python -m flask --app run.py db upgrade
```

### 6. Create an administrator account

```bash
python create_admin.py
```

Follow the prompts to create your administrator account.

### 7. Create a kitchen staff account

```bash
python create_staff.py
```

Follow the prompts to create a kitchen staff account.

Customers can register through the application's registration page.

### 8. Run the application

```bash
python run.py
```

Open your browser:

```text
http://127.0.0.1:5000/
```

## Running Automated Tests

The project includes automated tests for application functionality, authentication, role permissions, order management and payment workflows.

Install the test dependency if necessary:

```bash
pip install pytest
```

Run the test suite:

```bash
python -m pytest -v
```

**Latest test result:** 26 tests passing.

## Account Management Scripts

| Script | Purpose |
|---|---|
| `create_admin.py` | Create an administrator account |
| `create_staff.py` | Create a kitchen staff account |
| `reset_admin.py` | Reset an administrator password |

These scripts request passwords interactively rather than storing passwords in source code.

## Security Considerations

- Passwords are stored using secure password hashing.
- Role-based access controls protect restricted routes.
- CSRF protection is enabled for forms.
- Environment variables are used for sensitive configuration.
- Database migrations manage schema changes.
- Customer order access is restricted to the authenticated customer.
- Local databases, uploaded files and environment secrets are excluded from version control.

For production deployment, configure HTTPS, a secure production database, a strong secret key, secure SMTP credentials and appropriate hosting settings.

## Project Status

FastFoodSystem is an ongoing development project.

The application currently includes customer accounts, customer ordering, password-reset functionality, restaurant administration, kitchen operations, inventory management, sales reporting and expense management.

## Future Improvements

- WhatsApp order notifications.
- Improved customer order notifications.
- Further inventory and recipe stock integration.
- Enhanced sales analytics and reporting.
- Production deployment and hosting.

## Author

**Lisakhanya Mbusi**

- GitHub: [Lisakhanya5962](https://github.com/Lisakhanya5962)
- Portfolio: [View Portfolio](https://lisakhanya5962.github.io/Portfolio/)