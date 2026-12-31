import os
from flask import (
    Flask, render_template, request,
    redirect, url_for, session, flash
)
from werkzeug.utils import secure_filename
from werkzeug.security import (
    generate_password_hash,
    check_password_hash
)
from database import get_db_connection, create_tables
# =====================================
# FLASK CONFIGURATION
# =====================================
app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "careertrack_secret_key")
app.config["UPLOAD_FOLDER"] = os.path.join(
    app.root_path, "static", "resumes"
)

app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024

ALLOWED_EXTENSIONS = {"pdf", "doc", "docx"}


def allowed_file(filename):
    return (
        "." in filename
        and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS
    )


# =====================================
# HOME PAGE
# =====================================

@app.route("/")
def index():
    return render_template("index.html")


# =====================================
# STUDENT REGISTRATION
# =====================================

@app.route("/register", methods=["GET", "POST"])
def register():

    if request.method == "POST":

        name = request.form["name"]
        email = request.form["email"]
        password = request.form["password"]
        phone = request.form["phone"]
        course = request.form["course"]
        skills = request.form.get("skills", "")

        hashed_password = generate_password_hash(password)

        conn = get_db_connection()

        try:
            conn.execute("""
                INSERT INTO students
                (name, email, password, phone, course, skills)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (
                name,
                email,
                hashed_password,
                phone,
                course,
                skills
            ))

            conn.commit()

            flash("Registration successful! Please login.")

            return redirect(url_for("login"))

        except Exception:
            flash("Email already registered. Try another email.")

        finally:
            conn.close()

    return render_template("register.html")


# =====================================
# STUDENT LOGIN
# =====================================

@app.route("/login", methods=["GET", "POST"])
def login():

    if request.method == "POST":

        email = request.form["email"]
        password = request.form["password"]

        conn = get_db_connection()

        student = conn.execute("""
            SELECT * FROM students
            WHERE email = ?
        """, (email,)).fetchone()

        conn.close()

        if student and check_password_hash(
            student["password"], password
        ):

            session.clear()

            session["student_id"] = student["id"]
            session["student_name"] = student["name"]

            return redirect(url_for("student_dashboard"))

        flash("Invalid email or password.")

    return render_template("login.html")


# =====================================
# STUDENT DASHBOARD
# =====================================

@app.route("/student_dashboard")
def student_dashboard():

    if "student_id" not in session:
        return redirect(url_for("login"))

    conn = get_db_connection()

    student = conn.execute("""
        SELECT * FROM students
        WHERE id = ?
    """, (session["student_id"],)).fetchone()

    if not student:
        conn.close()
        session.clear()
        return redirect(url_for("login"))

    # TOTAL APPLICATIONS

    total_applications = conn.execute("""
        SELECT COUNT(*)
        FROM applications
        WHERE student_id = ?
    """, (session["student_id"],)).fetchone()[0]

    # PENDING APPLICATIONS

    pending_applications = conn.execute("""
        SELECT COUNT(*)
        FROM applications
        WHERE student_id = ?
        AND status = 'Applied'
    """, (session["student_id"],)).fetchone()[0]

    # SHORTLISTED APPLICATIONS

    shortlisted_applications = conn.execute("""
        SELECT COUNT(*)
        FROM applications
        WHERE student_id = ?
        AND status = 'Shortlisted'
    """, (session["student_id"],)).fetchone()[0]

    # REJECTED APPLICATIONS

    rejected_applications = conn.execute("""
        SELECT COUNT(*)
        FROM applications
        WHERE student_id = ?
        AND status = 'Rejected'
    """, (session["student_id"],)).fetchone()[0]

    conn.close()

    # PROFILE COMPLETION

    fields = [
        student["name"],
        student["email"],
        student["phone"],
        student["course"],
        student["skills"],
        student["resume"]
    ]

    completed_fields = sum(
        1 for field in fields
        if field and str(field).strip()
    )

    profile_completion = int(
        completed_fields / len(fields) * 100
    )

    return render_template(
        "student_dashboard.html",
        student=student,
        total_applications=total_applications,
        pending_applications=pending_applications,
        shortlisted_applications=shortlisted_applications,
        rejected_applications=rejected_applications,
        profile_completion=profile_completion
    )


# =====================================
# EDIT STUDENT PROFILE
# =====================================

@app.route("/edit_profile", methods=["GET", "POST"])
def edit_profile():

    if "student_id" not in session:
        return redirect(url_for("login"))

    conn = get_db_connection()

    student = conn.execute("""
        SELECT * FROM students
        WHERE id = ?
    """, (session["student_id"],)).fetchone()

    if not student:
        conn.close()
        session.clear()
        return redirect(url_for("login"))

    if request.method == "POST":

        name = request.form["name"]
        phone = request.form["phone"]
        course = request.form["course"]
        skills = request.form["skills"]

        conn.execute("""
            UPDATE students
            SET name = ?,
                phone = ?,
                course = ?,
                skills = ?
            WHERE id = ?
        """, (
            name,
            phone,
            course,
            skills,
            session["student_id"]
        ))

        conn.commit()
        conn.close()

        flash("Profile updated successfully!")

        return redirect(url_for("student_dashboard"))

    conn.close()

    return render_template(
        "edit_profile.html",
        student=student
    )


# =====================================
# RESUME UPLOAD
# =====================================

@app.route("/upload_resume", methods=["POST"])
def upload_resume():

    if "student_id" not in session:
        return redirect(url_for("login"))

    if "resume" not in request.files:
        flash("Please select a resume file.")
        return redirect(url_for("edit_profile"))

    file = request.files["resume"]

    if file.filename == "":
        flash("No file selected.")
        return redirect(url_for("edit_profile"))

    if not allowed_file(file.filename):
        flash("Only PDF, DOC and DOCX files are allowed.")
        return redirect(url_for("edit_profile"))

    file.seek(0, os.SEEK_END)

    if file.tell() > 5 * 1024 * 1024:
        flash("Resume file must be smaller than 5 MB.")
        return redirect(url_for("edit_profile"))

    file.seek(0)

    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)

    filename = secure_filename(file.filename)
    filename = f"student_{session['student_id']}_{filename}"

    file.save(os.path.join(app.config["UPLOAD_FOLDER"], filename))

    conn = get_db_connection()

    conn.execute("""
        UPDATE students
        SET resume = ?
        WHERE id = ?
    """, (filename, session["student_id"]))

    conn.commit()
    conn.close()

    flash("Resume uploaded successfully!")
    return redirect(url_for("edit_profile"))



# =====================================
# INTERNSHIP OPPORTUNITIES
# =====================================

@app.route("/internships")
def internships():

    if "student_id" not in session:
        return redirect(url_for("login"))

    conn = get_db_connection()

    opportunities = conn.execute("""
        SELECT *
        FROM opportunities
        WHERE opportunity_type = 'Internship'
        ORDER BY id DESC
    """).fetchall()

    conn.close()

    return render_template(
        "internships.html",
        opportunities=opportunities
    )


# =====================================
# APPLY FOR INTERNSHIP
# =====================================

@app.route("/apply/<int:opportunity_id>")
def apply_internship(opportunity_id):

    if "student_id" not in session:
        return redirect(url_for("login"))

    conn = get_db_connection()

    opportunity = conn.execute("""
        SELECT *
        FROM opportunities
        WHERE id = ?
        AND opportunity_type = 'Internship'
    """, (opportunity_id,)).fetchone()

    if not opportunity:
        conn.close()
        flash("Internship opportunity not found.")
        return redirect(url_for("internships"))

    try:

        conn.execute("""
            INSERT INTO applications
            (student_id, opportunity_id)
            VALUES (?, ?)
        """, (
            session["student_id"],
            opportunity_id
        ))

        conn.commit()

        flash("Application submitted successfully!")

    except Exception:

        flash("You have already applied for this internship.")

    finally:

        conn.close()

    return redirect(url_for("internships"))


# =====================================
# JOB OPPORTUNITIES
# =====================================

@app.route("/jobs")
def jobs():

    if "student_id" not in session:
        return redirect(url_for("login"))

    conn = get_db_connection()

    opportunities = conn.execute("""
        SELECT *
        FROM opportunities
        WHERE opportunity_type = 'Job'
        ORDER BY id DESC
    """).fetchall()

    conn.close()

    return render_template(
        "jobs.html",
        opportunities=opportunities
    )


# =====================================
# APPLY FOR JOB
# =====================================

@app.route("/apply_job/<int:opportunity_id>")
def apply_job(opportunity_id):

    if "student_id" not in session:
        return redirect(url_for("login"))

    conn = get_db_connection()

    opportunity = conn.execute("""
        SELECT *
        FROM opportunities
        WHERE id = ?
        AND opportunity_type = 'Job'
    """, (opportunity_id,)).fetchone()

    if not opportunity:
        conn.close()
        flash("Job opportunity not found.")
        return redirect(url_for("jobs"))

    try:

        conn.execute("""
            INSERT INTO applications
            (student_id, opportunity_id)
            VALUES (?, ?)
        """, (
            session["student_id"],
            opportunity_id
        ))

        conn.commit()

        flash("Job application submitted successfully!")

    except Exception:

        flash("You have already applied for this job.")

    finally:

        conn.close()

    return redirect(url_for("jobs"))


# =====================================
# MY APPLICATIONS - STUDENT
# =====================================

@app.route("/my_applications")
def my_applications():

    if "student_id" not in session:
        return redirect(url_for("login"))

    conn = get_db_connection()

    applications = conn.execute("""
        SELECT
            applications.id,
            opportunities.title,
            opportunities.company,
            opportunities.opportunity_type,
            applications.status,
            applications.applied_at

        FROM applications

        JOIN opportunities
        ON applications.opportunity_id = opportunities.id

        WHERE applications.student_id = ?

        ORDER BY applications.id DESC

    """, (session["student_id"],)).fetchall()

    conn.close()

    return render_template(
        "my_applications.html",
        applications=applications
    )


# =====================================
# ADMIN LOGIN
# =====================================

@app.route("/admin_login", methods=["GET", "POST"])
def admin_login():

    if request.method == "POST":

        email = request.form["email"]
        password = request.form["password"]

        conn = get_db_connection()

        admin = conn.execute("""
            SELECT *
            FROM admins
            WHERE email = ?
        """, (email,)).fetchone()

        conn.close()

        if admin and check_password_hash(
            admin["password"], password
        ):

            session.clear()

            session["admin_id"] = admin["id"]
            session["admin_name"] = admin["name"]

            return redirect(url_for("admin_dashboard"))

        flash("Invalid admin email or password.")

    return render_template("admin_login.html")


# =====================================
# ADMIN DASHBOARD
# =====================================

@app.route("/admin_dashboard")
def admin_dashboard():

    if "admin_id" not in session:
        return redirect(url_for("admin_login"))

    conn = get_db_connection()

    total_students = conn.execute("""
        SELECT COUNT(*) FROM students
    """).fetchone()[0]

    total_opportunities = conn.execute("""
        SELECT COUNT(*) FROM opportunities
    """).fetchone()[0]

    total_applications = conn.execute("""
        SELECT COUNT(*) FROM applications
    """).fetchone()[0]

    conn.close()

    return render_template(
        "admin_dashboard.html",
        total_students=total_students,
        total_opportunities=total_opportunities,
        total_applications=total_applications
    )


# =====================================
# ADD OPPORTUNITY
# =====================================

@app.route("/add_opportunity", methods=["GET", "POST"])
def add_opportunity():

    if "admin_id" not in session:
        return redirect(url_for("admin_login"))

    if request.method == "POST":

        title = request.form["title"]
        company = request.form["company"]
        description = request.form["description"]
        opportunity_type = request.form["opportunity_type"]
        location = request.form["location"]
        eligibility = request.form["eligibility"]
        last_date = request.form["last_date"]

        conn = get_db_connection()

        conn.execute("""
            INSERT INTO opportunities
            (
                title,
                company,
                description,
                opportunity_type,
                location,
                eligibility,
                last_date
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            title,
            company,
            description,
            opportunity_type,
            location,
            eligibility,
            last_date
        ))

        conn.commit()
        conn.close()

        flash("Opportunity published successfully!")

        return redirect(url_for("admin_dashboard"))

    return render_template("add_opportunity.html")


