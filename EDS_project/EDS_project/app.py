"""Flask entry point.  Run:  flask --app app run   (or python app.py)"""
from dotenv import load_dotenv
load_dotenv()

from flask import Flask, abort, flash, redirect, render_template, send_from_directory, url_for
from flask_login import LoginManager, current_user, login_required, login_user, logout_user
from flask_wtf.csrf import CSRFError, CSRFProtect

from analysis.pipeline import PipelineError, load_results, run_pipeline
from config import OUTPUT_DIR, TOPIC, Config
from forms import LoginForm, RegisterForm, RunForm
from models import User, db

app = Flask(__name__)
app.config.from_object(Config)
if not app.config["SECRET_KEY"]:
    raise RuntimeError("SECRET_KEY is not set. Copy .env.example to .env and set a value (see README).")

db.init_app(app)
csrf = CSRFProtect(app)
login_manager = LoginManager(app)
login_manager.login_view = "login"
login_manager.login_message = "Please sign in to access the research dashboard."
login_manager.login_message_category = "error"

with app.app_context():
    db.create_all()          # creates an EMPTY accounts database on first run


@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))


@app.context_processor
def inject_topic():
    return {"topic": TOPIC}


# ------------------------------------------------------------ public pages
@app.route("/")
def home():
    return render_template("home.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))
    form = RegisterForm()
    if form.validate_on_submit():
        user = User(email=form.email.data.strip().lower())
        user.set_password(form.password.data)
        db.session.add(user)
        db.session.commit()
        flash("Account created! You can now sign in.", "success")
        return redirect(url_for("login"))
    return render_template("register.html", form=form)


@app.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))
    form = LoginForm()
    if form.validate_on_submit():
        user = User.query.filter_by(email=form.email.data.strip().lower()).first()
        if user and user.check_password(form.password.data):
            login_user(user)
            return redirect(url_for("dashboard"))
        flash("Invalid email or password.", "error")
    return render_template("login.html", form=form)


@app.route("/logout", methods=["POST"])          # POST + CSRF token (state-changing)
@login_required
def logout():
    logout_user()
    return redirect(url_for("signed_out"))


@app.route("/signed-out")
def signed_out():
    return render_template("logout.html")


@app.route("/about")
def about():
    return render_template("about.html")


# ------------------------------------------------------------ protected pages
@app.route("/dashboard")
@login_required
def dashboard():
    return render_template("dashboard.html", results=load_results(OUTPUT_DIR), run_form=RunForm())


@app.route("/data")
@login_required
def data_view():
    import pandas as pd
    results, preview = load_results(OUTPUT_DIR), None
    if results and TOPIC["cleaned_path"].exists():
        preview = pd.read_csv(TOPIC["cleaned_path"]).head(20).to_html(classes="table", index=False, border=0)
    return render_template("data.html", results=results, preview=preview, run_form=RunForm())


@app.route("/run", methods=["POST"])
@login_required
def run_analysis():
    form = RunForm()
    if form.validate_on_submit():
        try:
            res = run_pipeline(TOPIC, OUTPUT_DIR)
            flash(f"Analysis regenerated: {res['meta']['n_final']} observations in {res['meta']['runtime_s']} s.", "success")
        except PipelineError as exc:
            flash(f"Analysis could not run: {exc}", "error")
        except Exception:                            # unexpected: log it, show a friendly message
            app.logger.exception("Unexpected pipeline failure")
            flash("Unexpected error while processing data. See server log for details.", "error")
    return redirect(url_for("dashboard"))


@app.route("/outputs/<path:filename>")
@login_required                                      # graphs, animations, tables are NOT public
def protected_output(filename):
    if not (OUTPUT_DIR / filename).is_file():
        abort(404)
    return send_from_directory(OUTPUT_DIR, filename)


# ------------------------------------------------------------ error pages
@app.errorhandler(CSRFError)
def csrf_error(e):
    flash("Your session or form expired. Please try again.", "error")
    return redirect(url_for("login"))


@app.errorhandler(404)
def not_found(e):
    return render_template("error.html", code=404, msg="Page not found."), 404


@app.errorhandler(500)
def server_error(e):
    return render_template("error.html", code=500, msg="Something went wrong on our side."), 500


if __name__ == "__main__":
    app.run(debug=False)
