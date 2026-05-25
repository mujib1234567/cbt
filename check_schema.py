import os
import sqlite3

basedir = os.path.abspath('.')
db_path = os.path.join(basedir, 'instance', 'exam_portal.db')
print('db_path=', db_path)
print('exists=', os.path.exists(db_path))
if os.path.exists(db_path):
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    cur.execute("PRAGMA table_info('exam_records')")
    rows = cur.fetchall()
    print('schema:')
    for row in rows:
        print(row)
    cur.execute("SELECT name, sql FROM sqlite_master WHERE type='table' AND name='exam_records'")
    print('master:')
    print(cur.fetchall())
    conn.close()
