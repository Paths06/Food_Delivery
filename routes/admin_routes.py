from flask import Blueprint, request, jsonify
from models import db, User, UserRole
from schemas import UserSchema
from utils.decorators import role_required
from flask_bcrypt import Bcrypt
import logging
from marshmallow import ValidationError

logger = logging.getLogger(__name__)

admin_bp = Blueprint('admin', __name__)
user_schema = UserSchema()
users_schema = UserSchema(many=True)
bcrypt = Bcrypt()

@admin_bp.route('/users', methods=['GET'])
@role_required([UserRole.ADMIN.value])
def get_users():
    users = User.query.all()
    return jsonify(users_schema.dump(users)), 200

@admin_bp.route('/users', methods=['POST'])
@role_required([UserRole.ADMIN.value])
def create_user():
    try:
        data = user_schema.load(request.get_json())
    except ValidationError as err:
        return jsonify(err.messages), 400
    
    if User.query.filter_by(email=data['email']).first():
        return jsonify({"msg": "User already exists"}), 400
    
    hashed_password = bcrypt.generate_password_hash(data['password']).decode('utf-8')
    new_user = User(
        email=data['email'],
        password_hash=hashed_password,
        role=data['role']
    )
    db.session.add(new_user)
    db.session.commit()
    logger.info(f"Checkpoint [Admin Action]: New user created - Email: {new_user.email}, Role: {new_user.role}")
    return jsonify(user_schema.dump(new_user)), 201

@admin_bp.route('/users/<int:id>', methods=['PUT'])
@role_required([UserRole.ADMIN.value])
def update_user(id):
    user = User.query.get_or_404(id)
    try:
        # Load data, allowing partial updates for PUT in this context
        data = user_schema.load(request.get_json(), partial=True)
    except ValidationError as err:
        return jsonify(err.messages), 400
    
    # Built-in admin protection
    if user.email == "admin@fooddelivery.com" and 'email' in data and data['email'] != user.email:
         return jsonify({"msg": "Cannot change built-in admin email"}), 403

    user.email = data.get('email', user.email)
    user.role = data.get('role', user.role)
    if 'password' in data:
        user.password_hash = bcrypt.generate_password_hash(data['password']).decode('utf-8')
    
    db.session.commit()
    return jsonify(user_schema.dump(user)), 200

@admin_bp.route('/users/<int:id>/block', methods=['PATCH'])
@role_required([UserRole.ADMIN.value])
def block_user(id):
    user = User.query.get_or_404(id)
    if user.email == "admin@fooddelivery.com":
        return jsonify({"msg": "Cannot block built-in admin"}), 403
        
    data = request.get_json()
    user.is_blocked = data.get('is_blocked', not user.is_blocked)
    db.session.commit()
    logger.info(f"Checkpoint [Admin Action]: User status changed - ID: {id}, Email: {user.email}, IsBlocked: {user.is_blocked}")
    return jsonify(user_schema.dump(user)), 200

@admin_bp.route('/users/<int:id>', methods=['DELETE'])
@role_required([UserRole.ADMIN.value])
def delete_user(id):
    user = User.query.get_or_404(id)
    if user.email == "admin@fooddelivery.com":
        return jsonify({"msg": "Cannot delete built-in admin"}), 403
        
    # Check if user has orders
    if user.orders:
        logger.warning(f"Deletion blocked: User {id} has existing orders.")
        return jsonify({"msg": "Cannot delete user with existing orders. Please block them instead."}), 400
        
    # Check if user owns restaurants with orders
    for res in user.restaurants:
        if res.orders:
            logger.warning(f"Deletion blocked: User {id} owns restaurant {res.id} with existing orders.")
            return jsonify({"msg": f"Cannot delete user who owns a restaurant ({res.name}) with existing orders."}), 400

    db.session.delete(user)
    db.session.commit()
    logger.info(f"Checkpoint [Admin Action]: User deleted - ID: {id}, Email: {user.email}")
    return jsonify({"msg": "User deleted"}), 200
