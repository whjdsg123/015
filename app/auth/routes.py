from flask import render_template, jsonify, request, redirect, url_for, flash
from flask_login import login_user, logout_user, login_required, current_user
from app.auth import auth
from app.models import User, db
from werkzeug.urls import url_parse


@auth.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return jsonify({'message': 'Already logged in', 'user': current_user.username})
    
    if request.method == 'POST':
        data = request.get_json() or request.form
        username = data.get('username')
        password = data.get('password')
        
        if not username or not password:
            return jsonify({'error': 'Username and password required'}), 400
        
        user = User.query.filter_by(username=username).first()
        
        if user is None or not user.verify_password(password):
            return jsonify({'error': 'Invalid username or password'}), 401
        
        login_user(user)
        
        next_page = request.args.get('next')
        if not next_page or url_parse(next_page).netloc != '':
            next_page = url_for('main.index')
        
        return jsonify({
            'message': 'Login successful',
            'user': {
                'id': user.id,
                'username': user.username,
                'name': user.name,
                'email': user.email,
                'department': user.department,
                'role': user.role.name if user.role else None
            }
        })
    
    return jsonify({'message': 'Please login with POST method'})


@auth.route('/logout')
@login_required
def logout():
    logout_user()
    return jsonify({'message': 'Logged out successfully'})


@auth.route('/profile')
@login_required
def profile():
    return jsonify({
        'user': {
            'id': current_user.id,
            'username': current_user.username,
            'name': current_user.name,
            'email': current_user.email,
            'department': current_user.department,
            'role': current_user.role.name if current_user.role else None,
            'created_at': str(current_user.created_at),
            'last_login': str(current_user.last_login) if current_user.last_login else None
        }
    })


@auth.route('/register', methods=['POST'])
def register():
    if current_user.is_authenticated:
        return jsonify({'error': 'Already logged in'}), 400
    
    data = request.get_json()
    username = data.get('username')
    email = data.get('email')
    password = data.get('password')
    name = data.get('name')
    department = data.get('department')
    
    if not all([username, email, password, name]):
        return jsonify({'error': 'Username, email, password, and name are required'}), 400
    
    if User.query.filter_by(username=username).first():
        return jsonify({'error': 'Username already exists'}), 400
    
    if User.query.filter_by(email=email).first():
        return jsonify({'error': 'Email already exists'}), 400
    
    user = User(
        username=username,
        email=email,
        password=password,
        name=name,
        department=department
    )
    
    from app.models import Role
    user.role = Role.query.filter_by(name='user').first()
    
    db.session.add(user)
    db.session.commit()
    
    return jsonify({
        'message': 'User registered successfully',
        'user': {
            'id': user.id,
            'username': user.username,
            'name': user.name,
            'email': user.email
        }
    }), 201