# =====================================
# MANAGE OPPORTUNITIES
# =====================================

@app.route("/manage_opportunities")
def manage_opportunities():

    if "admin_id" not in session:
        return redirect(url_for("admin_login"))

    conn = get_db_connection()

    opportunities = conn.execute("""
        SELECT *
        FROM opportunities
        ORDER BY id DESC
    """).fetchall()

    conn.close()

    return render_template(
        "manage_opportunities.html",
        opportunities=opportunities
    )


# =====================================
# DELETE OPPORTUNITY
# =====================================

@app.route(
    "/delete_opportunity/<int:opportunity_id>",
    methods=["POST"]
)
def delete_opportunity(opportunity_id):

    if "admin_id" not in session:
        return redirect(url_for("admin_login"))

    conn = get_db_connection()

    opportunity = conn.execute("""
        SELECT id
        FROM opportunities
        WHERE id = ?
    """, (opportunity_id,)).fetchone()

    if not opportunity:
        conn.close()
        flash("Opportunity not found.")
        return redirect(url_for("manage_opportunities"))

    conn.execute("""
        DELETE FROM applications
        WHERE opportunity_id = ?
    """, (opportunity_id,))

    conn.execute("""
        DELETE FROM opportunities
        WHERE id = ?
    """, (opportunity_id,))

    conn.commit()
    conn.close()

    flash("Opportunity deleted successfully!")

    return redirect(url_for("manage_opportunities"))


