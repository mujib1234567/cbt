from flask import Blueprint, render_template, request, redirect, url_for, flash, session, jsonify
import random
import json
from datetime import datetime, timedelta
from app import db
from app.models import User, Question, ExamRecord, Category
from app.utils.decorators import teacher_required
from app.config import Config

bp = Blueprint('exam', __name__)

@bp.route('/start', methods=['GET', 'POST'])
@teacher_required
def start_exam():
    categories = Category.query.all()
    question_count = Question.query.count()
    
    if request.method == 'POST':
        category_key = request.form.get('category')
        
        if not category_key:
            flash('Please select an exam category', 'error')
            return redirect(url_for('exam.start_exam'))
        
        if question_count < Config.EXAM_QUESTION_COUNT:
            flash(f'Insufficient questions. Only {question_count} available.', 'error')
            return redirect(url_for('exam.start_exam'))
        
        # Get all questions for the selected category
        if category_key == 'all':
            questions = Question.query.all()
        else:
            category = Category.query.filter_by(key=category_key).first_or_404()
            questions = Question.query.filter_by(category_id=category.id).all()
        
        if len(questions) < Config.EXAM_QUESTION_COUNT:
            flash(f'Not enough questions in this category.', 'error')
            return redirect(url_for('exam.start_exam'))
        
        # Get all questions already attempted by this user
        attempted_questions = set()
        user_exams = ExamRecord.query.filter_by(user_id=session['user_id']).all()
        for exam in user_exams:
            if exam.question_ids:
                question_ids = json.loads(exam.question_ids)
                attempted_questions.update(question_ids)
        
        # Filter out attempted questions from available pool
        available_questions = [q for q in questions if q.id not in attempted_questions]
        
        # Check if there are enough unattempted questions
        if len(available_questions) < Config.EXAM_QUESTION_COUNT:
            remaining = Config.EXAM_QUESTION_COUNT - len(available_questions)
            flash(f'Not enough unattempted questions. You have {len(available_questions)} new questions left in this category. '
                  f'You need {remaining} more to complete an exam.', 'info')
            return redirect(url_for('exam.start_exam'))
        
        # Select random questions from available pool
        selected = random.sample(available_questions, Config.EXAM_QUESTION_COUNT)
        question_ids = [q.id for q in selected]
        
        session['exam'] = {
            'question_ids': question_ids,
            'category': category_key,
            'start_time': datetime.utcnow().isoformat(),
            'answers': {}
        }
        
        return redirect(url_for('exam.take_exam'))
    
    return render_template('start_exam.html', 
                         categories=categories, 
                         question_count=question_count,
                         exam_count=Config.EXAM_QUESTION_COUNT,
                         exam_duration=Config.EXAM_DURATION_MINUTES)

@bp.route('/take', methods=['GET', 'POST'])
@teacher_required
def take_exam():
    if 'exam' not in session:
        flash('No active exam session.', 'error')
        return redirect(url_for('exam.start_exam'))
    
    exam_data = session['exam']
    start_time = datetime.fromisoformat(exam_data['start_time'])
    end_time = start_time + timedelta(minutes=Config.EXAM_DURATION_MINUTES)
    
    # Check if time expired - auto submit
    if datetime.utcnow() > end_time:
        return process_exam_submission()
    
    question_ids = exam_data['question_ids']
    questions_db = Question.query.filter(Question.id.in_(question_ids)).all()
    question_dict = {q.id: q for q in questions_db}
    questions = [{'id': qid, 'question': question_dict[qid].to_dict()} for qid in question_ids]
    
    current_q = int(request.args.get('q', 0))

    if request.method == 'POST':
        question_id = request.form.get('question_id')
        answer = request.form.get('answer')

        if question_id and answer:
            session['exam']['answers'][question_id] = answer
            session.modified = True

        if request.form.get('action') == 'submit':
            return process_exam_submission()

        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return jsonify({'success': True})

        next_q = current_q + 1
        if next_q < len(questions):
            return redirect(url_for('exam.take_exam', q=next_q))

    return render_template('exam.html',
                         questions=questions,
                         current_index=current_q,
                         total=len(questions),
                         answers=exam_data['answers'],
                         end_time_ts=int(end_time.timestamp() * 1000),
                         category=exam_data['category'])

