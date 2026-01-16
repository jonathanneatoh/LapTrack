"""LapTrack - Flask-based laptop inventory tracking system.

This application manages laptop checkouts in a tutoring center kiosk environment.
Students can check out and return laptops through a shared kiosk device, with
automatic usage tracking and limit enforcement.
"""

from flask import Flask, render_template, request, redirect, url_for, flash
from sqlalchemy.exc import SQLAlchemyError
from datetime import datetime
from config import DevelopmentConfig
from database import db
from models import Laptop, Student, Checkout


def create_app():
    """Creates and configures the Flask application.

    Initializes the database connection and creates all required tables.

    Returns:
        Flask: Configured Flask application instance.
    """
    app = Flask(__name__)
    app.config.from_object(DevelopmentConfig)

    db.init_app(app)

    with app.app_context():
        db.create_all()

    return app


app = create_app()


def get_config_values():
    """Retrieves configuration values for usage limits.

    Returns:
        dict: Configuration dictionary with MAX_WEEKLY_HOURS,
              MAX_WEEKLY_CHECKOUTS, and WARNING_THRESHOLD.
    """
    return {
        'MAX_WEEKLY_HOURS': app.config['MAX_WEEKLY_HOURS'],
        'MAX_WEEKLY_CHECKOUTS': app.config['MAX_WEEKLY_CHECKOUTS'],
        'WARNING_THRESHOLD': app.config['WARNING_THRESHOLD']
    }

@app.route('/')
def index():
    """Renders the main kiosk interface.

    Displays all laptops with their availability status and all students
    with their current usage statistics.

    Returns:
        str: Rendered HTML template for the kiosk home page.
    """
    laptops = Laptop.query.all()
    students = Student.query.all()

    for student in students:
        student.calculate_weekly_hours()

    return render_template('index.html',
                         laptops=laptops,
                         students=students,
                         config=get_config_values())

@app.route('/checkout/<int:laptop_id>', methods=['POST'])
def checkout_laptop(laptop_id):
    """Processes a laptop checkout request.

    Validates the laptop availability, student eligibility, and usage limits
    before creating a checkout record. Prevents students from checking out
    multiple laptops simultaneously (kiosk-specific rule).

    Args:
        laptop_id: The ID of the laptop to check out.

    Returns:
        Response: Redirect to index page with success or error message.
    """
    try:
        laptop = Laptop.query.get_or_404(laptop_id)

        if laptop.status != 'available':
            flash('Laptop is not available', 'danger')
            return redirect(url_for('index'))

        student_id = request.form.get('student_id')
        if not student_id:
            flash('Student ID is required', 'danger')
            return redirect(url_for('index'))

        student = Student.query.get_or_404(student_id)

        active_checkout = Checkout.query.filter_by(
            student_id=student_id,
            checkin_time=None
        ).first()

        if active_checkout:
            flash('You already have a laptop checked out. Please return it first.', 'danger')
            return redirect(url_for('index'))

        status, message = student.get_usage_status(get_config_values())
        if status == 'exceeded':
            flash(f'Cannot checkout: {message}', 'danger')
            return redirect(url_for('index'))

        checkout = Checkout(
            student_id=student_id,
            laptop_id=laptop_id,
            checkout_time=datetime.utcnow()
        )

        laptop.status = 'in-use'
        student.weekly_usage_count += 1
        student.total_usage_count += 1

        db.session.add(checkout)
        db.session.commit()

        flash('Laptop checked out successfully', 'success')
        return redirect(url_for('index'))

    except SQLAlchemyError as e:
        db.session.rollback()
        flash('Database error occurred. Please try again.', 'danger')
        app.logger.error(f'Checkout error for laptop {laptop_id}: {str(e)}')
        return redirect(url_for('index'))
    
@app.route('/checkin/<int:laptop_id>', methods=['POST'])
def checkin_laptop(laptop_id):
    """Processes a laptop check-in (return) request.

    Marks the laptop as available and records the check-in time.
    Handles edge cases where the laptop is already checked in or
    the checkout record is missing.

    Args:
        laptop_id: The ID of the laptop to check in.

    Returns:
        Response: Redirect to index page with success or error message.
    """
    try:
        laptop = Laptop.query.get_or_404(laptop_id)

        if laptop.status == 'available':
            flash('Laptop is already checked in', 'warning')
            return redirect(url_for('index'))

        checkout = Checkout.query.filter_by(
            laptop_id=laptop_id,
            checkin_time=None
        ).first()

        if not checkout:
            flash('No active checkout found for this laptop', 'danger')
            laptop.status = 'available'
            db.session.commit()
            return redirect(url_for('index'))

        checkout.checkin_time = datetime.utcnow()
        laptop.status = 'available'

        db.session.commit()
        flash('Laptop checked in successfully', 'success')
        return redirect(url_for('index'))

    except SQLAlchemyError as e:
        db.session.rollback()
        flash('Database error occurred. Please try again.', 'danger')
        app.logger.error(f'Checkin error for laptop {laptop_id}: {str(e)}')
        return redirect(url_for('index'))