# =====================================
# EDIT OPPORTUNITY
# =====================================

@app.route(
    "/edit_opportunity/<int:opportunity_id>",
    methods=["GET", "POST"]
)
def edit_opportunity(opportunity_id):

    if "admin_id" not in session:
        return redirect(url_for("admin_login"))

    conn = get_db_connection()

    opportunity = conn.execute("""
        SELECT *
        FROM opportunities
        WHERE id = ?
    """, (opportunity_id,)).fetchone()

    if not opportunity:
        conn.close()
        flash("Opportunity not found.")
        return redirect(url_for("manage_opportunities"))

    if request.method == "POST":

        title = request.form["title"]
        company = request.form["company"]
        description = request.form["description"]
        opportunity_type = request.form["opportunity_type"]
        location = request.form["location"]
        eligibility = request.form["eligibility"]
        last_date = request.form["last_date"]

        conn.execute("""
            UPDATE opportunities

            SET title = ?,
                company = ?,
                description = ?,
                opportunity_type = ?,
                location = ?,
                eligibility = ?,
                last_date = ?

            WHERE id = ?
        """, (
            title,
            company,
            description,
            opportunity_type,
            location,
            eligibility,
            last_date,
            opportunity_id
        ))

        conn.commit()
        conn.close()

        flash("Opportunity updated successfully!")

        return redirect(url_for("manage_opportunities"))

    conn.close()

    return render_template(
        "edit_opportunity.html",
        opportunity=opportunity
    )


