import os
import random
from functools import wraps

from flask import (
    Flask, request, redirect,
    url_for, render_template,
    jsonify, abort, flash
)
from flask_sqlalchemy import SQLAlchemy
from flask_login import (
    LoginManager, UserMixin,
    login_user, logout_user,
    login_required, current_user
)
from werkzeug.security import generate_password_hash, check_password_hash

# =======================
# APP CONFIG
# =======================

app = Flask(__name__)
app.config['SECRET_KEY'] = os.getenv("SECRET_KEY", "dev-secret")

app.config['SQLALCHEMY_DATABASE_URI'] = os.getenv(
    "DATABASE_URL",
    "postgresql://postgres:amri1234@localhost:5432/lingualearn"
)
app.config['SQLALCHEMY_ENGINE_OPTIONS'] = {
    "pool_pre_ping": True
}
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)

login_manager = LoginManager(app)
login_manager.login_view = 'login'

# =======================
# MODELS
# =======================

class User(UserMixin, db.Model):
    __tablename__ = 'user'

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(100), unique=True, nullable=False)
    password = db.Column(db.String(255), nullable=False)
    is_admin = db.Column(db.Boolean, default=False)
    score = db.Column(db.Integer, default=0)


class Vocabulary(db.Model):
    __tablename__ = 'vocabulary'

    id = db.Column(db.Integer, primary_key=True)
    word = db.Column(db.String(100), nullable=False)
    meaning = db.Column(db.String(200), nullable=False)
    language = db.Column(db.String(10), nullable=False)


class Quiz(db.Model):
    __tablename__ = 'quiz'

    id = db.Column(db.Integer, primary_key=True)
    question = db.Column(db.String(255), nullable=False)
    a = db.Column(db.String(100), nullable=False)
    b = db.Column(db.String(100), nullable=False)
    c = db.Column(db.String(100), nullable=False)
    d = db.Column(db.String(100), nullable=False)
    answer = db.Column(db.String(1), nullable=False)


class Achievement(db.Model):
    __tablename__ = 'achievement'

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(100), nullable=False)
    description = db.Column(db.String(200))
    min_score = db.Column(db.Integer, default=0)


class UserAchievement(db.Model):
    __tablename__ = 'user_achievement'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey('user.id'),
        nullable=False
    )
    achievement_id = db.Column(
        db.Integer,
        db.ForeignKey('achievement.id'),
        nullable=False
    )

    achievement = db.relationship('Achievement', backref='users')

# =======================
# LOGIN MANAGER
# =======================

@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))


@app.context_processor
def inject_user():
    return dict(current_user=current_user)

# =======================
# MIDDLEWARE
# =======================

def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_admin:
            abort(403)
        return f(*args, **kwargs)
    return decorated_function


def check_achievement(user):
    achievements = Achievement.query.all()
    owned = {
        ua.achievement_id
        for ua in UserAchievement.query.filter_by(user_id=user.id)
    }

    for a in achievements:
        if user.score >= a.min_score and a.id not in owned:
            db.session.add(
                UserAchievement(
                    user_id=user.id,
                    achievement_id=a.id
                )
            )
    db.session.commit()

# =======================
# AUTH ROUTES
# =======================

@app.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))

    if request.method == 'POST':
        user = User.query.filter_by(
            username=request.form['username']
        ).first()

        if user and check_password_hash(
            user.password,
            request.form['password']
        ):
            login_user(user)
            return redirect(url_for('dashboard'))

        flash("Username atau password salah", "danger")

    return render_template('auth/login.html')


@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        if User.query.filter_by(
            username=request.form['username']
        ).first():
            flash("Username sudah digunakan", "danger")
            return redirect(url_for('register'))

        user = User(
            username=request.form['username'],
            password=generate_password_hash(
                request.form['password']
            )
        )
        db.session.add(user)
        db.session.commit()
        return redirect(url_for('login'))

    return render_template('auth/register.html')


@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('login'))

# =======================
# USER ROUTES
# =======================

@app.route('/')
@login_required
def dashboard():
    achievements = []

    if not current_user.is_admin:
        check_achievement(current_user)

        achievements = (
            db.session.query(Achievement)
            .join(UserAchievement)
            .filter(
                UserAchievement.user_id ==
                current_user.id
            )
            .all()
        )

    return render_template(
        'user/dashboard.html',
        user=current_user,
        achievements=achievements
    )


@app.route('/flashcard')
@login_required
def flashcard():
    return render_template('user/flashcard.html')


@app.route('/quiz')
@login_required
def quiz_page():
    return render_template('user/quiz.html')


