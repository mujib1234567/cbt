from app import create_app, db
from sqlalchemy import inspect

app = create_app()
with app.app_context():
    inspector = inspect(db.engine)
    if inspector.has_table('exam_records'):
        print('columns:', [col['name'] for col in inspector.get_columns('exam_records')])
    else:
        print('exam_records table missing')
    print('URI:', app.config.get('SQLALCHEMY_DATABASE_URI'))
