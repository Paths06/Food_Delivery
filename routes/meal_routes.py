from flask import Blueprint, request, jsonify
from flask_jwt_extended import get_jwt_identity, jwt_required
from models import db, Meal, Restaurant, User, UserRole
from schemas import MealSchema
from utils.decorators import role_required
import logging
from marshmallow import ValidationError

logger = logging.getLogger(__name__)

meal_bp = Blueprint('meals', __name__)
meal_schema = MealSchema()
meals_schema = MealSchema(many=True)

@meal_bp.route('/restaurant/<int:restaurant_id>', methods=['GET'])
@jwt_required()
def get_meals_by_restaurant(restaurant_id):
    meals = Meal.query.filter_by(restaurant_id=restaurant_id).all()
    return jsonify(meals_schema.dump(meals)), 200

@meal_bp.route('', methods=['POST'])
@role_required([UserRole.RESTAURANT_OWNER.value, UserRole.ADMIN.value])
def create_meal():
    try:
        data = meal_schema.load(request.get_json())
    except ValidationError as err:
        return jsonify(err.messages), 400
    
    restaurant = Restaurant.query.get_or_404(data['restaurant_id'])
    user_id = int(get_jwt_identity())
    user = User.query.get(user_id)
    
    if user.role != UserRole.ADMIN.value and restaurant.owner_id != user_id:
        logger.warning(f"Authorization failed: User {user_id} ({user.role}) attempted to create meal for restaurant {data['restaurant_id']} owned by {restaurant.owner_id}")
        return jsonify({"msg": "Forbidden: You do not own this restaurant"}), 403
    
    new_meal = Meal(
        name=data['name'],
        description=data.get('description'),
        price=data['price'],
        restaurant_id=data['restaurant_id']
    )
    db.session.add(new_meal)
    db.session.commit()
    
    logger.info(f"Checkpoint: Meal created - ID: {new_meal.id}, Name: {new_meal.name}, Restaurant: {new_meal.restaurant_id}")
    return jsonify(meal_schema.dump(new_meal)), 201

@meal_bp.route('/<int:id>', methods=['PUT'])
@role_required([UserRole.RESTAURANT_OWNER.value, UserRole.ADMIN.value])
def update_meal(id):
    meal = Meal.query.get_or_404(id)
    restaurant = Restaurant.query.get(meal.restaurant_id)
    user_id = int(get_jwt_identity())
    user = User.query.get(user_id)
    
    if user.role != UserRole.ADMIN.value and restaurant.owner_id != user_id:
        logger.warning(f"Authorization failed: User {user_id} ({user.role}) attempted to update meal {id} (Rest: {restaurant.id}) owned by {restaurant.owner_id}")
        return jsonify({"msg": "Forbidden: You do not own the restaurant for this meal"}), 403
    
    try:
        data = meal_schema.load(request.get_json(), partial=True)
    except ValidationError as err:
        return jsonify(err.messages), 400

    meal.name = data.get('name', meal.name)
    meal.description = data.get('description', meal.description)
    meal.price = data.get('price', meal.price)
    db.session.commit()
    
    return jsonify(meal_schema.dump(meal)), 200

@meal_bp.route('/<int:id>', methods=['DELETE'])
@role_required([UserRole.RESTAURANT_OWNER.value, UserRole.ADMIN.value])
def delete_meal(id):
    meal = Meal.query.get_or_404(id)
    restaurant = Restaurant.query.get(meal.restaurant_id)
    user_id = int(get_jwt_identity())
    user = User.query.get(user_id)
    
    if user.role != UserRole.ADMIN.value and restaurant.owner_id != user_id:
        logger.warning(f"Authorization failed: User {user_id} ({user.role}) attempted to delete meal {id} (Rest: {restaurant.id}) owned by {restaurant.owner_id}")
        return jsonify({"msg": "Forbidden: You do not own the restaurant for this meal"}), 403
    
    db.session.delete(meal)
    db.session.commit()
    logger.info(f"Checkpoint: Meal deleted - ID: {id} by User: {user_id}")
    return jsonify({"msg": "Meal deleted"}), 200
