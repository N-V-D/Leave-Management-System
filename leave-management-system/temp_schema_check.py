import sqlite3

conn = sqlite3.connect('leave.db')
cur = conn.cursor()
cur.execute("SELECT name, sql FROM sqlite_master WHERE type='table'")
for name, sql in cur.fetchall():
    print(name)
    print(sql)
    print('---')
conn.close()
