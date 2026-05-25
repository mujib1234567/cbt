import os
from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate
from flask_login import LoginManager
from sqlalchemy import inspect
from sqlalchemy.sql import text

from app.config import Config

db = SQLAlchemy()
migrate = Migrate()
login_manager = LoginManager()

from app.routes.main import bp as main_bp
from app.routes.exam import bp as exam_bp
from app.routes.admin import bp as admin_bp

def create_app(config_class=Config):
    template_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'templates')
    static_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'static')
    
    app = Flask(__name__, 
                instance_relative_config=True,
                template_folder=template_dir,
                static_folder=static_dir)
    
    app.config.from_object(config_class)
    
    try:
        os.makedirs(app.instance_path)
    except OSError:
        pass
    
    db.init_app(app)
    migrate.init_app(app, db)
    login_manager.init_app(app)
    
    login_manager.login_view = 'main.login'
    login_manager.login_message = 'Please log in to access this page.'
    login_manager.login_message_category = 'warning'
    
    app.register_blueprint(main_bp)
    app.register_blueprint(exam_bp, url_prefix='/exam')
    app.register_blueprint(admin_bp, url_prefix='/admin')
    
    from app.utils.helpers import register_error_handlers
    register_error_handlers(app)
    
    with app.app_context():
        db.create_all()
        upgrade_schema()
        seed_initial_data()
    
    return app


def upgrade_schema():
    inspector = inspect(db.engine)
    if inspector.has_table('exam_records'):
        columns = [column['name'] for column in inspector.get_columns('exam_records')]
        if 'question_ids' not in columns:
            db.session.execute(text('ALTER TABLE exam_records ADD COLUMN question_ids TEXT'))
            db.session.commit()


@login_manager.user_loader
def load_user(user_id):
    from app.models import User
    return User.query.get(int(user_id))

def seed_initial_data():
    from app.models import Category, Admin
    
    if Category.query.first() is None:
        categories = [
            Category(key='education', label='Profession', 
                    description='No Question', color='#008751'),
            Category(key='Public_Service_Rules', label='Public Service Rules', 
                    description='No Question', color='#2196f3'),
            Category(key='Financial_Regulations', label='Financial Regulations', 
                    description='No Question', color='#9c27b0'),
            Category(key='General_Knowledge', label='General Knowledge', 
                    description='No Question', color='#ff9800'),
        ]
        db.session.add_all(categories)
        db.session.commit()
    
    if Admin.query.first() is None:
        admin = Admin(username=Config.DEFAULT_ADMIN_USERNAME)
        admin.set_password(Config.DEFAULT_ADMIN_PASSWORD)
        db.session.add(admin)
        db.session.commit()