from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
db = SQLAlchemy()

class Admin(db.Model):
    id=db.Column(db.Integer, primary_key=True)
    username=db.Column(db.String(80), unique=True, nullable=False)
    password_hash=db.Column(db.String(255), nullable=False)
    def set_password(self, p): self.password_hash=generate_password_hash(p)
    def check_password(self, p): return check_password_hash(self.password_hash,p)

class Department(db.Model):
    id=db.Column(db.Integer, primary_key=True)
    name=db.Column(db.String(120), nullable=False)
    code=db.Column(db.String(20), unique=True, nullable=False)

class AcademicClass(db.Model):
    id=db.Column(db.Integer, primary_key=True)
    department_id=db.Column(db.Integer, db.ForeignKey('department.id'), nullable=False)
    academic_year=db.Column(db.String(30), default='2026-27')
    semester=db.Column(db.Integer, nullable=False)
    section=db.Column(db.String(10), nullable=False)
    student_count=db.Column(db.Integer, default=60)
    department=db.relationship('Department')

class Faculty(db.Model):
    id=db.Column(db.Integer, primary_key=True)
    name=db.Column(db.String(120), nullable=False)
    email=db.Column(db.String(120), unique=True, nullable=False)
    department_id=db.Column(db.Integer, db.ForeignKey('department.id'), nullable=False)
    specialization=db.Column(db.String(120), default='')
    max_weekly=db.Column(db.Integer, default=20)
    max_daily=db.Column(db.Integer, default=5)
    unavailable=db.Column(db.Text, default='')
    department=db.relationship('Department')

class Classroom(db.Model):
    id=db.Column(db.Integer, primary_key=True)
    name=db.Column(db.String(80), unique=True, nullable=False)
    room_type=db.Column(db.String(30), default='Classroom')
    building=db.Column(db.String(80), default='')
    capacity=db.Column(db.Integer, default=60)
    equipment=db.Column(db.String(255), default='')

class Subject(db.Model):
    id=db.Column(db.Integer, primary_key=True)
    code=db.Column(db.String(20), unique=True, nullable=False)
    name=db.Column(db.String(120), nullable=False)
    department_id=db.Column(db.Integer, db.ForeignKey('department.id'), nullable=False)
    semester=db.Column(db.Integer, nullable=False)
    subject_type=db.Column(db.String(30), default='Theory')
    weekly_hours=db.Column(db.Integer, default=4)
    faculty_id=db.Column(db.Integer, db.ForeignKey('faculty.id'), nullable=False)
    room_type=db.Column(db.String(30), default='Classroom')
    department=db.relationship('Department')
    faculty=db.relationship('Faculty')

class TimeSlot(db.Model):
    id=db.Column(db.Integer, primary_key=True)
    day=db.Column(db.String(20), nullable=False)
    period=db.Column(db.Integer, nullable=False)
    start_time=db.Column(db.String(10), nullable=False)
    end_time=db.Column(db.String(10), nullable=False)
    is_break=db.Column(db.Boolean, default=False)

class FacultyAvailability(db.Model):
    id=db.Column(db.Integer, primary_key=True)
    faculty_id=db.Column(db.Integer, db.ForeignKey('faculty.id'), nullable=False)
    day=db.Column(db.String(20), nullable=False)
    period=db.Column(db.Integer, nullable=False)
    available=db.Column(db.Boolean, default=True)

class Timetable(db.Model):
    id=db.Column(db.Integer, primary_key=True)
    title=db.Column(db.String(160), nullable=False)
    created_at=db.Column(db.DateTime, server_default=db.func.now())

class TimetableEntry(db.Model):
    id=db.Column(db.Integer, primary_key=True)
    timetable_id=db.Column(db.Integer, db.ForeignKey('timetable.id'), nullable=False)
    class_id=db.Column(db.Integer, db.ForeignKey('academic_class.id'), nullable=False)
    subject_id=db.Column(db.Integer, db.ForeignKey('subject.id'), nullable=False)
    faculty_id=db.Column(db.Integer, db.ForeignKey('faculty.id'), nullable=False)
    classroom_id=db.Column(db.Integer, db.ForeignKey('classroom.id'), nullable=False)
    day=db.Column(db.String(20), nullable=False)
    period=db.Column(db.Integer, nullable=False)
    timetable=db.relationship('Timetable', backref='entries')
    academic_class=db.relationship('AcademicClass')
    subject=db.relationship('Subject')
    faculty=db.relationship('Faculty')
    classroom=db.relationship('Classroom')

class GenerationLog(db.Model):
    id=db.Column(db.Integer, primary_key=True)
    status=db.Column(db.String(30), nullable=False)
    message=db.Column(db.Text, nullable=False)
    created_at=db.Column(db.DateTime, server_default=db.func.now())
