import pytest
from app import app, db, bcrypt
from models import User, UserRole, Restaurant, Meal, Order, OrderStatus
import json

@pytest.fixture
def client():
    app.config['TESTING'] = True
    app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///:memory:'
    with app.test_client() as client:
        with app.app_context():
            db.create_all()
            # Seed admin if not exists
            if not User.query.filter_by(email="admin@fooddelivery.com").first():
                admin = User(
                    email="admin@fooddelivery.com",
                    password_hash=bcrypt.generate_password_hash("admin123").decode('utf-8'),
                    role=UserRole.ADMIN.value
                )
                db.session.add(admin)
                db.session.commit()
        yield client
        with app.app_context():
            db.drop_all()

def auth_header(client, email, password):
    resp = client.post('/auth/login', json={'email': email, 'password': password})
    token = resp.get_json()['access_token']
    return {'Authorization': f'Bearer {token}'}

def test_registration_and_login(client):
    # Register customer
    resp = client.post('/auth/register', json={
        'email': 'customer@test.com',
        'password': 'password123',
        'role': 'customer'
    })
    assert resp.status_code == 201
    
    # Login customer
    resp = client.post('/auth/login', json={
        'email': 'customer@test.com',
        'password': 'password123'
    })
    assert resp.status_code == 200
    assert 'access_token' in resp.get_json()

def test_restaurant_and_meal_crud(client):
    # Register Owner
    client.post('/auth/register', json={
        'email': 'owner@test.com',
        'password': 'password123',
        'role': 'restaurant_owner'
    })
    headers = auth_header(client, 'owner@test.com', 'password123')
    
    # Create Restaurant
    resp = client.post('/restaurants', headers=headers, json={
        'name': 'PIZZA HUB',
        'description': 'Best pizza in town'
    })
    assert resp.status_code == 201
    res_id = resp.get_json()['id']
    
    # Create Meal
    resp = client.post('/meals', headers=headers, json={
        'name': 'Margherita',
        'price': 10.99,
        'restaurant_id': res_id
    })
    assert resp.status_code == 201
    meal_id = resp.get_json()['id']
    
    # Update Meal
    resp = client.put(f'/meals/{meal_id}', headers=headers, json={
        'price': 12.99
    })
    assert resp.status_code == 200
    assert resp.get_json()['price'] == 12.99

def test_order_flow(client):
    # Setup Owner, Restaurant, Meal
    client.post('/auth/register', json={'email': 'owner@test.com', 'password': 'password123', 'role': 'restaurant_owner'})
    owner_headers = auth_header(client, 'owner@test.com', 'password123')
    res_resp = client.post('/restaurants', headers=owner_headers, json={'name': 'R1'})
    res_id = res_resp.get_json()['id']
    meal_resp = client.post('/meals', headers=owner_headers, json={'name': 'M1', 'price': 10, 'restaurant_id': res_id})
    meal_id = meal_resp.get_json()['id']
    
    # Setup Customer
    client.post('/auth/register', json={'email': 'cus@test.com', 'password': 'password123', 'role': 'customer'})
    cus_headers = auth_header(client, 'cus@test.com', 'password123')
    
    # Place Order
    resp = client.post('/orders', headers=cus_headers, json={
        'restaurant_id': res_id,
        'items': [{'meal_id': meal_id, 'quantity': 2}],
        'tip_amount': 2.0,
        'coupon_code': 'SAVE10'
    })
    assert resp.status_code == 201
    order_id = resp.get_json()['id']
    assert resp.get_json()['total_amount'] == 20.0 - 2.0 + 2.0 # 20 - 10% + 2 = 20
    
    # Start Processing (Owner)
    resp = client.patch(f'/orders/{order_id}/status', headers=owner_headers, json={'status': 'Processing'})
    assert resp.status_code == 200
    
    # Cancel (Owner) - Should be allowed from Processing
    resp = client.patch(f'/orders/{order_id}/status', headers=owner_headers, json={'status': 'Canceled'})
    assert resp.status_code == 200

