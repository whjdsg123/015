from flask import Blueprint

outcomes = Blueprint('outcomes', __name__)

from app.outcomes import routes