@app.route('/students')
def list_students():
    """Displays a list of all registered students.

    Shows current usage statistics and status for each student.

    Returns:
        str: Rendered HTML template with student list.
    """
    students = Student.query.all()

    for student in students:
        student.calculate_weekly_hours()

    return render_template('students.html',
                         students=students,
                         config=get_config_values())

@app.route('/student/<int:student_id>')
def student_history(student_id):
    """Displays detailed checkout history for a specific student.

    Args:
        student_id: The ID of the student.

    Returns:
        str: Rendered HTML template with student's checkout history.
    """
    student = Student.query.get_or_404(student_id)
    checkouts = Checkout.query.filter_by(
        student_id=student_id
    ).order_by(Checkout.checkout_time.desc()).all()

    return render_template('student_history.html',
                         student=student,
                         checkouts=checkouts)

@app.route('/add_student', methods=['GET', 'POST'])
def add_student():
    """Handles student registration form.

    GET: Displays the student registration form.
    POST: Processes the form and creates a new student record.

    Returns:
        Response: Rendered form template or redirect to student list.
    """
    if request.method == 'POST':
        try:
            name = request.form.get('name', '').strip()

            if not name:
                flash('Student name is required', 'danger')
                return redirect(url_for('add_student'))

            student = Student(name=name)
            db.session.add(student)
            db.session.commit()

            flash('Student added successfully', 'success')
            return redirect(url_for('list_students'))

        except SQLAlchemyError as e:
            db.session.rollback()
            flash('Database error occurred. Please try again.', 'danger')
            app.logger.error(f'Error adding student: {str(e)}')
            return redirect(url_for('add_student'))

    return render_template('add_student.html')

@app.route('/edit_student/<int:student_id>', methods=['GET', 'POST'])
def edit_student(student_id):
    """Handles student information editing form.

    GET: Displays the edit form for the specified student.
    POST: Processes the form and updates the student record.

    Args:
        student_id: The ID of the student to edit.

    Returns:
        Response: Rendered form template or redirect to student list.
    """
    student = Student.query.get_or_404(student_id)

    if request.method == 'POST':
        try:
            name = request.form.get('name', '').strip()

            if not name:
                flash('Student name is required', 'danger')
                return redirect(url_for('edit_student', student_id=student_id))

            student.name = name
            db.session.commit()

            flash('Student updated successfully', 'success')
            return redirect(url_for('list_students'))

        except SQLAlchemyError as e:
            db.session.rollback()
            flash('Database error occurred. Please try again.', 'danger')
            app.logger.error(f'Error updating student {student_id}: {str(e)}')
            return redirect(url_for('edit_student', student_id=student_id))

    return render_template('edit_student.html', student=student)


@app.route('/delete_student/<int:student_id>', methods=['POST'])
def delete_student(student_id):
    """Deletes a student and their checkout history.

    Prevents deletion if the student has an active checkout.
    Cascades deletion to remove all associated checkout records.

    Args:
        student_id: The ID of the student to delete.

    Returns:
        Response: Redirect to student list with success or error message.
    """
    try:
        student = Student.query.get_or_404(student_id)

        active_checkout = Checkout.query.filter_by(
            student_id=student_id,
            checkin_time=None
        ).first()

        if active_checkout:
            flash('Student has active checkouts and cannot be deleted', 'error')
            return redirect(url_for('list_students'))

        Checkout.query.filter_by(student_id=student_id).delete()
        db.session.delete(student)
        db.session.commit()

        flash('Student deleted successfully', 'success')
        return redirect(url_for('list_students'))

    except SQLAlchemyError as e:
        db.session.rollback()
        flash('Database error occurred. Please try again.', 'danger')
        app.logger.error(f'Error deleting student {student_id}: {str(e)}')
        return redirect(url_for('list_students'))


@app.route('/add_laptop', methods=['GET', 'POST'])
def add_laptop():
    """Handles laptop inventory addition form.

    GET: Displays the form to add new laptops to inventory.
    POST: Processes the form and creates laptop records.
    Allows adding multiple laptops at once (max 10 per submission).

    Returns:
        Response: Rendered form template or redirect to index.
    """
    if request.method == 'POST':
        try:
            count = int(request.form.get('count', 1))
            count = min(max(1, count), 10)

            for _ in range(count):
                laptop = Laptop(status='available')
                db.session.add(laptop)

            db.session.commit()

            flash(f'{count} laptop{"s" if count > 1 else ""} added successfully', 'success')
            return redirect(url_for('index'))

        except ValueError:
            flash('Please enter a valid number', 'error')
            return redirect(url_for('add_laptop'))

        except SQLAlchemyError as e:
            db.session.rollback()
            flash('Database error occurred. Please try again.', 'danger')
            app.logger.error(f'Error adding laptops: {str(e)}')
            return redirect(url_for('add_laptop'))

    return render_template('add_laptop.html')

if __name__ == '__main__':
    app.run(debug=True, port=5001)