def test_admin_protections(client):
    admin_headers = auth_header(client, 'admin@fooddelivery.com', 'admin123')
    
    # Try to delete built-in admin
    admin_id = 1 # Assuming it's the first one
    resp = client.delete(f'/admin/users/{admin_id}', headers=admin_headers)
    assert resp.status_code == 403
    assert "Cannot delete built-in admin" in resp.get_json()['msg']
    
    # Block a user
    client.post('/auth/register', json={'email': 'baduser@example.com', 'password': 'password123', 'role': 'customer'})
    user = User.query.filter_by(email='baduser@example.com').first()
    resp = client.patch(f'/admin/users/{user.id}/block', headers=admin_headers, json={'is_blocked': True})
    assert resp.status_code == 200
    
    # Try logging in as blocked user
    resp = client.post('/auth/login', json={'email': 'baduser@example.com', 'password': 'password123'})
    assert resp.status_code == 403

def test_protected_restaurant_deletion(client):
    # Setup Owner, Restaurant, Meal, and Order
    client.post('/auth/register', json={'email': 'owner@test.com', 'password': 'password123', 'role': 'restaurant_owner'})
    owner_headers = auth_header(client, 'owner@test.com', 'password123')
    res_resp = client.post('/restaurants', headers=owner_headers, json={'name': 'R1'})
    res_id = res_resp.get_json()['id']
    meal_resp = client.post('/meals', headers=owner_headers, json={'name': 'M1', 'price': 10, 'restaurant_id': res_id})
    meal_id = meal_resp.get_json()['id']
    
    client.post('/auth/register', json={'email': 'cus@test.com', 'password': 'password123', 'role': 'customer'})
    cus_headers = auth_header(client, 'cus@test.com', 'password123')
    client.post('/orders', headers=cus_headers, json={'restaurant_id': res_id, 'items': [{'meal_id': meal_id, 'quantity': 1}]})
    
    # Try deleting restaurant with order history
    resp = client.delete(f'/restaurants/{res_id}', headers=owner_headers)
    assert resp.status_code == 400
    assert "Cannot delete restaurant with existing orders" in resp.get_json()['msg']

def test_protected_user_deletion(client):
    admin_headers = auth_header(client, 'admin@fooddelivery.com', 'admin123')
    
    # Create customer and place an order
    client.post('/auth/register', json={'email': 'cus2@test.com', 'password': 'password123', 'role': 'customer'})
    cus_headers = auth_header(client, 'cus2@test.com', 'password123')
    
    # Setup a restaurant/meal for the order
    client.post('/auth/register', json={'email': 'owner2@test.com', 'password': 'password123', 'role': 'restaurant_owner'})
    owner_headers = auth_header(client, 'owner2@test.com', 'password123')
    res_resp = client.post('/restaurants', headers=owner_headers, json={'name': 'R2'})
    res_id = res_resp.get_json()['id']
    meal_resp = client.post('/meals', headers=owner_headers, json={'name': 'M2', 'price': 10, 'restaurant_id': res_id})
    meal_id = meal_resp.get_json()['id']
    
    client.post('/orders', headers=cus_headers, json={'restaurant_id': res_id, 'items': [{'meal_id': meal_id, 'quantity': 1}]})
    
    # Try deleting customer with order history
    cus_user = User.query.filter_by(email='cus2@test.com').first()
    resp = client.delete(f'/admin/users/{cus_user.id}', headers=admin_headers)
    assert resp.status_code == 400
    assert "Cannot delete user with existing orders" in resp.get_json()['msg']
    
    # Try deleting owner with restaurant that has orders
    owner_user = User.query.filter_by(email='owner2@test.com').first()
    resp = client.delete(f'/admin/users/{owner_user.id}', headers=admin_headers)
    assert resp.status_code == 400
    assert "Cannot delete user who owns a restaurant" in resp.get_json()['msg']

