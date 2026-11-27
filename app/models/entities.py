from datetime import datetime, timezone

from flask_login import UserMixin
from sqlalchemy import CheckConstraint, UniqueConstraint
from werkzeug.security import check_password_hash, generate_password_hash

from app.extensions import db, login_manager


def utc_now():
    return datetime.now(timezone.utc)


class User(UserMixin, db.Model):
    __tablename__ = "users"
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), nullable=False, unique=True, index=True)
    email = db.Column(db.String(255), nullable=False, unique=True, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), default=utc_now, nullable=False)
    streak_timezone = db.Column(db.String(64), nullable=True)
    streak_date = db.Column(db.Date, nullable=True)
    streak_count = db.Column(db.Integer, nullable=False, default=0, server_default="0")
    streak_completed_today = db.Column(
        db.Boolean, nullable=False, default=False, server_default=db.false()
    )
    tasks = db.relationship("Task", back_populates="owner", lazy="select")

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)


@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id)) if user_id.isdigit() else None


class Task(db.Model):
    __tablename__ = "tasks"
    __table_args__ = (
        CheckConstraint("difficulty IN ('low','medium','high')", name="ck_task_difficulty"),
        CheckConstraint("priority IN ('low','medium','high')", name="ck_task_priority"),
        CheckConstraint("status IN ('pending','completed')", name="ck_task_status"),
        CheckConstraint("task_type IN ('short','long')", name="ck_task_type"),
        CheckConstraint(
            "task_type = 'short' OR parent_task_id IS NULL", name="ck_long_task_no_parent"
        ),
        CheckConstraint(
            "recurrence IN ('none','daily','weekly','monthly')", name="ck_task_recurrence"
        ),
    )
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    parent_task_id = db.Column(db.Integer, db.ForeignKey("tasks.id"), nullable=True)
    task_type = db.Column(db.String(5), nullable=False, default="short", server_default="short")
    title = db.Column(db.String(160), nullable=False)
    description = db.Column(db.Text, default="", nullable=False)
    difficulty = db.Column(db.String(10), nullable=False, default="low")
    priority = db.Column(db.String(10), nullable=False, default="low")
    deadline = db.Column(db.DateTime(timezone=True))
    recurrence = db.Column(db.String(10), nullable=False, default="none")
    recurrence_days = db.Column(db.String(27), nullable=True)
    recurrence_start = db.Column(db.Date, nullable=True)
    status = db.Column(db.String(10), nullable=False, default="pending")
    is_deleted = db.Column(db.Boolean, nullable=False, default=False, server_default=db.false())
    created_at = db.Column(db.DateTime(timezone=True), default=utc_now, nullable=False)
    owner = db.relationship("User", back_populates="tasks")
    subtasks = db.relationship("Task", backref=db.backref("parent", remote_side=[id]))


class TaskCompletion(db.Model):
    __tablename__ = "task_completions"
    __table_args__ = (
        UniqueConstraint("task_id", "occurrence_date", name="uq_task_completion_occurrence"),
    )
    id = db.Column(db.Integer, primary_key=True)
    task_id = db.Column(db.Integer, db.ForeignKey("tasks.id"), nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    occurrence_date = db.Column(db.Date, nullable=True)
    points_awarded = db.Column(db.Integer, nullable=False)
    completed_at = db.Column(db.DateTime(timezone=True), default=utc_now, nullable=False)


class Group(db.Model):
    __tablename__ = "groups"
    id = db.Column(db.Integer, primary_key=True)
    owner_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    name = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text, default="", nullable=False)
    rules = db.Column(db.Text, default="", nullable=False)
    invite_code = db.Column(db.String(32), nullable=False, unique=True, index=True)
    created_at = db.Column(db.DateTime(timezone=True), default=utc_now, nullable=False)


class GroupMember(db.Model):
    __tablename__ = "group_members"
    __table_args__ = (UniqueConstraint("group_id", "user_id", name="uq_group_member"),)
    id = db.Column(db.Integer, primary_key=True)
    group_id = db.Column(db.Integer, db.ForeignKey("groups.id"), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    joined_at = db.Column(db.DateTime(timezone=True), default=utc_now, nullable=False)


class GroupInvitation(db.Model):
    __tablename__ = "group_invitations"
    __table_args__ = (
        CheckConstraint(
            "status IN ('pending','accepted','declined')",
            name="ck_invite_status",
        ),
        db.Index(
            "uq_pending_group_invitation",
            "group_id",
            "invited_user_id",
            unique=True,
            sqlite_where=db.text("status = 'pending'"),
        ),
    )
    id = db.Column(db.Integer, primary_key=True)
    group_id = db.Column(db.Integer, db.ForeignKey("groups.id"), nullable=False)
    invited_user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    invited_by_user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    status = db.Column(db.String(12), nullable=False, default="pending")
    created_at = db.Column(db.DateTime(timezone=True), default=utc_now, nullable=False)


class Badge(db.Model):
    __tablename__ = "badges"
    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(40), nullable=False, unique=True)
    name = db.Column(db.String(80), nullable=False)
    description = db.Column(db.Text, nullable=False)
    milestone = db.Column(db.Integer, nullable=False)


class UserBadge(db.Model):
    __tablename__ = "user_badges"
    __table_args__ = (UniqueConstraint("user_id", "badge_id", name="uq_user_badge"),)
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    badge_id = db.Column(db.Integer, db.ForeignKey("badges.id"), nullable=False)
    awarded_at = db.Column(db.DateTime(timezone=True), default=utc_now, nullable=False)
