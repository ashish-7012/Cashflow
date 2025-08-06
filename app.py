import os
from flask import Flask, render_template, request, redirect, url_for, flash, session
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.middleware.proxy_fix import ProxyFix
from datetime import datetime
from sqlalchemy import create_engine, text
from flask_moment import Moment

# Initialize SQLAlchemy
db = SQLAlchemy()

# Create the app first
app = Flask(__name__)
moment = Moment(app)
app.secret_key = os.environ.get("SESSION_SECRET", "dev_secret_key_change_in_production")
app.wsgi_app = ProxyFix(app.wsgi_app, x_proto=1, x_host=1)

# Ensure the database exists
engine = create_engine("mysql+pymysql://root:@127.0.0.1:3306/")
with engine.connect() as connection:
    connection.execute(text("CREATE DATABASE IF NOT EXISTS cashflowpro"))
engine.dispose()

# Configure SQLAlchemy for the app
app.config["SQLALCHEMY_DATABASE_URI"] = "mysql+pymysql://root:@127.0.0.1:3306/cashflowpro"
app.config["SQLALCHEMY_ENGINE_OPTIONS"] = {
    "pool_recycle": 300,
    "pool_pre_ping": True,
    "connect_args": {
        "init_command": "SET sql_mode='STRICT_TRANS_TABLES'",
    }
}

# Initialize DB
db.init_app(app)

with app.app_context():
    import models
    db.create_all()

# Import forms
from forms import LoginForm, SignupForm
import models

# ---------------- ROUTES ---------------- #

@app.route('/')
def index():
    """Landing page"""
    return render_template('index.html')


@app.route('/login', methods=['GET', 'POST'])
def login():
    """User login"""
    if 'user_id' in session:
        return redirect(url_for('dashboard'))
    
    form = LoginForm()
    if form.validate_on_submit():
        user = models.User.query.filter_by(email=form.email.data).first()
        if user and check_password_hash(user.password_hash, form.password.data):
            session['user_id'] = user.id
            session['username'] = user.username
            flash('Login successful!', 'success')
            return redirect(url_for('dashboard'))
        else:
            flash('Invalid email or password.', 'danger')
    
    return render_template('login.html', form=form)


@app.route('/signup', methods=['GET', 'POST'])
def signup():
    """User registration"""
    if 'user_id' in session:
        return redirect(url_for('dashboard'))
    
    form = SignupForm()
    if form.validate_on_submit():
        existing_user = models.User.query.filter(
            (models.User.email == form.email.data) | 
            (models.User.username == form.username.data)
        ).first()
        
        if existing_user:
            flash('User with this email or username already exists.', 'danger')
        else:
            user = models.User(
                username=form.username.data,
                email=form.email.data,
                password_hash=generate_password_hash(form.password.data),
                created_at=datetime.utcnow()
            )
            db.session.add(user)
            db.session.commit()
            
            session['user_id'] = user.id
            session['username'] = user.username
            flash('Account created successfully!', 'success')
            return redirect(url_for('dashboard'))
    
    return render_template('signup.html', form=form)


@app.route('/dashboard')
def dashboard():
    """User dashboard with financial metrics"""
    if 'user_id' not in session:
        flash('Please log in to access the dashboard.', 'warning')
        return redirect(url_for('login'))
    
    user = models.User.query.get(session['user_id'])
    if not user:
        session.clear()
        flash('User not found. Please log in again.', 'danger')
        return redirect(url_for('login'))
    
    transactions = models.Transaction.query.filter_by(user_id=user.id).all()
    savings_goals = models.SavingsGoal.query.filter_by(user_id=user.id).all()
    
    total_income = sum(t.amount for t in transactions if t.category == 'income')
    total_expenses = sum(t.amount for t in transactions if t.category == 'expense')
    total_investments = sum(t.amount for t in transactions if t.category == 'investment')
    
    current_month = datetime.utcnow().month
    monthly_expenses = sum(
        t.amount for t in transactions 
        if t.category == 'expense' and t.date.month == current_month
    )
    
    savings_progress = []
    for goal in savings_goals:
        progress = (goal.current_amount / goal.target_amount) * 100 if goal.target_amount > 0 else 0
        savings_progress.append({
            'name': goal.name,
            'current': goal.current_amount,
            'target': goal.target_amount,
            'progress': min(progress, 100)
        })
    
    recent_transactions = sorted(
        [t for t in transactions if t.date <= datetime.utcnow()],
        key=lambda x: x.date,
        reverse=True
    )[:5]
    
    return render_template(
        'dashboard.html',
        user=user,
        total_balance=total_income - total_expenses,
        total_investments=total_investments,
        monthly_expenses=monthly_expenses,
        savings_progress=savings_progress,
        recent_transactions=recent_transactions
    )


@app.route('/add-transaction', methods=['GET', 'POST'])
def add_transaction():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    if request.method == 'POST':
        try:
            amount = float(request.form['amount'])
            category = request.form['category']
            description = request.form.get('description', '')
            
            new_transaction = models.Transaction(
                user_id=session['user_id'],
                amount=amount,
                category=category,
                description=description
            )
            db.session.add(new_transaction)
            db.session.commit()
            
            flash('Transaction added successfully!', 'success')
            return redirect(url_for('dashboard'))
        except Exception as e:
            db.session.rollback()
            flash(f'Error adding transaction: {str(e)}', 'danger')
    
    return render_template('add_transaction.html')


@app.route('/transactions')
def transactions():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    transactions = models.Transaction.query.filter_by(
        user_id=session['user_id']
    ).order_by(models.Transaction.date.desc()).all()
    
    return render_template('transactions.html', transactions=transactions)


@app.route('/add-goal', methods=['GET', 'POST'])
def add_goal():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    if request.method == 'POST':
        try:
            name = request.form['name']
            target_amount = float(request.form['target_amount'])
            current_amount = float(request.form.get('current_amount', 0))
            target_date = datetime.strptime(request.form['target_date'], '%Y-%m-%d')
            
            new_goal = models.SavingsGoal(
                user_id=session['user_id'],
                name=name,
                target_amount=target_amount,
                current_amount=current_amount,
                target_date=target_date
            )
            db.session.add(new_goal)
            db.session.commit()
            
            flash('Savings goal added successfully!', 'success')
            return redirect(url_for('dashboard'))
        except Exception as e:
            db.session.rollback()
            flash(f'Error adding goal: {str(e)}', 'danger')
    
    return render_template('add_goal.html')


@app.route('/logout')
def logout():
    """User logout"""
    session.clear()
    flash('You have been logged out successfully.', 'info')
    return redirect(url_for('index'))

# ---------------- ERROR HANDLERS ---------------- #

@app.errorhandler(404)
def not_found_error(error):
    return render_template('404.html'), 404

@app.errorhandler(500)
def internal_error(error):
    db.session.rollback()
    return render_template('500.html'), 500
