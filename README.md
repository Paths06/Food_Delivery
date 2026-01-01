# FoodFlow: Food Delivery API

FoodFlow is a high-performance, secure, and production-ready RESTful API designed for a modern multi-tenant food delivery ecosystem. Built with Python and Flask, it features a robust role-based access control (RBAC) system, real-time security enforcement, and strict data integrity protections.

---

## Tech Stack

*   **Runtime**: Python 3.9+ 
*   **Web Framework**: Flask (Blueprint Architecture)
*   **Database/ORM**: SQLAlchemy (SQLite for portability, PostgreSQL compatible)
*   **Security**: JWT (Stateless Authentication), Bcrypt (Password Hashing)
*   **Schema**: Marshmallow (Strict Request/Response Validation)
*   **Testing**: Pytest (functional & integration test suite)

---

## Key Features

### Real-Time Security & RBAC
- **Unified Block Check**: Immediate enforcement of admin-blocked accounts across all active sessions. 
- **Granular Permissions**: Three-tier system (Customer, Restaurant Owner, Admin) with enforced data isolation.
- **JWT Protection**: Stateless, persistent authentication that survives server restarts.

### Multi-Tenant Restaurant Management
- **Catalog Control**: Owners manage their own meals, descriptions, and pricing with zero cross-tenant leakage.
- **Self-Deactivation**: Restaurants can toggle their online status (`is_active`) to pause orders without losing history.

### Precision Order Lifecycle
- **Status State Machine**: Strictly enforced transitions (e.g., cannot skip from `Placed` to `Delivered`).
- **Audit Trails**: Full historical logging of status changes with microsecond timestamps.
- **Financial Integrity**: Locks in prices at the moment of order placement to protect against menu changes.

---

## Project Structure

```text
├── app.py              # Application entry point & factory
├── models.py           # Database models & relationships
├── schemas.py          # Marshmallow data validation logic
├── config.py           # Environment-based configuration
├── routes/             # Controller layer (Blueprints)
│   ├── auth.py         # Login, Registration, JWT generation
│   ├── admin_routes.py # User/Restaurant oversight & moderation
│   └── ...             # Restaurant, Meal, and Order logic
├── utils/              # Shared decorators & helper functions
└── instance/           # Local SQLite storage (excluded from Git)
```

---

## Getting Started

### 1. Environment Setup
Clone the repository and install the dependencies:
```bash
pip3 install -r requirements.txt
```

### 2. Configuration
Copy the template and set your secure secret keys:
```bash
cp .env.example .env
```

### 3. Run the Server
Initialization automatically seeds a built-in admin account.
```bash
python3 app.py
```
*API is available at `http://127.0.0.1:6587`.*

---

## Quality Assurance

We maintain a comprehensive functional test suite that covers the entire business logic and security perimeter.

**Execute full suite**:
```bash
python3 -m pytest test_app.py
```

---

## Extended Documentation

Refer to the internal guides for deep technical details:
- [API testing guide](api_testing_guide.md): Standard request examples for every role.
