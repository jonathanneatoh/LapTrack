"""Database models for the LapTrack inventory tracking system.

This module defines the core models for managing laptop inventory, student records,
and checkout transactions in a tutoring center kiosk environment.
"""

from datetime import datetime, timedelta
from database import db


class Laptop(db.Model):
    """Represents a laptop device in the inventory system.

    Each laptop tracks its availability status and maintains a relationship
    with checkout records to track usage history.

    Attributes:
        id: Unique identifier for the laptop.
        status: Current status ('available' or 'in-use').
        checkouts: Relationship to all checkout records for this laptop.
    """

    id = db.Column(db.Integer, primary_key=True)
    status = db.Column(db.String(20), default='available')
    checkouts = db.relationship('Checkout', backref='laptop', lazy=True)

    def get_current_user(self):
        """Retrieves the student currently using this laptop.

        Returns:
            Student object if laptop is checked out, None otherwise.
        """
        if self.status == 'in-use':
            current_checkout = Checkout.query.filter_by(
                laptop_id=self.id,
                checkin_time=None
            ).first()
            if current_checkout:
                return current_checkout.student
        return None

class Student(db.Model):
    """Represents a student user of the laptop inventory system.

    Tracks student information, usage statistics, and checkout history.
    Enforces weekly usage limits and provides formatted usage information.

    Attributes:
        id: Unique identifier for the student.
        name: Student's full name.
        weekly_usage_count: Number of checkouts this week.
        total_usage_count: Total checkouts across all time.
        weekly_hours: Accumulated hours of laptop usage this week.
        checkouts: Relationship to all checkout records for this student.
    """

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    weekly_usage_count = db.Column(db.Integer, default=0)
    total_usage_count = db.Column(db.Integer, default=0)
    weekly_hours = db.Column(db.Float, default=0.0)
    checkouts = db.relationship('Checkout', backref='student', lazy=True)

    def calculate_weekly_hours(self):
        """Calculates total laptop usage hours for the current week.

        Computes usage from Monday 00:00:00 through the current time,
        including any active (not yet checked in) sessions.

        Returns:
            float: Total hours rounded to one decimal place.
        """
        today = datetime.utcnow()
        start_of_week = today - timedelta(days=today.weekday())
        start_of_week = start_of_week.replace(hour=0, minute=0, second=0, microsecond=0)

        weekly_checkouts = Checkout.query.filter(
            Checkout.student_id == self.id,
            Checkout.checkout_time >= start_of_week
        ).all()

        total_hours = 0.0
        for checkout in weekly_checkouts:
            end_time = checkout.checkin_time or datetime.utcnow()
            duration = end_time - checkout.checkout_time
            total_hours += duration.total_seconds() / 3600

        self.weekly_hours = round(total_hours, 1)
        return self.weekly_hours

    def get_formatted_usage_time(self):
        """Converts weekly hours to a human-readable format.

        Returns:
            str: Usage time formatted as "X hour(s) and Y minute(s)"
                or "No usage this week" if zero usage.
        """
        hours = int(self.weekly_hours)
        minutes = int((self.weekly_hours - hours) * 60)

        if hours == 0 and minutes == 0:
            return "No usage this week"

        parts = []
        if hours > 0:
            parts.append(f"{hours} hour{'s' if hours != 1 else ''}")
        if minutes > 0:
            parts.append(f"{minutes} minute{'s' if minutes != 1 else ''}")

        return " and ".join(parts)

    def get_weekly_checkout_count(self):
        """Counts total checkouts for the current week.

        Queries database for checkout records since Monday 00:00:00.
        This ensures the count automatically resets each week without
        requiring manual intervention or cron jobs.

        Returns:
            int: Number of checkouts this week.
        """
        today = datetime.utcnow()
        start_of_week = today - timedelta(days=today.weekday())
        start_of_week = start_of_week.replace(hour=0, minute=0, second=0, microsecond=0)

        return Checkout.query.filter(
            Checkout.student_id == self.id,
            Checkout.checkout_time >= start_of_week
        ).count()

    def get_usage_status(self, config):
        """Evaluates student's current usage against configured limits.

        Args:
            config: Dictionary containing MAX_WEEKLY_HOURS, MAX_WEEKLY_CHECKOUTS,
                   and WARNING_THRESHOLD configuration values.

        Returns:
            tuple: (status_string, message_string) where status is one of:
                  'exceeded' - Limit has been reached or surpassed
                  'warning' - Approaching limit (>= warning threshold)
                  'ok' - Within acceptable usage limits
        """
        hours = self.calculate_weekly_hours()
        checkout_count = self.get_weekly_checkout_count()
        warning_hours = config['MAX_WEEKLY_HOURS'] * config['WARNING_THRESHOLD']

        if hours >= config['MAX_WEEKLY_HOURS']:
            return 'exceeded', f'Weekly limit exceeded ({self.get_formatted_usage_time()})'
        elif hours >= warning_hours:
            return 'warning', f'Near limit: {self.get_formatted_usage_time()}'
        elif checkout_count >= config['MAX_WEEKLY_CHECKOUTS']:
            return 'exceeded', f'Weekly checkout limit reached ({checkout_count}/{config["MAX_WEEKLY_CHECKOUTS"]})'
        return 'ok', ''

    def get_current_checkout_duration(self):
        """Retrieves the duration of any active checkout session.

        Returns:
            str: Formatted duration string, or None if no active checkout.
        """
        current_checkout = Checkout.query.filter_by(
            student_id=self.id,
            checkin_time=None
        ).first()

        if current_checkout:
            duration = datetime.utcnow() - current_checkout.checkout_time
            hours = duration.total_seconds() / 3600
            return self.format_duration(hours)
        return None

    def get_weekly_duration(self):
        """Calculates total duration of all checkouts this week.

        Returns:
            str: Formatted duration string of weekly usage.
        """
        today = datetime.utcnow()
        start_of_week = today - timedelta(days=today.weekday())
        start_of_week = start_of_week.replace(hour=0, minute=0, second=0, microsecond=0)

        weekly_checkouts = Checkout.query.filter(
            Checkout.student_id == self.id,
            Checkout.checkout_time >= start_of_week
        ).all()

        total_duration = timedelta()
        for checkout in weekly_checkouts:
            end_time = checkout.checkin_time or datetime.utcnow()
            duration = end_time - checkout.checkout_time
            total_duration += duration

        return self.format_duration(total_duration.total_seconds() / 3600)

    def format_duration(self, hours):
        """Formats hours into a human-readable duration string.

        Args:
            hours: Number of hours as a float.

        Returns:
            str: Formatted string like "X hour(s) and Y minute(s)"
                or "Just started" if duration is negligible.
        """
        hours_int = int(hours)
        minutes = int((hours - hours_int) * 60)

        parts = []
        if hours_int > 0:
            parts.append(f"{hours_int} hour{'s' if hours_int != 1 else ''}")
        if minutes > 0:
            parts.append(f"{minutes} minute{'s' if minutes != 1 else ''}")

        return " and ".join(parts) if parts else "Just started"

class Checkout(db.Model):
    """Represents a laptop checkout transaction.

    Records when a student checks out and returns a laptop, enabling
    usage tracking and audit history.

    Attributes:
        id: Unique identifier for the checkout record.
        student_id: Foreign key to the Student who checked out the laptop.
        laptop_id: Foreign key to the Laptop that was checked out.
        checkout_time: Timestamp when the laptop was checked out.
        checkin_time: Timestamp when the laptop was returned (None if still active).
    """

    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey('student.id'), nullable=False)
    laptop_id = db.Column(db.Integer, db.ForeignKey('laptop.id'), nullable=False)
    checkout_time = db.Column(db.DateTime, default=datetime.utcnow)
    checkin_time = db.Column(db.DateTime, nullable=True)

