from datetime import date
from secrets import token_urlsafe
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from flask import Blueprint, abort, flash, jsonify, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from app.extensions import db
from app.models import Group, GroupMember, Task, TaskCompletion, User
from app.routes.tasks import available_goals
from app.scheduling import is_recurring_today
from app.services import streaks
from app.services.badges import get_streak_badges
from app.services.progression import get_user_lifetime_xp
from app.services.ranking import RANK_THRESHOLDS, calculate_rank
from app.services.streaks import lock_and_advance

bp = Blueprint("pages", __name__)


def goal_summaries(goals):
    if not goals:
        return []
    children = (
        db.session.execute(
            db.select(Task)
            .where(
                Task.user_id == current_user.id,
                Task.task_type == "short",
                Task.parent_task_id.in_([goal.id for goal in goals]),
                Task.is_deleted.is_(False),
            )
            .order_by(Task.created_at.desc(), Task.id.desc())
        )
        .scalars()
        .all()
    )
    grouped = {goal.id: [] for goal in goals}
    for child in children:
        grouped[child.parent_task_id].append(child)
    summaries = []
    for goal in goals:
        subtasks = grouped[goal.id]
        one_time = [child for child in subtasks if child.recurrence == "none"]
        completed = sum(child.status == "completed" for child in one_time)
        summaries.append(
            {
                "task": goal,
                "subtasks": [child for child in subtasks if child.status == "pending"],
                "completed": completed,
                "total": len(one_time),
                "can_complete": bool(one_time) and completed == len(one_time),
            }
        )
    return summaries


@bp.get("/")
def index():
    return render_template("index.html")


@bp.get("/dashboard")
@login_required
def dashboard():
    lock_and_advance(current_user._get_current_object())
    db.session.commit()
    streak_status = streaks.streak_status(current_user) if current_user.streak_timezone else None
    lifetime_xp = db.session.scalar(
        db.select(db.func.coalesce(db.func.sum(TaskCompletion.points_awarded), 0)).where(
            TaskCompletion.user_id == current_user.id
        )
    )
    rank_info = calculate_rank(lifetime_xp)
    goals = goal_summaries(available_goals())
    local_date = request.args.get("date")
    if local_date is None:
        return render_template(
            "dashboard.html",
            user=current_user,
            today=None,
            lifetime_xp=lifetime_xp,
            rank_info=rank_info,
            goals=goals,
            streak_status=streak_status,
        )

    try:
        today = date.fromisoformat(local_date)
        if today.isoformat() != local_date:
            raise ValueError
    except ValueError:
        abort(400, description="Invalid local date.")

    tasks = (
        db.session.execute(
            db.select(Task)
            .where(
                Task.user_id == current_user.id,
                Task.status == "pending",
                Task.task_type == "short",
                Task.is_deleted.is_(False),
            )
            .order_by(Task.created_at.desc(), Task.id.desc())
        )
        .scalars()
        .all()
    )
    one_time = [
        task
        for task in tasks
        if task.recurrence == "none" and task.deadline and task.deadline.date() == today
    ]
    completed_ids = set(
        db.session.execute(
            db.select(TaskCompletion.task_id).where(
                TaskCompletion.user_id == current_user.id, TaskCompletion.occurrence_date == today
            )
        ).scalars()
    )
    recurring = [
        task for task in tasks if task.id not in completed_ids and is_recurring_today(task, today)
    ]
    missing_start = [
        task
        for task in tasks
        if task.recurrence in {"weekly", "monthly"}
        and not task.recurrence_days
        and task.recurrence_start is None
    ]
    return render_template(
        "dashboard.html",
        user=current_user,
        today=today,
        one_time=one_time,
        recurring=recurring,
        missing_start=missing_start,
        lifetime_xp=lifetime_xp,
        goals=goals,
        rank_info=rank_info,
        streak_status=streak_status,
    )


@bp.post("/streak_timezone")
@login_required
def streak_timezone():
    data = request.get_json(silent=True)
    name = data.get("timezone") if isinstance(data, dict) else None
    if not isinstance(name, str) or not name or len(name) > 64:
        abort(400, description="A valid timezone is required.")
    try:
        ZoneInfo(name)
    except (ValueError, ZoneInfoNotFoundError):
        abort(400, description="A valid timezone is required.")

    user = current_user._get_current_object()
    lock_and_advance(user)
    if user.streak_timezone is None:
        user.streak_timezone = name
        user.streak_date = streaks.local_today(user)
    db.session.commit()
    return jsonify(
        timezone=user.streak_timezone,
        count=user.streak_count,
        status=streaks.streak_status(user),
    )


@bp.get("/tasks")
@login_required
def tasks():
    user_tasks = (
        db.session.execute(
            db.select(Task)
            .where(
                Task.user_id == current_user.id,
                Task.status == "pending",
                Task.is_deleted.is_(False),
            )
            .order_by(Task.created_at.desc(), Task.id.desc())
        )
        .scalars()
        .all()
    )
    goals = goal_summaries([task for task in user_tasks if task.task_type == "long"])
    active_goal_ids = {summary["task"].id for summary in goals}
    standalone = [
        task
        for task in user_tasks
        if task.task_type == "short" and task.parent_task_id not in active_goal_ids
    ]
    return render_template("tasks.html", user=current_user, tasks=standalone, goals=goals)


