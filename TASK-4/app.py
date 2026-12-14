import os
from flask import Flask
from werkzeug.exceptions import HTTPException
from models import db
from routes import api


def create_app(db_url=None):
    app = Flask(__name__)
    app.config["SQLALCHEMY_DATABASE_URI"] = db_url or os.getenv(
        "DATABASE_URL", "sqlite:///library.db")
    db.init_app(app)
    app.register_blueprint(api)

    @app.errorhandler(HTTPException)
    def http_error(e):
        return {"success": False, "message": e.description}, e.code

    @app.errorhandler(Exception)
    def server_error(e):
        app.logger.exception(e)
        db.session.rollback()
        return {"success": False, "message": "Internal server error"}, 500

    with app.app_context():
        db.create_all()
    return app


if __name__ == "__main__":
    create_app().run(debug=os.getenv("FLASK_DEBUG") == "1")
