from app import app, db
from app import User, Vocabulary, Quiz, Achievement, UserAchievement
import sqlite3

# ==========================
# SQLITE CONNECTION
# ==========================
sqlite_conn = sqlite3.connect("lingualearn.db")
sqlite_conn.row_factory = sqlite3.Row
cur = sqlite_conn.cursor()

with app.app_context():
    print("🚀 Migrasi dimulai...")

    # ================= USERS =================
    cur.execute("SELECT * FROM user")
    for u in cur.fetchall():
        exists = User.query.filter_by(username=u["username"]).first()
        if not exists:
            db.session.add(User(
                username=u["username"],
                password=u["password"],
                is_admin=u["is_admin"],
                score=u["score"]
            ))
    db.session.commit()
    print("✔ Users migrated")

    # ================= VOCABULARY =================
    cur.execute("SELECT * FROM vocabulary")
    for v in cur.fetchall():
        exists = Vocabulary.query.filter_by(
            word=v["word"],
            language=v["language"]
        ).first()
        if not exists:
            db.session.add(Vocabulary(
                word=v["word"],
                meaning=v["meaning"],
                language=v["language"]
            ))
    db.session.commit()
    print("✔ Vocabulary migrated")

    # ================= QUIZ =================
    cur.execute("SELECT * FROM quiz")
    for q in cur.fetchall():
        exists = Quiz.query.filter_by(question=q["question"]).first()
        if not exists:
            db.session.add(Quiz(
                question=q["question"],
                a=q["a"],
                b=q["b"],
                c=q["c"],
                d=q["d"],
                answer=q["answer"]
            ))
    db.session.commit()
    print("✔ Quiz migrated")

    # ================= ACHIEVEMENT =================
    cur.execute("SELECT * FROM achievement")
    for a in cur.fetchall():
        exists = Achievement.query.filter_by(title=a["title"]).first()
        if not exists:
            db.session.add(Achievement(
                title=a["title"],
                description=a["description"],
                min_score=a["min_score"]
            ))
    db.session.commit()
    print("✔ Achievement migrated")

    # ================= USER ACHIEVEMENT =================
    cur.execute("SELECT * FROM user_achievement")
    for ua in cur.fetchall():
        exists = UserAchievement.query.filter_by(
            user_id=ua["user_id"],
            achievement_id=ua["achievement_id"]
        ).first()
        if not exists:
            db.session.add(UserAchievement(
                user_id=ua["user_id"],
                achievement_id=ua["achievement_id"]
            ))
    db.session.commit()
    print("✔ UserAchievement migrated")

    print("✅ MIGRASI BERHASIL 100%")
