"""Statistics use cases spanning tasks, users and categories (aggregations done in SQL, no N+1)."""
from datetime import timedelta

from sqlalchemy import case, func

from src.database import db
from src.models import Category, Task, User
from src.utils.constants import (
    CLOSED_TASK_STATUSES,
    HIGH_PRIORITY_THRESHOLD,
    PRIORITY_LABELS,
    RECENT_ACTIVITY_DAYS,
    TASK_STATUS_CANCELLED,
    TASK_STATUS_DONE,
    TASK_STATUS_IN_PROGRESS,
    TASK_STATUS_PENDING,
    VALID_TASK_STATUSES,
)
from src.utils.time import utcnow


def completion_rate(completed, total):
    return round((completed / total) * 100, 2) if total > 0 else 0


def _count_tasks():
    return db.session.scalar(db.select(func.count(Task.id)))


def _count_tasks_by(column):
    return dict(db.session.execute(db.select(column, func.count(Task.id)).group_by(column)).all())


def _status_counts():
    by_status = _count_tasks_by(Task.status)
    return {status: by_status.get(status, 0) for status in VALID_TASK_STATUSES}


def _overdue_tasks(now):
    query = (
        db.select(Task)
        .where(Task.due_date.is_not(None), Task.due_date < now, Task.status.not_in(CLOSED_TASK_STATUSES))
        .order_by(Task.id)
    )
    return db.session.scalars(query).all()


def task_stats():
    total = _count_tasks()
    statuses = _status_counts()
    return {
        "total": total,
        "pending": statuses[TASK_STATUS_PENDING],
        "in_progress": statuses[TASK_STATUS_IN_PROGRESS],
        "done": statuses[TASK_STATUS_DONE],
        "cancelled": statuses[TASK_STATUS_CANCELLED],
        "overdue": len(_overdue_tasks(utcnow())),
        "completion_rate": completion_rate(statuses[TASK_STATUS_DONE], total),
    }


def _user_productivity():
    completed = func.sum(case((Task.status == TASK_STATUS_DONE, 1), else_=0))
    query = (
        db.select(User.id, User.name, func.count(Task.id), completed)
        .outerjoin(Task, Task.user_id == User.id)
        .group_by(User.id)
        .order_by(User.id)
    )
    return [
        {
            "user_id": user_id,
            "user_name": user_name,
            "total_tasks": total,
            "completed_tasks": done or 0,
            "completion_rate": completion_rate(done or 0, total),
        }
        for user_id, user_name, total, done in db.session.execute(query).all()
    ]


def summary_report():
    now = utcnow()
    recent_cutoff = now - timedelta(days=RECENT_ACTIVITY_DAYS)
    by_priority = _count_tasks_by(Task.priority)
    overdue = _overdue_tasks(now)

    tasks_created_recently = db.session.scalar(
        db.select(func.count(Task.id)).where(Task.created_at >= recent_cutoff)
    )
    tasks_completed_recently = db.session.scalar(
        db.select(func.count(Task.id)).where(Task.status == TASK_STATUS_DONE, Task.updated_at >= recent_cutoff)
    )

    return {
        "generated_at": str(now),
        "overview": {
            "total_tasks": _count_tasks(),
            "total_users": User.count(),
            "total_categories": Category.count(),
        },
        "tasks_by_status": _status_counts(),
        "tasks_by_priority": {label: by_priority.get(priority, 0) for priority, label in PRIORITY_LABELS.items()},
        "overdue": {
            "count": len(overdue),
            "tasks": [task.to_overdue_dict(now) for task in overdue],
        },
        "recent_activity": {
            "tasks_created_last_7_days": tasks_created_recently,
            "tasks_completed_last_7_days": tasks_completed_recently,
        },
        "user_productivity": _user_productivity(),
    }


def user_report(user):
    tasks = Task.list_by_user(user.id)
    now = utcnow()
    statuses = {status: 0 for status in VALID_TASK_STATUSES}
    for task in tasks:
        if task.status in statuses:
            statuses[task.status] += 1
    total = len(tasks)
    return {
        "user": {"id": user.id, "name": user.name, "email": user.email},
        "statistics": {
            "total_tasks": total,
            "done": statuses[TASK_STATUS_DONE],
            "pending": statuses[TASK_STATUS_PENDING],
            "in_progress": statuses[TASK_STATUS_IN_PROGRESS],
            "cancelled": statuses[TASK_STATUS_CANCELLED],
            "overdue": sum(1 for task in tasks if task.is_overdue(now)),
            "high_priority": sum(1 for task in tasks if task.priority <= HIGH_PRIORITY_THRESHOLD),
            "completion_rate": completion_rate(statuses[TASK_STATUS_DONE], total),
        },
    }
