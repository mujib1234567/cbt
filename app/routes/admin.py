from flask import Blueprint, render_template, request, redirect, url_for, flash, session
from werkzeug.utils import secure_filename
import csv
import json
from app import db
from app.models import Admin, Question, Category, ExamRecord, User
from app.utils.decorators import admin_required
from app.config import Config

bp = Blueprint('admin', __name__)

@bp.route('/login', methods=['GET', 'POST'])
def admin_login():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        
        admin = Admin.query.filter_by(username=username).first()
        
        if admin and admin.check_password(password):
            session['admin_id'] = admin.id
            session['admin_username'] = admin.username
            flash('Welcome to Admin Dashboard', 'success')
            return redirect(url_for('admin.dashboard'))
        
        flash('Invalid credentials', 'error')
    
    return render_template('admin/login.html')

@bp.route('/dashboard')
@admin_required
def dashboard():
    stats = {
        'total_users': User.query.count(),
        'total_questions': Question.query.count(),
        'total_exams': ExamRecord.query.count(),
        'pass_rate': 0
    }
    
    if stats['total_exams'] > 0:
        passed = ExamRecord.query.filter_by(passed=True).count()
        stats['pass_rate'] = round((passed / stats['total_exams']) * 100, 1)
    
    recent_exams = ExamRecord.query.order_by(ExamRecord.date.desc()).limit(10).all()
    category_counts = db.session.query(
        Category.label, db.func.count(Question.id)
    ).join(Question).group_by(Category.id).all()
    
    return render_template('admin/dashboard.html',
                         stats=stats,
                         recent_exams=recent_exams,
                         category_counts=category_counts)

@bp.route('/questions')
@admin_required
def question_manager():
    page = request.args.get('page', 1, type=int)
    category_filter = request.args.get('category', '')
    
    query = Question.query
    if category_filter:
        query = query.join(Category).filter(Category.key == category_filter)
    
    questions = query.order_by(Question.created_at.desc())\
                    .paginate(page=page, per_page=20, error_out=False)
    categories = Category.query.all()
    
    return render_template('admin/question_manager.html',
                         questions=questions,
                         categories=categories,
                         current_filter=category_filter)

@bp.route('/questions/add', methods=['GET', 'POST'])
@admin_required
def add_question():
    categories = Category.query.all()
    
    if request.method == 'POST':
        question = Question(
            category_id=request.form.get('category_id'),
            question_text=request.form.get('question_text'),
            option_a=request.form.get('option_a'),
            option_b=request.form.get('option_b'),
            option_c=request.form.get('option_c'),
            option_d=request.form.get('option_d'),
            correct_answer=request.form.get('correct_answer').upper(),
            explanation=request.form.get('explanation'),
            created_by=session['admin_id']
        )
        db.session.add(question)
        db.session.commit()
        flash('Question added successfully', 'success')
        return redirect(url_for('admin.question_manager'))
    
    return render_template('admin/add_question.html', categories=categories)

@bp.route('/questions/upload', methods=['GET', 'POST'])
@admin_required
def upload_questions():
    if request.method == 'POST':
        if 'file' not in request.files:
            flash('No file selected', 'error')
            return redirect(request.url)
        
        file = request.files['file']
        if file.filename == '':
            flash('No file selected', 'error')
            return redirect(request.url)
        
        if file and file.filename.endswith('.csv'):
            try:
                stream = file.stream.read().decode('utf-8').splitlines()
                reader = csv.DictReader(stream)
                count = 0

                for row in reader:
                    raw_cat = (row.get('category') or '').strip()
                    if not raw_cat:
                        continue

                    category = None
                    # match by key (case-insensitive) first, then by label
                    category = Category.query.filter(db.func.lower(Category.key) == raw_cat.lower()).first()
                    if not category:
                        category = Category.query.filter(db.func.lower(Category.label) == raw_cat.lower()).first()
                    if not category:
                        continue

                    question = Question(
                        category_id=category.id,
                        question_text=row['question_text'],
                        option_a=row['option_a'],
                        option_b=row['option_b'],
                        option_c=row['option_c'],
                        option_d=row['option_d'],
                        correct_answer=row['correct_answer'].upper(),
                        explanation=row.get('explanation', ''),
                        created_by=session['admin_id']
                    )
                    db.session.add(question)
                    count += 1

                db.session.commit()
                flash(f'{count} questions uploaded successfully', 'success')
                return redirect(url_for('admin.question_manager'))

            except Exception as e:
                db.session.rollback()
                flash(f'Error processing file: {str(e)}', 'error')
        
        else:
            flash('Please upload a CSV file', 'error')
    
    categories = Category.query.all()
    return render_template('admin/upload_questions.html', categories=categories)


