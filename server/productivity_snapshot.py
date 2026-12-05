"""Per-turn productivity snapshot: tasks, goals, events, reminders.

Contributed to the engine's prompt builder through
``UwuchatExtension.productivity_snapshot`` — see
``plans/repo-separation.md`` phase 1 (issue #249). Moved here verbatim
from the engine's ``per_turn_context.py``, where these four functions
were the only UwUchat-specific content in an otherwise engine-generic
file.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Optional

from projects.uwuchat.server.models.calendar_event import CalendarEvent
from projects.uwuchat.server.models.goal import Goal, GoalStatus
from projects.uwuchat.server.models.task import Task, TaskStatus


def _build_task_lines(user_id: int) -> Optional[list[str]]:
    """Return compact task descriptions for open/in-progress tasks.

    Format: 'Call dentist (due Thu)', 'Finish report (overdue)'.
    Returns None when the user has no active tasks, or when the
    active project does not define task models.
    """
    active_statuses = [TaskStatus.OPEN.value, TaskStatus.IN_PROGRESS.value]
    rows = (
        Task.objects.query(Task.title, Task.due_date)
        .filter(
            Task.user_id == user_id,
            Task.status.in_(active_statuses),
            Task.deleted.is_(False),
        )
        .order_by(Task.due_date.asc().nulls_last())
        .limit(5)
        .all()
    )
    if not rows:
        return None

    today = datetime.now(timezone.utc).date()
    lines: list[str] = []
    for title, due in rows:
        suffix = ""
        if due is not None:
            if due < today:
                suffix = " (overdue)"
            else:
                suffix = f" (due {_short_date(due)})"
        lines.append(f"{title}{suffix}")
    return lines


def _build_goal_lines(user_id: int) -> Optional[list[str]]:
    """Return compact goal descriptions for active goals.

    Format: 'Run a 5K by Oct 1'.
    Returns None when the user has no active goals, or when the
    active project does not define goal models.
    """
    rows = (
        Goal.objects.query(Goal.title, Goal.target_date)
        .filter(
            Goal.user_id == user_id,
            Goal.status == GoalStatus.ACTIVE.value,
            Goal.deleted.is_(False),
        )
        .order_by(Goal.target_date.asc().nulls_last())
        .limit(3)
        .all()
    )
    if not rows:
        return None

    lines: list[str] = []
    for title, target in rows:
        if target:
            lines.append(f"{title} by {_short_date(target)}")
        else:
            lines.append(title)
    return lines


def _build_today_event_lines(
    user_id: int,
    chatbot_id: int | None = None,
    omnipotent: bool = False,
) -> Optional[list[str]]:
    """Return compact descriptions of today's calendar events.

    Format: 'Team standup 9am', 'Lunch with Sarah 12:30pm'.
    Returns None when the user has no events today.

    When *chatbot_id* is provided and *omnipotent* is False,
    only events belonging to that chatbot are returned.
    When *omnipotent* is True, all of the user's events
    across all chatbots are returned.
    """
    now = datetime.now(timezone.utc)
    day_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    day_end = day_start + timedelta(days=1)

    filters = [
        CalendarEvent.user_id == user_id,
        CalendarEvent.starts_at >= day_start,
        CalendarEvent.starts_at < day_end,
        CalendarEvent.deleted.is_(False),
    ]
    if chatbot_id is not None and not omnipotent:
        filters.append(CalendarEvent.chatbot_id == chatbot_id)

    rows = (
        CalendarEvent.objects.query(
            CalendarEvent.title, CalendarEvent.starts_at,
            CalendarEvent.all_day,
        )
        .filter(*filters)
        .order_by(CalendarEvent.starts_at.asc())
        .limit(5)
        .all()
    )
    if not rows:
        return None

    lines: list[str] = []
    for title, starts, all_day in rows:
        if all_day:
            lines.append(title)
        else:
            time_str = _format_event_time(starts)
            lines.append(f"{title} {time_str}")
    return lines


def _build_recurring_reminder_lines(
    user_id: int,
    chatbot_id: int | None = None,
    omnipotent: bool = False,
) -> Optional[list[str]]:
    """Return compact descriptions of today's recurring reminders.

    Format: 'Take vitamins', 'Workout'.
    Returns None when no reminders match today's weekday.
    Only includes rows where ``is_recurring_reminder=True`` and
    today's weekday abbreviation is in ``recurrence_days``.
    """
    today_abbr = datetime.now(timezone.utc).strftime("%a").upper()

    filters = [
        CalendarEvent.user_id == user_id,
        CalendarEvent.is_recurring_reminder.is_(True),
        CalendarEvent.recurrence_days.ilike(f"%{today_abbr}%"),
        CalendarEvent.deleted.is_(False),
    ]
    if chatbot_id is not None and not omnipotent:
        filters.append(CalendarEvent.chatbot_id == chatbot_id)

    rows = (
        CalendarEvent.objects.query(
            CalendarEvent.title, CalendarEvent.starts_at,
        )
        .filter(*filters)
        .order_by(CalendarEvent.starts_at.asc())
        .limit(5)
        .all()
    )
    if not rows:
        return None

    lines: list[str] = []
    for title, starts in rows:
        time_str = _format_event_time(starts)
        lines.append(f"{title} {time_str}")
    return lines


def _short_date(d: datetime.date) -> str:
    """Return a compact date string: 'Thu', 'Oct 1', or 'Jun 30'."""
    now = datetime.now(timezone.utc).date()
    diff = (d - now).days
    if 0 <= diff <= 6:
        return d.strftime("%a")
    if d.year == now.year:
        return d.strftime("%b %-d")
    return d.strftime("%b %-d, %Y")


def _format_event_time(starts_at: datetime) -> str:
    """Return a friendly time string: '9am', '12:30pm'."""
    hour = starts_at.hour
    minute = starts_at.minute
    ampm = "am" if hour < 12 else "pm"
    display_hour = hour if hour != 0 else 12
    if display_hour > 12:
        display_hour -= 12
    if minute == 0:
        return f"{display_hour}{ampm}"
    return f"{display_hour}:{minute:02d}{ampm}"




def build_productivity_snapshot(
    user_id: int,
    chatbot_id: Optional[int],
    omnipotent: bool,
) -> dict[str, list[str]]:
    """Return the snapshot dict for ``ExtensionConfig.
    productivity_snapshot``: task/goal/event/reminder lines, omitting
    any key whose list would be empty."""
    snapshot: dict[str, list[str]] = {}
    tasks = _build_task_lines(user_id)
    if tasks:
        snapshot["tasks"] = tasks
    goals = _build_goal_lines(user_id)
    if goals:
        snapshot["goals"] = goals
    events = _build_today_event_lines(
        user_id, chatbot_id=chatbot_id, omnipotent=omnipotent,
    )
    if events:
        snapshot["events"] = events
    reminders = _build_recurring_reminder_lines(
        user_id, chatbot_id=chatbot_id, omnipotent=omnipotent,
    )
    if reminders:
        snapshot["reminders"] = reminders
    return snapshot
