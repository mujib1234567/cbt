from flask import Blueprint, render_template, request, redirect, url_for, flash, session
from app import db
from app.models import User, Category
from app.utils.decorators import teacher_required

bp = Blueprint('main', __name__)

@bp.route('/')
def landing():
    from app.models import Category, Question
    categories = Category.query.all()
    
    for cat in categories:
        count = Question.query.filter_by(category_id=cat.id).count()
        if count == 0:
            cat.display_count = "No Question"
        elif count == 1:
            cat.display_count = "1 Question"
        else:
            cat.display_count = str(count) + " Questions"
    
    return render_template('landing.html', categories=categories)  
@bp.route('/login', methods=['GET', 'POST'])
def login():
    action = request.args.get('action', '')
    prefill_file = request.args.get('file_number', '')

    if request.method == 'POST':
        mode = request.form.get('mode', 'signup')
        file_number = request.form.get('file_number', '').strip().upper()

        # Quick login with only file number
        if mode == 'quick':
            if not file_number:
                flash('Please enter your File Number', 'error')
                return redirect(url_for('main.login'))

            user = User.query.filter_by(file_number=file_number).first()
            if user:
                session['user_id'] = user.id
                session['user_name'] = user.full_name
                session['file_number'] = user.file_number
                flash(f'Welcome back, {user.full_name}!', 'success')
                return redirect(url_for('main.select_ministry'))
            else:
                # Suggest signup using the full form
                flash('No account found for that File Number. You can sign up below.', 'info')
                return render_template('login.html', show_signup=True, prefill_file=file_number)

        # Full signup/login flow (signup or returning user with name)
        first_name = request.form.get('first_name', '').strip()
        last_name = request.form.get('last_name', '').strip()

        if not file_number or not first_name or not last_name:
            flash('Please enter First Name, Last Name, and File Number', 'error')
            return redirect(url_for('main.login'))

        user = User.query.filter_by(file_number=file_number).first()
        if user:
            user.first_name = first_name
            user.last_name = last_name
            user.full_name = f"{first_name} {last_name}"
            flash(f'Welcome back, {user.full_name}!', 'success')
        else:
            user = User(
                first_name=first_name,
                last_name=last_name,
                file_number=file_number,
                full_name=f"{first_name} {last_name}"
            )
            db.session.add(user)
            flash(f'Account created! Welcome, {user.full_name}', 'success')

        db.session.commit()
        session['user_id'] = user.id
        session['user_name'] = user.full_name
        session['file_number'] = user.file_number

        return redirect(url_for('main.select_ministry'))

    return render_template('login.html', action=action, prefill_file=prefill_file)

@bp.route('/select-ministry', methods=['GET', 'POST'])
@teacher_required
def select_ministry():
    user = User.query.get(session['user_id'])
    
    ministries = [
        'Education', 'Health', 'Finance', 
        'Agriculture', 'Civil Service'
    ]
    grades = ['7', '8', '9', '10', '12', '13', '14', '15', '16', '17']
    
    if request.method == 'POST':
        ministry = request.form.get('ministry')
        grade = request.form.get('grade')
        
        if not ministry or not grade:
            flash('Please select both Ministry and Grade', 'error')
            return redirect(url_for('main.select_ministry'))
        
        user.ministry = ministry
        user.grade_level = grade
        db.session.commit()
        
        return redirect(url_for('exam.start_exam'))
    
    return render_template('select_ministry.html', 
                         user=user, ministries=ministries, grades=grades)

@bp.route('/logout')
def logout():
    session.clear()
    flash('You have been logged out.', 'info')
    return redirect(url_for('main.landing'))