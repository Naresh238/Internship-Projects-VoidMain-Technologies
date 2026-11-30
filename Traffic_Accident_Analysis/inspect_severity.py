import os
import sqlite3

database_path = os.environ.get(
    "DATABASE_PATH",
    os.path.join("database", "traffic_accidents.db")
)

conn = sqlite3.connect(database_path)

print("\nACCIDENT TABLE COLUMNS:")
for column in conn.execute("PRAGMA table_info(accidents)"):
    print(column[1])

print("\nACCIDENT SEVERITY VALUES:")
try:
    rows = conn.execute("""
        SELECT collision_severity, COUNT(DISTINCT collision_index)
        FROM accidents
        GROUP BY collision_severity
        ORDER BY collision_severity
    """).fetchall()

    for row in rows:
        print(row)
except sqlite3.Error as error:
    print("Error:", error)

conn.close()
