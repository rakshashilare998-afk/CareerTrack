
from database import get_db_connection, create_tables
from werkzeug.security import generate_password_hash

create_tables()

conn = get_db_connection()

admin = conn.execute(
    "SELECT id FROM admins LIMIT 1"
).fetchone()

email = "admin@gmail.com"
password = generate_password_hash("praful123")

if admin:
    conn.execute("""
        UPDATE admins
        SET name = ?, email = ?, password = ?
        WHERE id = ?
    """, ("CareerTrack Admin", email, password, admin["id"]))

    print("Existing admin account updated!")

else:
    conn.execute("""
        INSERT INTO admins (name, email, password)
        VALUES (?, ?, ?)
    """, ("CareerTrack Admin", email, password))

    print("New admin account created!")

conn.commit()
conn.close()

print("Admin setup completed!")
