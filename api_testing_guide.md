# API Testing Guide - FoodFlow

This guide provides role-based instructions for testing the FoodFlow API. Every action in the system—from authentication to administrative lockdowns—is available via this REST API.

## Prerequisites
- **Base URL**: `http://localhost:6587`
- **Built-in Admin Account**: email: `admin@fooddelivery.com` | password: `admin123` (Protected from deletion)

---

## 1. Authentication (REST API)

### Register & Login
```bash
# Register any role: 'customer', 'restaurant_owner', or 'admin'
curl -X POST http://localhost:6587/auth/register \
     -H "Content-Type: application/json" \
     -d '{"email": "test@example.com", "password": "password123", "role": "customer"}' | jq

# Login to receive JWT access_token
curl -X POST http://localhost:6587/auth/login \
     -H "Content-Type: application/json" \
     -d '{"email": "test@example.com", "password": "password123"}' | jq
```

---

## 2. Customer Journey (Discover & Order)

### Steps
1. **Discover**: `GET /restaurants`
2. **Browse Menu**: `GET /meals/restaurant/<id>`
3. **Order**: `POST /orders` (Supports `tip_amount` and `coupon_code`)
4. **History**: `GET /orders`
5. **Detail**: `GET /orders/<id>` (Includes full timeline history)

---

## 3. Owner Journey (Manage & Fulfill)

### Steps
1. **Register**: `POST /restaurants`
2. **View Mine**: `GET /restaurants` (Automatically filtered to show only YOURS)
3. **Add Meals**: `POST /meals`
4. **Incoming**: `GET /orders`
5. **Update Status**: `PATCH /orders/<id>/status` (`Processing` ➔ `In Route` ➔ `Delivered`)

---

## 4. Administrator Journey (Full System Control)

Admins have full CRUD access to **Users**, **Restaurants**, and **Meals**.

### User Management
```bash
# Get all users (Any role)
curl -X GET http://localhost:6587/admin/users -H "Authorization: Bearer <ADMIN_TOKEN>" | jq

# Block/Unblock a user
curl -X POST http://localhost:6587/admin/users/<id>/block -H "Authorization: Bearer <ADMIN_TOKEN>" | jq
```

### Restaurant & Meal Management
> [!IMPORTANT]
> Admins can modify **ANY** restaurant or meal, regardless of ownership. The endpoints are the same as the Owner Journey but without ownership restrictions for the Admin token.

---

## 5. Order Status Lifecycle (Patching)

| Role | Valid Moves |
| :--- | :--- |
| **Owner/Admin** | `Placed` ➔ `Processing` ➔ `In Route` ➔ `Delivered` |
| **Customer** | `Placed/Processing` ➔ `Canceled` OR `Delivered` ➔ `Received` |
| **Admin** | Can move orders to **any** valid state in the transition map. |

---

## Toggling Restaurant Availability (Go Offline)
Owners can "deactivate" their restaurant to stop receiving orders without deleting history.

#### 1. Deactivate (Go Offline)
```bash
curl -X PUT http://127.0.0.1:6587/restaurants/<id> \
     -H "Authorization: Bearer <OWNER_TOKEN>" \
     -H "Content-Type: application/json" \
     -d '{"is_active": false}'
```

#### 2. Verify Enforcement
- Customers calling `GET /restaurants` will no longer see this ID.
- Any `POST /orders` to this ID will return a `400 Bad Request`.

---
