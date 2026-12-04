"""Database models. The only data your app stores: user accounts and favorite spots."""
from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()


class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(255), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    favorites = db.relationship("Favorite", backref="user",
                                cascade="all, delete-orphan")


class Favorite(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    spot_key = db.Column(db.String(50), nullable=False)    # key from SPOTS, e.g. "batroun"
    spot_name = db.Column(db.String(255))
    __table_args__ = (db.UniqueConstraint("user_id", "spot_key",
                                          name="uniq_user_spot"),)