@bp.get("/task_archive")
@login_required
def task_archive():
    completed_at = (
        db.select(db.func.max(TaskCompletion.completed_at))
        .where(
            TaskCompletion.task_id == Task.id,
            TaskCompletion.user_id == current_user.id,
            TaskCompletion.occurrence_date.is_(None),
        )
        .scalar_subquery()
    )
    completed_tasks = db.session.execute(
        db.select(Task, completed_at.label("completed_at"))
        .where(
            Task.user_id == current_user.id,
            Task.status == "completed",
            Task.recurrence == "none",
            Task.is_deleted.is_(False),
        )
        .order_by(completed_at.desc(), Task.id.desc())
    ).all()
    return render_template("task_archive.html", tasks=completed_tasks)


@bp.get("/progress")
@login_required
def progress():
    lifetime_xp = get_user_lifetime_xp(current_user.id)

    rank_info = calculate_rank(lifetime_xp)

    return render_template(
        "progress.html",
        user=current_user,
        rank_info=rank_info,
        ranks=RANK_THRESHOLDS,
        streak_badges=get_streak_badges(current_user.id),
    )


@bp.get("/groups")
@login_required
def groups():
    user_groups = (
        db.session.execute(
            db.select(Group)
            .join(GroupMember, GroupMember.group_id == Group.id)
            .where(GroupMember.user_id == current_user.id)
            .order_by(Group.name, Group.id)
        )
        .scalars()
        .all()
    )
    return render_template("groups.html", user=current_user, groups=user_groups)


@bp.get("/group/<int:group_id>")
@login_required
def group_detail(group_id):
    group = db.session.execute(
        db.select(Group)
        .join(GroupMember, GroupMember.group_id == Group.id)
        .where(Group.id == group_id, GroupMember.user_id == current_user.id)
    ).scalar_one_or_none()
    if group is None:
        abort(404)
    total_xp = db.func.coalesce(db.func.sum(TaskCompletion.points_awarded), 0).label("total_xp")
    members = db.session.execute(
        db.select(User.username, total_xp)
        .select_from(GroupMember)
        .join(User, User.id == GroupMember.user_id)
        .outerjoin(TaskCompletion, TaskCompletion.user_id == User.id)
        .where(GroupMember.group_id == group.id)
        .group_by(User.id, User.username)
        .order_by(total_xp.desc(), User.username, User.id)
    ).all()
    return render_template("group_detail.html", user=current_user, group=group, members=members)


@bp.get("/group_creation")
@login_required
def group_creation():
    return render_template("group_creation.html", user=current_user)


@bp.get("/group_invitations")
@login_required
def group_invitations():
    return render_template("group_invitations.html", user=current_user)


@bp.post("/create_group")
@login_required
def create_group():
    group_name = request.form.get("group_name", "").strip()
    if not group_name or len(group_name) > 100:
        return render_template(
            "group_creation.html",
            user=current_user,
            error="Enter a group name of up to 100 characters.",
        ), 400
    new_group = Group(name=group_name, owner_id=current_user.id, invite_code=token_urlsafe(24))
    db.session.add(new_group)
    db.session.flush()
    db.session.add(GroupMember(group_id=new_group.id, user_id=current_user.id))
    db.session.commit()
    return redirect(url_for("pages.group_detail", group_id=new_group.id))


@bp.post("/join_group")
@login_required
def join_group():
    invite_code = request.form.get("invite_code", "").strip()
    group = db.session.execute(
        db.select(Group).where(Group.invite_code == invite_code)
    ).scalar_one_or_none()
    if group is None:
        return render_template(
            "group_invitations.html",
            user=current_user,
            error="Invalid invite code.",
        ), 400
    if not db.session.execute(
        db.select(GroupMember).where(
            GroupMember.group_id == group.id, GroupMember.user_id == current_user.id
        )
    ).scalar_one_or_none():
        db.session.add(GroupMember(group_id=group.id, user_id=current_user.id))
        db.session.commit()
    return redirect(url_for("pages.group_detail", group_id=group.id))


@bp.post("/leave_group")
@login_required
def leave_group():
    group_id = request.form.get("group_id", type=int)
    result = db.session.execute(
        db.select(GroupMember, Group)
        .join(Group, Group.id == GroupMember.group_id)
        .where(GroupMember.group_id == group_id, GroupMember.user_id == current_user.id)
    ).one_or_none()
    if result:
        membership, group = result
        if group.owner_id == current_user.id:
            flash("Owners cannot leave their group.")
            return redirect(url_for("pages.group_detail", group_id=group_id), code=303)
        db.session.delete(membership)
        db.session.commit()
    return redirect(url_for("pages.groups"))


@bp.get("/task_creation")
@login_required
def task_creation():
    return render_template("task_creation.html", user=current_user, goals=available_goals())
