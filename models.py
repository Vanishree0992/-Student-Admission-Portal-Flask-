from flask_sqlalchemy import SQLAlchemy
from datetime import datetime


db = SQLAlchemy()


class Applicant(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(150), nullable=False)
    email = db.Column(db.String(150), nullable=False)
    phone = db.Column(db.String(30), nullable=True)
    date_of_birth = db.Column(db.String(30), nullable=True)
    applied_on = db.Column(db.DateTime, default=datetime.utcnow)
    status = db.Column(db.String(20), default='pending') # pending / approved / rejected
    notes = db.Column(db.Text, nullable=True)


def __repr__(self):
    return f"<Applicant {self.full_name} ({self.email})>"