@bp.route('/questions/delete/<int:question_id>', methods=['POST'])
@admin_required
def delete_question(question_id):
    q = Question.query.get_or_404(question_id)
    try:
        db.session.delete(q)
        db.session.commit()
        flash('Question deleted successfully', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'Error deleting question: {str(e)}', 'error')
    return redirect(request.referrer or url_for('admin.question_manager'))


@bp.route('/questions/delete_bulk', methods=['POST'])
@admin_required
def delete_bulk_questions():
    ids = request.form.getlist('question_ids')
    if not ids:
        flash('No questions selected for deletion', 'error')
        return redirect(request.referrer or url_for('admin.question_manager'))
    try:
        # convert to integers
        int_ids = [int(i) for i in ids]
        Question.query.filter(Question.id.in_(int_ids)).delete(synchronize_session=False)
        db.session.commit()
        flash(f'{len(int_ids)} questions deleted successfully', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'Error deleting questions: {str(e)}', 'error')
    return redirect(request.referrer or url_for('admin.question_manager'))

@bp.route('/users')
@admin_required
def users_manager():
    page = request.args.get('page', 1, type=int)
    users = User.query.paginate(page=page, per_page=20, error_out=False)
    
    # Calculate stats for each user
    users_with_stats = []
    for user in users.items:
        exam_count = ExamRecord.query.filter_by(user_id=user.id).count()
        pass_count = ExamRecord.query.filter_by(user_id=user.id, passed=True).count()
        users_with_stats.append({
            'user': user,
            'exam_count': exam_count,
            'pass_count': pass_count
        })
    
    return render_template('admin/users.html',
                         users_with_stats=users_with_stats,
                         pagination=users)


@bp.route('/users/add', methods=['GET', 'POST'])
@admin_required
def add_user():
    if request.method == 'POST':
        first_name = (request.form.get('first_name') or '').strip()
        last_name = (request.form.get('last_name') or '').strip()
        file_number = (request.form.get('file_number') or '').strip()

        if not first_name or not last_name or not file_number:
            flash('First name, last name and file number are required', 'error')
            return redirect(request.url)

        # ensure file_number is unique
        existing = User.query.filter_by(file_number=file_number).first()
        if existing:
            flash('A user with that file number already exists', 'error')
            return redirect(request.url)

        try:
            full_name = f"{first_name} {last_name}"
            user = User(
                first_name=first_name,
                last_name=last_name,
                file_number=file_number,
                full_name=full_name
            )
            db.session.add(user)
            db.session.commit()
            flash('User added successfully', 'success')
            return redirect(url_for('admin.users_manager'))
        except Exception as e:
            db.session.rollback()
            flash(f'Error creating user: {str(e)}', 'error')
            return redirect(request.url)

    return render_template('admin/add_user.html')

@bp.route('/users/delete/<int:user_id>', methods=['POST'])
@admin_required
def delete_user(user_id):
    user = User.query.get_or_404(user_id)
    user_name = user.full_name
    
    try:
        # Delete all exam records for this user
        ExamRecord.query.filter_by(user_id=user_id).delete(synchronize_session=False)
        # Delete the user
        db.session.delete(user)
        db.session.commit()
        flash(f'User "{user_name}" and all their exam records deleted successfully', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'Error deleting user: {str(e)}', 'error')
    
    return redirect(request.referrer or url_for('admin.users_manager'))

@bp.route('/logout')
def admin_logout():
    session.pop('admin_id', None)
    session.pop('admin_username', None)
    flash('Logged out successfully', 'info')
    return redirect(url_for('main.landing'))