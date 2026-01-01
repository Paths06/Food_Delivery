from flask import Flask, jsonify
from flask_jwt_extended import JWTManager
from flask_bcrypt import Bcrypt
from flask_cors import CORS
from models import db, User, UserRole
from config import Config
import os
import logging
from logging.handlers import RotatingFileHandler

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
handler = logging.StreamHandler()
handler.setFormatter(formatter)
if not logging.getLogger().handlers:
    logging.getLogger().addHandler(handler)

# Initialize Flask app
app = Flask(__name__)
app.config.from_object(Config)

# Initialize extensions
CORS(app)
db.init_app(app)
jwt = JWTManager(app)
bcrypt = Bcrypt(app)

# Import and register blueprints
from routes.auth import auth_bp
from routes.restaurant_routes import restaurant_bp
from routes.meal_routes import meal_bp
from routes.order_routes import order_bp
from routes.admin_routes import admin_bp

app.register_blueprint(auth_bp, url_prefix='/auth')
app.register_blueprint(restaurant_bp, url_prefix='/restaurants')
app.register_blueprint(meal_bp, url_prefix='/meals')
app.register_blueprint(order_bp, url_prefix='/orders')
app.register_blueprint(admin_bp, url_prefix='/admin')

@app.route('/')
def index():
    return jsonify({
        "msg": "Welcome to Food Delivery API",
        "health_check": "/health",
        "auth": "/auth/login"
    }), 200

@app.route('/health')
def health():
    return jsonify({"status": "healthy"}), 200

# Create tables and seed built-in admin
with app.app_context():
    db.create_all()
    admin_email = "admin@fooddelivery.com"
    admin = User.query.filter_by(email=admin_email).first()
    if not admin:
        hashed_password = bcrypt.generate_password_hash("admin123").decode('utf-8')
        admin = User(
            email=admin_email,
            password_hash=hashed_password,
            role=UserRole.ADMIN.value
        )
        db.session.add(admin)
        db.session.commit()
        print(f"Built-in Admin created: {admin_email}")

if __name__ == '__main__':
    app.run(debug=True, port=6587)
