import sqlite3

conn = sqlite3.connect("database.db")
c = conn.cursor()

# Check if 'budget' column exists in 'users' table
c.execute("PRAGMA table_info(users)")
columns = [info[1] for info in c.fetchall()]

if "budget" not in columns:
    c.execute("ALTER TABLE users ADD COLUMN budget REAL DEFAULT 1000")
    print("Added 'budget' column to users table.")
else:
    print("'budget' column already exists.")

conn.commit()
conn.close()
