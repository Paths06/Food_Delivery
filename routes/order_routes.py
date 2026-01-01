from flask import Blueprint, request, jsonify
from flask_jwt_extended import get_jwt_identity, jwt_required
from models import db, Order, OrderItem, OrderStatusHistory, Meal, Restaurant, User, UserRole, OrderStatus
from schemas import OrderSchema
from utils.decorators import role_required, active_required
from datetime import datetime
import logging
from marshmallow import ValidationError

logger = logging.getLogger(__name__)

order_bp = Blueprint('orders', __name__)
order_schema = OrderSchema()
orders_schema = OrderSchema(many=True)

# Define valid status transitions
STATUS_TRANSITIONS = {
    OrderStatus.PLACED.value: [OrderStatus.PROCESSING.value, OrderStatus.CANCELED.value],
    OrderStatus.PROCESSING.value: [OrderStatus.IN_ROUTE.value, OrderStatus.CANCELED.value],
    OrderStatus.IN_ROUTE.value: [OrderStatus.DELIVERED.value, OrderStatus.CANCELED.value],
    OrderStatus.DELIVERED.value: [OrderStatus.RECEIVED.value],
    OrderStatus.CANCELED.value: [],
    OrderStatus.RECEIVED.value: []
}

@order_bp.route('', methods=['POST'])
@role_required([UserRole.CUSTOMER.value])
def place_order():
    try:
        data = order_schema.load(request.get_json())
    except ValidationError as err:
        return jsonify(err.messages), 400
    
    restaurant_id = data['restaurant_id']
    items_data = data['items']
    tip_amount = data.get('tip_amount', 0.0)
    coupon_code = data.get('coupon_code')
    
    # Validate restaurant exists and is active
    restaurant = Restaurant.query.get_or_404(restaurant_id)
    if not restaurant.is_active or restaurant.owner.is_blocked:
        logger.warning(f"Order placement failed: Restaurant {restaurant_id} is inactive or owner is blocked.")
        return jsonify({"msg": "This restaurant is currently offline or unavailable."}), 400
    
    total_amount = 0
    order_items = []
    
    for item in items_data:
        meal = Meal.query.get_or_404(item['meal_id'])
        if meal.restaurant_id != restaurant_id:
            logger.warning(f"Order placement failed: Meal {meal.name} does not belong to restaurant {restaurant_id}")
            return jsonify({"msg": f"Meal {meal.name} does not belong to restaurant {restaurant.name}"}), 400
        
        quantity = item.get('quantity', 1)
        total_amount += meal.price * quantity
        
        order_items.append(OrderItem(
            meal_id=meal.id,
            quantity=quantity,
            price_at_order=meal.price
        ))
    
    # Discount logic
    discount_amount = 0
    if coupon_code == "SAVE10":
        discount_amount = total_amount * 0.1
    elif coupon_code == "WELCOME20":
        discount_amount = total_amount * 0.2
    
    final_total = total_amount - discount_amount + tip_amount
    
    new_order = Order(
        customer_id=int(get_jwt_identity()),
        restaurant_id=restaurant_id,
        total_amount=final_total,
        tip_amount=tip_amount,
        coupon_code=coupon_code,
        discount_amount=discount_amount,
        status=OrderStatus.PLACED.value,
        items=order_items
    )
    
    # Add status history
    history = OrderStatusHistory(order=new_order, status=OrderStatus.PLACED.value)
    db.session.add(new_order)
    db.session.add(history)
    db.session.commit()
    
    logger.info(f"Checkpoint: Order placed - ID: {new_order.id}, Customer: {new_order.customer_id}, Rest: {new_order.restaurant_id}, Tip: {tip_amount}, Discount: {discount_amount}, Final Total: {final_total}")
    
    return jsonify(order_schema.dump(new_order)), 201

@order_bp.route('', methods=['GET'])
@active_required()
def get_orders():
    user_id = int(get_jwt_identity())
    user = User.query.get(user_id)
    
    if user.role == UserRole.ADMIN.value:
        orders = Order.query.all()
    elif user.role == UserRole.RESTAURANT_OWNER.value:
        # Get orders for all restaurants owned by the user
        restaurant_ids = [r.id for r in user.restaurants]
        orders = Order.query.filter(Order.restaurant_id.in_(restaurant_ids)).all()
    else:
        orders = Order.query.filter_by(customer_id=user_id).all()
        
    return jsonify(orders_schema.dump(orders)), 200

@order_bp.route('/<int:id>', methods=['GET'])
@active_required()
def get_order(id):
    order = Order.query.get_or_404(id)
    user_id = int(get_jwt_identity())
    user = User.query.get(user_id)
    
    # Check permissions
    if user.role != UserRole.ADMIN.value:
        if user.role == UserRole.CUSTOMER.value and order.customer_id != user_id:
            return jsonify({"msg": "Forbidden"}), 403
        if user.role == UserRole.RESTAURANT_OWNER.value:
             restaurant = Restaurant.query.get(order.restaurant_id)
             if restaurant.owner_id != user_id:
                  logger.warning(f"Authorization failed: Owner {user_id} attempted to view order {id} for restaurant {order.restaurant_id}")
                  return jsonify({"msg": "Forbidden"}), 403
                 
    return jsonify(order_schema.dump(order)), 200

@order_bp.route('/<int:id>/status', methods=['PATCH'])
@active_required()
def update_order_status(id):
    order = Order.query.get_or_404(id)
    data = request.get_json()
    new_status = data.get('status')
    
    if not new_status:
        return jsonify({"msg": "Status is required"}), 400
        
    user_id = int(get_jwt_identity())
    user = User.query.get(user_id)
    
    # Check if transition is valid
    current_status = order.status
    if new_status not in STATUS_TRANSITIONS.get(current_status, []):
        logger.warning(f"Status update failed: Invalid transition for order {id} from {current_status} to {new_status}")
        return jsonify({"msg": f"Invalid status transition from {current_status} to {new_status}"}), 400
    
    # Check permissions for status changes
    allowed = False
    if user.role == UserRole.ADMIN.value:
        allowed = True
    elif user.role == UserRole.CUSTOMER.value:
        # Customer can only cancel or mark as received
        if new_status in [OrderStatus.CANCELED.value, OrderStatus.RECEIVED.value]:
            if order.customer_id == user_id:
                allowed = True
    elif user.role == UserRole.RESTAURANT_OWNER.value:
        # Owner can cancel, process, mark in route, or delivered
        if new_status in [OrderStatus.CANCELED.value, OrderStatus.PROCESSING.value, OrderStatus.IN_ROUTE.value, OrderStatus.DELIVERED.value]:
            restaurant = Restaurant.query.get(order.restaurant_id)
            if restaurant.owner_id == user_id:
                allowed = True
                
    if not allowed:
        logger.warning(f"Authorization failed: User {user_id} ({user.role}) attempted unauthorized status change for order {id} to {new_status}")
        return jsonify({"msg": "Forbidden: You do not have permission to change status to this value"}), 403
    
    logger.info(f"Checkpoint: Order status changed - ID: {order.id}, From: {current_status}, To: {new_status}, User: {user_id}")
    order.status = new_status
    history = OrderStatusHistory(order_id=order.id, status=new_status)
    db.session.add(history)
    db.session.commit()
    
    return jsonify(order_schema.dump(order)), 200