@app.route('/quiz/submit', methods=['POST'])
@login_required
def quiz_submit():
    data = request.get_json()

    if data.get('correct'):
        current_user.score += 10
        db.session.commit()
        check_achievement(current_user)

    return jsonify(score=current_user.score)


@app.route('/progress')
@login_required
def progress():
    return render_template('user/progress.html')


@app.route('/vocabulary')
@login_required
def vocabulary():
    keyword = request.args.get('q', '')
    language = request.args.get('lang', '')

    query = Vocabulary.query

    if keyword:
        query = query.filter(
            Vocabulary.word.contains(keyword) |
            Vocabulary.meaning.contains(keyword)
        )

    if language:
        query = query.filter_by(language=language)

    data = query.all()
    languages = (
        db.session
        .query(Vocabulary.language)
        .distinct()
        .all()
    )

    return render_template(
        'user/vocabulary.html',
        data=data,
        languages=[l[0] for l in languages],
        keyword=keyword,
        selected_lang=language
    )

# =======================
# ADMIN ROUTES
# =======================

@app.route('/admin/dashboard')
@login_required
@admin_required
def admin_dashboard():
    return render_template(
        'admin/dashboard.html',
        user=current_user,
        users_count=User.query.count(),
        vocab_count=Vocabulary.query.count(),
        quiz_count=Quiz.query.count()
    )


@app.route('/admin/users')
@login_required
@admin_required
def admin_users():
    users = User.query.all()
    return render_template(
        'admin/users.html',
        users=users
    )


@app.route('/admin/users/edit/<int:id>', methods=['GET', 'POST'])
@login_required
@admin_required
def edit_user(id):
    user = User.query.get_or_404(id)

    if request.method == 'POST':
        user.username = request.form['username']
        user.score = int(request.form['score'])
        user.is_admin = bool(
            request.form.get('is_admin')
        )

        if request.form['password']:
            user.password = generate_password_hash(
                request.form['password']
            )

        db.session.commit()
        return redirect('/admin/users')

    return render_template(
        'admin/edit_user.html',
        user=user
    )


@app.route('/admin/users/delete/<int:id>')
@login_required
@admin_required
def delete_user(id):
    user = User.query.get_or_404(id)

    if user.id == current_user.id:
        abort(403)

    db.session.delete(user)
    db.session.commit()
    return redirect('/admin/users')


@app.route('/admin/vocabulary', methods=['GET', 'POST'])
@login_required
@admin_required
def admin_vocabulary():
    if request.method == 'POST':
        vocab = Vocabulary(
            word=request.form['word'],
            meaning=request.form['meaning'],
            language=request.form['language']
        )
        db.session.add(vocab)
        db.session.commit()
        return redirect('/admin/vocabulary')

    data = Vocabulary.query.all()
    return render_template(
        'admin/vocabulary.html',
        data=data
    )


@app.route('/admin/vocabulary/delete/<int:id>')
@login_required
@admin_required
def delete_vocabulary(id):
    vocab = Vocabulary.query.get_or_404(id)
    db.session.delete(vocab)
    db.session.commit()
    return redirect('/admin/vocabulary')


@app.route('/admin/quiz', methods=['GET', 'POST'])
@login_required
@admin_required
def admin_quiz():
    if request.method == 'POST':
        quiz = Quiz(
            question=request.form['question'],
            a=request.form['a'],
            b=request.form['b'],
            c=request.form['c'],
            d=request.form['d'],
            answer=request.form['answer']
        )
        db.session.add(quiz)
        db.session.commit()
        return redirect('/admin/quiz')

    data = Quiz.query.all()
    return render_template(
        'admin/quiz.html',
        data=data
    )


@app.route('/admin/quiz/delete/<int:id>')
@login_required
@admin_required
def delete_quiz(id):
    quiz = Quiz.query.get_or_404(id)
    db.session.delete(quiz)
    db.session.commit()
    return redirect('/admin/quiz')

# =======================
# API ROUTES
# =======================

@app.route('/api/flashcard')
@login_required
def api_flashcard():
    vocab = Vocabulary.query.order_by(
        db.func.random()
    ).first()

    if not vocab:
        return jsonify(
            word="No Data",
            meaning="Kosakata belum tersedia"
        )

    return jsonify(
        word=vocab.word,
        meaning=vocab.meaning
    )


@app.route('/api/quiz')
@login_required
def api_quiz():
    q = Quiz.query.order_by(
        db.func.random()
    ).first()

    if not q:
        return jsonify(
            question="Belum ada soal",
            options=[]
        )

    return jsonify(
        question=q.question,
        options=[q.a, q.b, q.c, q.d]
    )

# =======================
# INIT DB
# =======================

with app.app_context():
    db.create_all()

# =======================
# RUN
# =======================

if __name__ == '__main__':
    app.run(debug=True)
