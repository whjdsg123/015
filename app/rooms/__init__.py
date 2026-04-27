from flask import Blueprint

rooms = Blueprint('rooms', __name__)

from app.rooms import routes
