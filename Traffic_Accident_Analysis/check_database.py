import os
import sqlite3

database_path = os.environ.get(
    "DATABASE_PATH",
    os.path.join("database", "traffic_accidents.db")
)

connection = sqlite3.connect(database_path)

print("\nDATABASE TABLES:")
tables = connection.execute(
    "SELECT name FROM sqlite_master WHERE type='table'"
).fetchall()

for table in tables:
    print("-", table[0])

print("\nDATABASE VIEWS:")
views = connection.execute(
    "SELECT name FROM sqlite_master WHERE type='view'"
).fetchall()

for view in views:
    print("-", view[0])

connection.close()
