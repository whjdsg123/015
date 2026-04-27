from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager
from config import Config
import atexit

db = SQLAlchemy()
login_manager = LoginManager()
login_manager.login_view = 'auth.login'
login_manager.login_message = '请先登录'

def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)
    
    db.init_app(app)
    login_manager.init_app(app)
    
    from app.main import main as main_blueprint
    app.register_blueprint(main_blueprint)
    
    from app.auth import auth as auth_blueprint
    app.register_blueprint(auth_blueprint, url_prefix='/auth')
    
    from app.meetings import meetings as meetings_blueprint
    app.register_blueprint(meetings_blueprint, url_prefix='/meetings')
    
    from app.budget import budget as budget_blueprint
    app.register_blueprint(budget_blueprint, url_prefix='/budget')
    
    from app.outcomes import outcomes as outcomes_blueprint
    app.register_blueprint(outcomes_blueprint, url_prefix='/outcomes')
    
    from app.rooms import rooms as rooms_blueprint
    app.register_blueprint(rooms_blueprint, url_prefix='/rooms')
    
    from app.notifications import notifications as notifications_blueprint
    app.register_blueprint(notifications_blueprint, url_prefix='/notifications')
    
    with app.app_context():
        from app.scheduler import init_scheduler, shutdown_scheduler
        init_scheduler(app)
        atexit.register(lambda: shutdown_scheduler())
    
    return app

from app import models
