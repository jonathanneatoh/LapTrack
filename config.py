"""Configuration settings for the LapTrack application.

Defines environment-specific configurations for development, production, and testing.
"""

import os
from datetime import timedelta


class Config:
    """Base configuration class with default settings.

    Contains common configuration values shared across all environments,
    including database settings, security keys, and usage limit parameters.

    Attributes:
        SECRET_KEY: Flask secret key for session management.
        SQLALCHEMY_DATABASE_URI: Database connection string.
        SQLALCHEMY_TRACK_MODIFICATIONS: Disable SQLAlchemy event tracking.
        MAX_WEEKLY_HOURS: Maximum hours a student can use laptops per week.
        MAX_WEEKLY_CHECKOUTS: Maximum number of checkouts per student per week.
        WARNING_THRESHOLD: Percentage of limit at which to show warnings (0.0-1.0).
        MAX_CHECKOUT_DURATION: Maximum duration for a single checkout session.
    """

    SECRET_KEY = os.environ.get('SECRET_KEY') or 'dev-key-please-change-in-production'

    SQLALCHEMY_DATABASE_URI = os.environ.get('DATABASE_URL') or 'sqlite:///laptops.db'
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    MAX_WEEKLY_HOURS = 10.0
    MAX_WEEKLY_CHECKOUTS = 5
    WARNING_THRESHOLD = 0.8
    MAX_CHECKOUT_DURATION = timedelta(hours=4)


class DevelopmentConfig(Config):
    """Development environment configuration.

    Enables debug mode and uses development-specific settings.
    """

    DEBUG = True


class ProductionConfig(Config):
    """Production environment configuration.

    Disables debug mode. In production, ensure SECRET_KEY and DATABASE_URL
    are set via environment variables.
    """

    DEBUG = False


class TestingConfig(Config):
    """Testing environment configuration.

    Uses an isolated test database to prevent interference with development data.
    """

    TESTING = True
    SQLALCHEMY_DATABASE_URI = 'sqlite:///test.db'
    