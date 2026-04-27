from flask import Blueprint

meetings = Blueprint('meetings', __name__)

from app.meetings import routes