def process_exam_submission():
    """Process exam submission - called on manual submit or auto-submit when time expires."""
    if 'exam' not in session:
        return redirect(url_for('exam.start_exam'))
    
    exam_data = session['exam']
    answers = exam_data['answers']
    question_ids = exam_data['question_ids']
    
    correct_count = 0
    detailed_answers = {}
    
    questions = Question.query.filter(Question.id.in_(question_ids)).all()
    question_map = {q.id: q for q in questions}
    
    for qid in question_ids:
        qid_int = int(qid)
        question = question_map.get(qid_int)
        user_answer = answers.get(str(qid), '')
        is_correct = question and user_answer.upper() == question.correct_answer.upper()
        
        if is_correct:
            correct_count += 1
        
        detailed_answers[qid] = {
            'question': question.to_dict(include_answer=True) if question else {},
            'selected': user_answer,
            'correct': question.correct_answer if question else '',
            'is_correct': is_correct,
            'explanation': question.explanation if question else ''
        }
    
    total = len(question_ids)
    percentage = round((correct_count / total) * 100, 1) if total > 0 else 0
    passed = percentage >= Config.EXAM_PASS_PERCENTAGE
    
    record = ExamRecord(
        user_id=session['user_id'],
        category_key=exam_data['category'],
        score=correct_count,
        total_questions=total,
        percentage=percentage,
        passed=passed,
        answers=json.dumps(detailed_answers),
        question_ids=json.dumps(question_ids)
    )
    db.session.add(record)
    db.session.commit()
    
    session.pop('exam', None)
    
    return redirect(url_for('exam.result', record_id=record.id))

@bp.route('/submit', methods=['POST'])
@teacher_required
def submit_exam():
    return process_exam_submission()

@bp.route('/result/<int:record_id>')
@teacher_required
def result(record_id):
    record = ExamRecord.query.get_or_404(record_id)
    
    if record.user_id != session['user_id']:
        flash('Unauthorized access.', 'error')
        return redirect(url_for('main.landing'))
    
    answers = json.loads(record.answers) if record.answers else {}
    category = Category.query.filter_by(key=record.category_key).first()
    
    # Calculate attempted and un-attempted questions
    if category:
        total_category_questions = Question.query.filter_by(category_id=category.id).count()
    elif record.category_key == 'all':
        total_category_questions = Question.query.count()
    else:
        total_category_questions = 0
    
    # Get all attempted question IDs for this user in this category
    attempted_questions = set()
    user_exams = ExamRecord.query.filter_by(user_id=record.user_id, category_key=record.category_key).all()
    for exam in user_exams:
        if exam.question_ids:
            question_ids = json.loads(exam.question_ids)
            attempted_questions.update(question_ids)
    
    attempted_count = len(attempted_questions)
    unattempted_count = max(0, total_category_questions - attempted_count)
    
    # Determine performance grade
    if record.percentage >= 80:
        performance = 'Excellent'
        performance_color = '#4caf50'
    elif record.percentage >= 60:
        performance = 'Good'
        performance_color = '#2196f3'
    elif record.percentage >= 50:
        performance = 'Pass'
        performance_color = '#ff9800'
    else:
        performance = 'Fail'
        performance_color = '#f44336'
    
    return render_template('exam_result.html', 
                         record=record, 
                         answers=answers,
                         category_label=category.label if category else record.category_key,
                         performance=performance,
                         performance_color=performance_color,
                         total_category_questions=total_category_questions,
                         attempted_count=attempted_count,
                         unattempted_count=unattempted_count)

@bp.route('/history')
@teacher_required
def history():
    user = User.query.get(session['user_id'])
    records = ExamRecord.query.filter_by(user_id=user.id)\
                              .order_by(ExamRecord.date.desc()).all()
    
    if not records:
        flash('No exam history found. Take your first exam!', 'info')
    
    return render_template('exam_history.html', 
                         user=user, 
                         records=records,
                         categories={c.key: c for c in Category.query.all()})