# =====================================
# VIEW APPLICATIONS - ADMIN
# =====================================

@app.route("/view_applications")
def view_applications():

    if "admin_id" not in session:
        return redirect(url_for("admin_login"))

    conn = get_db_connection()

    applications = conn.execute("""
        SELECT
            applications.id,
            students.name AS student_name,
            students.email AS student_email,
            opportunities.title AS opportunity_title,
            opportunities.company,
            opportunities.opportunity_type,
            applications.status,
            applications.applied_at

        FROM applications

        JOIN students
        ON applications.student_id = students.id

        JOIN opportunities
        ON applications.opportunity_id = opportunities.id

        ORDER BY applications.id DESC

    """).fetchall()

    conn.close()

    return render_template(
        "view_applications.html",
        applications=applications
    )


# =====================================
# UPDATE APPLICATION STATUS
# =====================================

@app.route(
    "/update_application/<int:application_id>",
    methods=["POST"]
)
def update_application(application_id):

    if "admin_id" not in session:
        return redirect(url_for("admin_login"))

    status = request.form["status"]

    allowed_statuses = [
        "Applied",
        "Shortlisted",
        "Rejected"
    ]

    if status not in allowed_statuses:
        flash("Invalid application status.")
        return redirect(url_for("view_applications"))

    conn = get_db_connection()

    conn.execute("""
        UPDATE applications
        SET status = ?
        WHERE id = ?
    """, (
        status,
        application_id
    ))

    conn.commit()
    conn.close()

    flash("Application status updated successfully!")

    return redirect(url_for("view_applications"))


# =====================================
# ADMIN LOGOUT
# =====================================

@app.route("/admin_logout")
def admin_logout():

    session.clear()

    return redirect(url_for("index"))


# =====================================
# STUDENT LOGOUT
# =====================================

@app.route("/logout")
def logout():

    session.clear()

    return redirect(url_for("index"))

@app.route("/import_opportunities", methods=["POST"])
def import_opportunities():

    if "admin_id" not in session:
        flash("Please login as admin first.")
        return redirect(url_for("admin_login"))

    import json

    try:
        with open("opportunities_export.json", "r") as file:
            opportunities = json.load(file)

        conn = get_db_connection()

        for item in opportunities:
            conn.execute("""
                INSERT INTO opportunities
                (title, company, description, opportunity_type,
                 location, eligibility, last_date)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (
                item["title"],
                item["company"],
                item["description"],
                item["opportunity_type"],
                item["location"],
                item["eligibility"],
                item["last_date"]
            ))

        conn.commit()
        conn.close()

        flash("15 opportunities imported successfully!")

    except Exception as e:
        flash("Import failed: " + str(e))

    return redirect(url_for("admin_dashboard"))
# =====================================
# RUN APPLICATION
# =====================================
create_tables()

if __name__ == "__main__":
    app.run(debug=True)
