from flask import Blueprint, request, jsonify
from flask_jwt_extended import get_jwt_identity, jwt_required
from models import db, Restaurant, User, UserRole, Meal
from schemas import RestaurantSchema, MealSchema
from utils.decorators import role_required, active_required
import logging
from marshmallow import ValidationError

logger = logging.getLogger(__name__)

restaurant_bp = Blueprint('restaurants', __name__)
restaurant_schema = RestaurantSchema()
restaurants_schema = RestaurantSchema(many=True)

@restaurant_bp.route('', methods=['GET'])
@active_required()
def get_restaurants():
    user_id = int(get_jwt_identity())
    user = User.query.get(user_id)
    
    # If user is a restaurant owner, only show THEIR restaurants
    if user.role == UserRole.RESTAURANT_OWNER.value:
        restaurants = Restaurant.query.filter_by(owner_id=user_id).all()
        logger.info(f"Filtered restaurants for owner {user_id}")
    else:
        # Customers see ALL ACTIVE restaurants
        # Admins see everything
        if user.role == UserRole.ADMIN.value:
            restaurants = Restaurant.query.all()
        else:
            # Customers see ACTIVE restaurants with UNBLOCKED owners
            restaurants = Restaurant.query.filter_by(is_active=True).join(User, Restaurant.owner_id == User.id).filter(User.is_blocked == False).all()
        
    return jsonify(restaurants_schema.dump(restaurants)), 200

@restaurant_bp.route('', methods=['POST'])
@role_required([UserRole.RESTAURANT_OWNER.value, UserRole.ADMIN.value])
def create_restaurant():
    try:
        data = restaurant_schema.load(request.get_json())
    except ValidationError as err:
        return jsonify(err.messages), 400
    
    user_id = int(get_jwt_identity())
    new_restaurant = Restaurant(
        name=data['name'],
        description=data.get('description'),
        owner_id=user_id
    )
    db.session.add(new_restaurant)
    db.session.commit()
    
    logger.info(f"Checkpoint: Restaurant created - ID: {new_restaurant.id}, Name: {new_restaurant.name}, Owner: {user_id}")
    return jsonify(restaurant_schema.dump(new_restaurant)), 201

@restaurant_bp.route('/<int:id>', methods=['GET'])
@active_required()
def get_restaurant(id):
    restaurant = Restaurant.query.get_or_404(id)
    return jsonify(restaurant_schema.dump(restaurant)), 200

@restaurant_bp.route('/<int:id>', methods=['PUT'])
@role_required([UserRole.RESTAURANT_OWNER.value, UserRole.ADMIN.value])
def update_restaurant(id):
    restaurant = Restaurant.query.get_or_404(id)
    user_id = int(get_jwt_identity())
    user = User.query.get(user_id)
    
    if user.role != UserRole.ADMIN.value and restaurant.owner_id != user_id:
        logger.warning(f"Authorization failed: User {user_id} ({user.role}) attempted to update restaurant {id} owned by {restaurant.owner_id}")
        return jsonify({"msg": "Forbidden: You do not own this restaurant"}), 403
    
    try:
        data = restaurant_schema.load(request.get_json(), partial=True)
    except ValidationError as err:
        return jsonify(err.messages), 400

    restaurant.name = data.get('name', restaurant.name)
    restaurant.description = data.get('description', restaurant.description)
    restaurant.is_active = data.get('is_active', restaurant.is_active)
    db.session.commit()
    
    return jsonify(restaurant_schema.dump(restaurant)), 200

@restaurant_bp.route('/<int:id>', methods=['DELETE'])
@role_required([UserRole.RESTAURANT_OWNER.value, UserRole.ADMIN.value])
def delete_restaurant(id):
    restaurant = Restaurant.query.get_or_404(id)
    user_id = int(get_jwt_identity())
    user = User.query.get(user_id)
    
    if user.role != UserRole.ADMIN.value and restaurant.owner_id != user_id:
        logger.warning(f"Authorization failed: User {user_id} ({user.role}) attempted to delete restaurant {id} owned by {restaurant.owner_id}")
        return jsonify({"msg": "Forbidden: You do not own this restaurant"}), 403
    
    if restaurant.orders:
        logger.warning(f"Deletion blocked: Restaurant {id} has existing orders and cannot be deleted.")
        return jsonify({"msg": "Cannot delete restaurant with existing orders. Please block the owner instead to deactivate it."}), 400
    
    db.session.delete(restaurant)
    db.session.commit()
    logger.info(f"Checkpoint: Restaurant deleted - ID: {id} by User: {user_id}")
    return jsonify({"msg": "Restaurant deleted"}), 200
