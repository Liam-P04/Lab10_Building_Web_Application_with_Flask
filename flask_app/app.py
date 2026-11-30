import os
from functools import wraps

from flask import Flask, flash, redirect, render_template, request, url_for
from flask_login import (
    LoginManager,
    current_user,
    login_required,
    login_user,
    logout_user,
)
from werkzeug.security import check_password_hash, generate_password_hash
from werkzeug.utils import secure_filename

from forms import LoginForm, ProfileForm, RegisterForm
from models import Student, User, db

app = Flask(__name__, instance_relative_config=True)
app.config["SECRET_KEY"] = "my-secret-key"
app.config["SQLALCHEMY_DATABASE_URI"] = (
    "sqlite:///" + os.path.join(app.instance_path, "app.db").replace("\\", "/")
)
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
app.config["UPLOAD_FOLDER"] = os.path.join(app.static_folder, "uploads")
app.config["MAX_CONTENT_LENGTH"] = 2 * 1024 * 1024

ALLOWED_EXTENSIONS = {"jpg", "jpeg", "png"}
ALLOWED_MIMETYPES = {"image/jpeg", "image/png"}

db.init_app(app)
login_manager = LoginManager(app)
login_manager.login_view = "login"


def admin_required(view):
    @wraps(view)
    def wrapped_view(*args, **kwargs):
        if current_user.role != "admin":
            flash("Permission denied: only admins can do that.")
            return redirect(url_for("students"))
        return view(*args, **kwargs)

    return wrapped_view


def allowed_file(file_storage):
    filename = file_storage.filename or ""
    if "." not in filename:
        return False
    extension = filename.rsplit(".", 1)[1].lower()
    return (
        extension in ALLOWED_EXTENSIONS
        and file_storage.mimetype in ALLOWED_MIMETYPES
    )


@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))


@app.route("/")
def home():
    return render_template("home.html")


@app.route("/about")
def about():
    return render_template("about.html")


@app.route("/contact")
def contact():
    return render_template("contact.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    form = RegisterForm()
    form_is_valid = form.validate_on_submit()
    if request.method == "POST":
        print("Form submitted!" if form_is_valid else "Validation failed.")

    if form_is_valid:
        existing_user = User.query.filter_by(email=form.email.data).first()
        if existing_user:
            flash("Email already registered.")
            return redirect(url_for("register"))

        hashed_password = generate_password_hash(form.password.data)
        user = User(
            email=form.email.data,
            password=hashed_password,
            role="viewer",
        )
        db.session.add(user)
        db.session.commit()
        flash("Registration successful!")
        return redirect(url_for("login"))
    return render_template("register.html", form=form)


@app.route("/login", methods=["GET", "POST"])
def login():
    form = LoginForm()
    if form.validate_on_submit():
        user = User.query.filter_by(email=form.email.data).first()
        if user and check_password_hash(user.password, form.password.data):
            login_user(user)
            flash(f"Logged in successfully as {user.role}.")
            return redirect(url_for("students"))
        flash("Invalid email or password.")
    return render_template("login.html", form=form)


@app.route("/logout")
@login_required
def logout():
    logout_user()
    flash("You have been logged out.")
    return redirect(url_for("home"))


@app.route("/students")
@login_required
def students():
    student_list = Student.query.order_by(Student.full_name).all()
    return render_template("students.html", students=student_list)


@app.route("/add-student", methods=["POST"])
@login_required
@admin_required
def add_student():
    name = request.form.get("name", "").strip()
    email = request.form.get("email", "").strip()
    if not name or not email:
        flash("Student name and email are required.")
        return redirect(url_for("students"))
    if Student.query.filter_by(email=email).first():
        flash("A student with that email already exists.")
        return redirect(url_for("students"))

    student = Student(full_name=name, email=email)
    db.session.add(student)
    db.session.commit()
    flash(f"Student '{name}' added.")
    return redirect(url_for("students"))


@app.route("/delete-student/<int:id>")
@login_required
@admin_required
def delete_student(id):
    student = Student.query.get_or_404(id)
    name = student.full_name
    db.session.delete(student)
    db.session.commit()
    flash(f"Student '{name}' deleted.")
    return redirect(url_for("students"))


@app.route("/profile", methods=["GET", "POST"])
@login_required
def profile():
    form = ProfileForm()
    if request.method == "GET":
        form.display_name.data = current_user.display_name or ""

    if form.validate_on_submit():
        display_name = form.display_name.data.strip()
        if not display_name:
            form.display_name.errors.append("Display name is required.")
            return render_template("profile.html", form=form, user=current_user)

        picture = form.picture.data
        if picture and picture.filename:
            if not allowed_file(picture):
                flash("Invalid file. Only .jpg, .jpeg, and .png images are allowed.")
                return redirect(url_for("profile"))

            filename = secure_filename(f"{current_user.id}_{picture.filename}")
            if not filename or filename == f"{current_user.id}_":
                flash("Invalid profile picture filename.")
                return redirect(url_for("profile"))

            os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)
            picture.save(os.path.join(app.config["UPLOAD_FOLDER"], filename))
            current_user.image_filename = filename

        current_user.display_name = display_name
        db.session.commit()
        flash("Profile updated successfully!")
        return redirect(url_for("profile"))

    return render_template("profile.html", form=form, user=current_user)


@app.errorhandler(404)
def page_not_found(error):
    return render_template("404.html"), 404


if __name__ == "__main__":
    os.makedirs(app.instance_path, exist_ok=True)
    with app.app_context():
        db.create_all()
    app.run(debug=True)