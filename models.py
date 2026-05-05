from flask_sqlalchemy import SQLAlchemy
from datetime import datetime

db = SQLAlchemy()

class Invoice(db.Model):
    __tablename__ = 'invoice'
    id            = db.Column(db.Integer, primary_key=True)
    customer_name = db.Column(db.String(100), nullable=False)
    amount        = db.Column(db.Float, nullable=False)
    tax_amount    = db.Column(db.Float, nullable=False)
    status        = db.Column(db.String(20), nullable=False, default='Pending')
    date_created  = db.Column(db.DateTime, default=datetime.utcnow)

    def __repr__(self):
        return f'<Invoice {self.id}>'
    
class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), unique=True, nullable=False)
    password = db.Column(db.String(100), nullable=False)

    def __repr__(self):
        return f'<User {self.username}>'
    
class Profile(db.Model):
    __tablename__ = 'profile'
    id            = db.Column(db.Integer, primary_key=True)
    user_id       = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    business_name = db.Column(db.String(100), default='')
    kra_pin       = db.Column(db.String(20), default='')
    etims_device  = db.Column(db.String(50), default='')
    country       = db.Column(db.String(50), default='')
    phone         = db.Column(db.String(20), default='')
    email         = db.Column(db.String(100), default='')

    def __repr__(self):
        return f'<Profile {self.business_name}>'