def test_restaurant_deactivation_and_order_blocking(client):
    # Setup Owner and Restaurant
    client.post('/auth/register', json={'email': 'owner3@test.com', 'password': 'password123', 'role': 'restaurant_owner'})
    owner_headers = auth_header(client, 'owner3@test.com', 'password123')
    res_resp = client.post('/restaurants', headers=owner_headers, json={'name': 'R3'})
    res_id = res_resp.get_json()['id']
    meal_resp = client.post('/meals', headers=owner_headers, json={'name': 'M3', 'price': 10, 'restaurant_id': res_id})
    meal_id = meal_resp.get_json()['id']
    
    # Setup Customer
    client.post('/auth/register', json={'email': 'cus3@test.com', 'password': 'password123', 'role': 'customer'})
    cus_headers = auth_header(client, 'cus3@test.com', 'password123')
    
    # Deactivate Restaurant
    resp = client.put(f'/restaurants/{res_id}', headers=owner_headers, json={'is_active': False})
    assert resp.status_code == 200
    assert resp.get_json()['is_active'] == False
    
    # Verify Customer DOES NOT see inactive restaurant
    resp = client.get('/restaurants', headers=cus_headers)
    restaurants = resp.get_json()
    assert all(r['id'] != res_id for r in restaurants)
    
    # Try placing order from inactive restaurant
    resp = client.post('/orders', headers=cus_headers, json={
        'restaurant_id': res_id,
        'items': [{'meal_id': meal_id, 'quantity': 1}]
    })
    assert resp.status_code == 400
    assert "is currently offline" in resp.get_json()['msg']
    
    # Reactivate and verify
    client.put(f'/restaurants/{res_id}', headers=owner_headers, json={'is_active': True})
    resp = client.get('/restaurants', headers=cus_headers)
    assert any(r['id'] == res_id for r in resp.get_json())

def test_blocked_owner_order_blocking(client):
    admin_headers = auth_header(client, 'admin@fooddelivery.com', 'admin123')
    
    # Setup Owner and Restaurant
    client.post('/auth/register', json={'email': 'blocked_owner@test.com', 'password': 'password123', 'role': 'restaurant_owner'})
    owner_headers = auth_header(client, 'blocked_owner@test.com', 'password123')
    res_resp = client.post('/restaurants', headers=owner_headers, json={'name': 'Blocked Rest'})
    res_id = res_resp.get_json()['id']
    meal_resp = client.post('/meals', headers=owner_headers, json={'name': 'M4', 'price': 10, 'restaurant_id': res_id})
    meal_id = meal_resp.get_json()['id']
    
    # Setup Customer
    client.post('/auth/register', json={'email': 'cus4@test.com', 'password': 'password123', 'role': 'customer'})
    cus_headers = auth_header(client, 'cus4@test.com', 'password123')
    
    # Admin blocks owner
    owner = User.query.filter_by(email='blocked_owner@test.com').first()
    client.patch(f'/admin/users/{owner.id}/block', headers=admin_headers, json={'is_blocked': True})
    
    # Verify Customer DOES NOT see restaurant of blocked owner
    resp = client.get('/restaurants', headers=cus_headers)
    assert all(r['id'] != res_id for r in resp.get_json())
    
    # Try placing order
    resp = client.post('/orders', headers=cus_headers, json={
        'restaurant_id': res_id,
        'items': [{'meal_id': meal_id, 'quantity': 1}]
    })
    assert resp.status_code == 400
    assert "offline or unavailable" in resp.get_json()['msg']

def test_blocked_customer_access(client):
    admin_headers = auth_header(client, 'admin@fooddelivery.com', 'admin123')
    
    # Setup Customer
    client.post('/auth/register', json={'email': 'blocked_cus@test.com', 'password': 'password123', 'role': 'customer'})
    cus_headers = auth_header(client, 'blocked_cus@test.com', 'password123')
    
    # Admin blocks customer
    cus = User.query.filter_by(email='blocked_cus@test.com').first()
    client.patch(f'/admin/users/{cus.id}/block', headers=admin_headers, json={'is_blocked': True})
    
    # Verify Customer is blocked from discovery with valid token
    resp = client.get('/restaurants', headers=cus_headers)
    assert resp.status_code == 403
    assert "User is blocked" in resp.get_json()['msg']
    
    # Verify Customer is blocked from order history with valid token
    resp = client.get('/orders', headers=cus_headers)
    assert resp.status_code == 403
    assert "User is blocked" in resp.get_json()['msg']

