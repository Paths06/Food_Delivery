from flask import Blueprint, request, jsonify
from flask_jwt_extended import create_access_token
from flask_bcrypt import Bcrypt
from models import db, User, UserRole
from schemas import UserSchema
import logging

logger = logging.getLogger(__name__)

auth_bp = Blueprint('auth', __name__)
bcrypt = Bcrypt()
user_schema = UserSchema()

@auth_bp.route('/register', methods=['POST'])
def register():
    data = request.get_json()
    errors = user_schema.validate(data)
    if errors:
        return jsonify(errors), 400
    
    if User.query.filter_by(email=data['email']).first():
        logger.warning(f"Registration attempt failed: User already exists for email {data['email']}")
        return jsonify({"msg": "User already exists"}), 400
    
    # Default to Customer role if not specified, 
    # but prevent registering as Admin via this endpoint
    role = data.get('role', UserRole.CUSTOMER.value)
    if role == UserRole.ADMIN.value:
        logger.warning(f"Registration attempt blocked: User tried to register as Admin - email: {data['email']}")
        return jsonify({"msg": "Cannot register as Admin"}), 403

    hashed_password = bcrypt.generate_password_hash(data['password']).decode('utf-8')
    new_user = User(
        email=data['email'],
        password_hash=hashed_password,
        role=role
    )
    db.session.add(new_user)
    db.session.commit()
    
    logger.info(f"Checkpoint: New user registered - email: {data['email']}, role: {role}")
    return jsonify({"msg": "User created successfully"}), 201

@auth_bp.route('/login', methods=['POST'])
def login():
    data = request.get_json()
    email = data.get('email')
    password = data.get('password')
    
    user = User.query.filter_by(email=email).first()
    if not user or not bcrypt.check_password_hash(user.password_hash, password):
        logger.warning(f"Login attempt failed: Invalid credentials for email {email}")
        return jsonify({"msg": "Invalid email or password"}), 401
    
    if user.is_blocked:
        logger.warning(f"Login attempt blocked: User {email} is blocked")
        return jsonify({"msg": "User is blocked"}), 403
    
    access_token = create_access_token(identity=str(user.id))
    logger.info(f"Checkpoint: User login successful - email: {email}, role: {user.role}, id: {user.id}")
    return jsonify({
        "access_token": access_token,
        "user": {
            "id": user.id,
            "email": user.email,
            "role": user.role
        }
    }), 200
