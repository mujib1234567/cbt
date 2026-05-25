import os
from datetime import timedelta

basedir = os.path.abspath(os.path.dirname(__file__))

class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'dev-secret-key-change-in-production'
    SQLALCHEMY_DATABASE_URI = os.environ.get('DATABASE_URL') or \
        'sqlite:///' + os.path.join(basedir, '..', 'instance', 'exam_portal.db')
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    
    EXAM_QUESTION_COUNT = 40
    EXAM_DURATION_MINUTES = 35
    EXAM_PASS_PERCENTAGE = 70
    
    PERMANENT_SESSION_LIFETIME = timedelta(hours=2)
    
    DEFAULT_ADMIN_USERNAME = 'admin'
    DEFAULT_ADMIN_PASSWORD = 'admin123'


class DevelopmentConfig(Config):
    DEBUG = True


class ProductionConfig(Config):
    DEBUG = False