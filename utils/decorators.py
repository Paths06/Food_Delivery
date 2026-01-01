from functools import wraps
from flask_jwt_extended import get_jwt_identity, verify_jwt_in_request
from flask import jsonify
from models import User, UserRole
import logging

logger = logging.getLogger(__name__)

def role_required(roles):
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            verify_jwt_in_request()
            user_id = get_jwt_identity()
            user = User.query.get(int(user_id))
            
            if not user:
                return jsonify({"msg": "User not found"}), 404
            
            if user.is_blocked:
                logger.warning(f"Access denied [Blocked]: User {user_id} ({user.role}) tried to access protected route")
                return jsonify({"msg": "User is blocked"}), 403
            
            if user.role not in roles:
                logger.warning(f"Access denied [Role]: User {user_id} ({user.role}) lacks required roles {roles}")
                return jsonify({"msg": "Forbidden: Insufficient permissions"}), 403
            
            return fn(*args, **kwargs)
        return wrapper
    return decorator
def active_required():
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            verify_jwt_in_request()
            user_id = get_jwt_identity()
            user = User.query.get(int(user_id))
            
            if not user:
                return jsonify({"msg": "User not found"}), 404
            
            if user.is_blocked:
                logger.warning(f"Access denied [Blocked]: User {user_id} ({user.role}) tried to access protected route")
                return jsonify({"msg": "User is blocked"}), 403
            
            return fn(*args, **kwargs)
        return wrapper
    return decorator
