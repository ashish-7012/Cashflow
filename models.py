from app import db
from datetime import datetime

class User(db.Model):
    """User model for authentication and user management"""
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(64), unique=True, nullable=False, index=True)
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(256), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    last_login = db.Column(db.DateTime)
    is_active = db.Column(db.Boolean, default=True)
    
    def __repr__(self):
        return f'<User {self.username}>'
    
    def get_id(self):
        return str(self.id)

class FinancialData(db.Model):
    """Model for storing user financial information"""
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    category = db.Column(db.String(50), nullable=False)  # income, expense, investment, etc.
    amount = db.Column(db.Float, nullable=False)
    description = db.Column(db.String(200))
    date_created = db.Column(db.DateTime, default=datetime.utcnow)
    date_transaction = db.Column(db.Date, nullable=False)
    
    # Relationship
    user = db.relationship('User', backref=db.backref('financial_data', lazy=True))
    
    def __repr__(self):
        return f'<FinancialData {self.category}: {self.amount}>'
