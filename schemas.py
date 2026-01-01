from marshmallow import Schema, fields, validate, post_load
from models import UserRole, OrderStatus

class UserSchema(Schema):
    id = fields.Int(dump_only=True)
    email = fields.Email(required=True)
    password = fields.Str(required=True, load_only=True, validate=validate.Length(min=6))
    role = fields.Str(validate=validate.OneOf([r.value for r in UserRole]))
    is_blocked = fields.Bool(dump_only=True)
    created_at = fields.DateTime(dump_only=True)

class RestaurantSchema(Schema):
    id = fields.Int(dump_only=True)
    name = fields.Str(required=True, validate=validate.Length(min=1))
    description = fields.Str()
    owner_id = fields.Int(dump_only=True)
    is_active = fields.Bool()

class MealSchema(Schema):
    id = fields.Int(dump_only=True)
    name = fields.Str(required=True)
    description = fields.Str()
    price = fields.Float(required=True, validate=validate.Range(min=0))
    restaurant_id = fields.Int(required=True)

class OrderItemSchema(Schema):
    meal_id = fields.Int(required=True)
    quantity = fields.Int(load_default=1, validate=validate.Range(min=1))
    meal_name = fields.Str(attribute="meal.name", dump_only=True)
    price_at_order = fields.Float(dump_only=True)

class OrderStatusHistorySchema(Schema):
    status = fields.Str()
    changed_at = fields.DateTime()

class OrderSchema(Schema):
    id = fields.Int(dump_only=True)
    customer_id = fields.Int(dump_only=True)
    restaurant_id = fields.Int(required=True)
    items = fields.List(fields.Nested(OrderItemSchema), required=True)
    total_amount = fields.Float(dump_only=True)
    tip_amount = fields.Float(load_default=0.0)
    coupon_code = fields.Str()
    discount_amount = fields.Float(dump_only=True)
    status = fields.Str(dump_only=True)
    created_at = fields.DateTime(dump_only=True)
    status_history = fields.List(fields.Nested(OrderStatusHistorySchema), dump_only=True)
