# LapTrack - Resource Management System

A Flask-based kiosk application for tracking and managing laptop inventory in educational environments. Built for Star Academics tutoring center to automate device checkouts, enforce usage limits, and ensure fair resource distribution.

## The Problem

Manual tracking of laptop usage at Star Academics led to inefficiencies and unfair distribution of resources:

- No systematic way to track which student had which device
- Students could monopolize laptops, preventing others from accessing them
- Staff had no visibility into usage patterns or time limits
- No enforcement mechanism for weekly usage quotas
- Manual logbooks were error-prone and time-consuming

## The Solution

LapTrack automates the entire checkout process through a shared kiosk interface that:

- **Tracks device availability** in real-time
- **Enforces weekly usage limits** automatically (10 hours, 5 checkouts per week)
- **Prevents resource hoarding** by blocking students from checking out multiple devices
- **Records session duration** from checkout to check-in
- **Provides usage analytics** for both students and administrators

## Tech Stack

- **Backend:** Python 3.13, Flask 3.0
- **Database:** SQLAlchemy 2.0 with SQLite
- **Frontend:** Bootstrap 5 (responsive kiosk interface)
- **Architecture:** Single-device kiosk mode with transaction-safe database operations

## Key Features

### Usage Enforcement
- Weekly hour limits (configurable, default 10 hours)
- Weekly checkout limits (configurable, default 5 checkouts)
- Warning system at 80% of limits
- Automatic weekly reset (Monday 00:00:00)

### Kiosk-Specific Protections
- Prevents students from checking out multiple devices simultaneously
- Blocks checkout attempts when weekly limits are exceeded
- Validates device availability before checkout
- Handles edge cases (missing records, concurrent access)

### Time Tracking
- Accurate session duration calculation using datetime subtraction
- Tracks both completed and active checkout sessions
- Aggregates weekly usage across multiple checkout periods
- Human-readable time formatting (hours and minutes)

### Data Integrity
- Atomic transactions for all database operations
- Automatic rollback on errors
- SQLite-safe session management (no database locking)
- Comprehensive error logging

## Installation

### Prerequisites
- Python 3.8 or higher
- pip (Python package manager)

### Setup

1. Clone the repository:
```bash
git clone https://github.com/yourusername/LapTrack.git
cd LapTrack
```

2. Create and activate a virtual environment:
```bash
python3 -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

3. Install dependencies:
```bash
pip install -r requirements.txt
```

4. Configure environment (optional):
```bash
# Create .env file for production settings
echo "SECRET_KEY=your-secret-key-here" > .env
echo "DATABASE_URL=sqlite:///laptops.db" >> .env
```

5. Run the application:
```bash
python app.py
```

The application will start on `http://localhost:5001`

## Configuration

Edit `config.py` to customize usage limits:

```python
MAX_WEEKLY_HOURS = 10.0           # Maximum hours per student per week
MAX_WEEKLY_CHECKOUTS = 5          # Maximum checkouts per student per week
WARNING_THRESHOLD = 0.8            # Show warning at 80% of limits
```

## Usage

### For Students (Kiosk Interface)

1. Navigate to the kiosk device
2. Select your name from the student list
3. Click "Checkout" on an available laptop
4. When finished, click "Check In" to return the device

### For Administrators

- View all students: `http://localhost:5001/students`
- Add new student: `http://localhost:5001/add_student`
- Add new laptop: `http://localhost:5001/add_laptop`
- View student history: Click student name from the list

## Database Schema

### Student
- `id`: Primary key
- `name`: Student full name
- `weekly_usage_count`: Checkout counter (legacy field, deprecated)
- `total_usage_count`: Lifetime checkout counter
- `weekly_hours`: Cached weekly hours (updated on page load)

### Laptop
- `id`: Primary key
- `status`: 'available' or 'in-use'

### Checkout
- `id`: Primary key
- `student_id`: Foreign key to Student
- `laptop_id`: Foreign key to Laptop
- `checkout_time`: Timestamp of checkout
- `checkin_time`: Timestamp of check-in (NULL if active)

## Business Logic

### Weekly Limit Calculation

Checkout counts and hours are calculated dynamically from the database, not from cached counters. This ensures accurate limits without requiring weekly reset jobs.

**Week Boundary:** Monday 00:00:00 UTC

**Checkout Count:**
```python
# Queries database for checkouts since start of week
Checkout.query.filter(
    student_id == student.id,
    checkout_time >= start_of_week
).count()
```

**Time Calculation:**
```python
# Aggregates duration of all checkouts this week
for checkout in weekly_checkouts:
    end_time = checkout.checkin_time or datetime.utcnow()
    duration = end_time - checkout.checkout_time
    total_hours += duration.total_seconds() / 3600
```

### Double Checkout Prevention

Before allowing a checkout, the system queries for any active (not checked in) checkouts by the student:

```python
active_checkout = Checkout.query.filter_by(
    student_id=student_id,
    checkin_time=None
).first()

if active_checkout:
    # Block checkout attempt
```

## Deployment

### Production Recommendations

1. **Use a production WSGI server** (Gunicorn or uWSGI):
```bash
pip install gunicorn
gunicorn -w 4 -b 0.0.0.0:5001 app:app
```

2. **Set a secure SECRET_KEY** via environment variable:
```bash
export SECRET_KEY=$(python -c 'import secrets; print(secrets.token_hex(32))')
```

3. **Enable database backups:**
```bash
# Cron job to backup SQLite database daily
0 2 * * * cp /path/to/instance/laptops.db /path/to/backups/laptops_$(date +\%Y\%m\%d).db
```

4. **Configure reverse proxy** (nginx or Apache) for SSL/TLS

## Testing

Run the test suite:
```bash
pytest test_qa.py
```

Test coverage includes:
- Database schema validation
- Checkout/check-in operations
- Kiosk-specific validations
- Usage limit enforcement
- Edge case handling
- Error recovery and rollback

## Project Structure

```
LapTrack/
├── app.py                 # Flask application and routes
├── models.py              # SQLAlchemy database models
├── config.py              # Configuration classes
├── database.py            # Database initialization
├── requirements.txt       # Python dependencies
├── templates/             # HTML templates
├── static/                # CSS, JavaScript, images
└── instance/              # SQLite database (gitignored)
```

## License

MIT License - see LICENSE file for details

## Contributing

Pull requests are welcome. For major changes, please open an issue first to discuss proposed changes.

## Author

Built for Star Academics Tutoring Center

## Acknowledgments

- Flask framework for rapid development
- SQLAlchemy for robust database management
- Bootstrap for responsive UI components
