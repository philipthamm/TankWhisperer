import secrets
from datetime import timedelta

from flask import Flask, redirect, render_template, request, session, url_for
from werkzeug.exceptions import HTTPException

from . import __version__
from .api import api
from .auth import LoginLimiter, admin, allowed_read, allowed_settings, csrf, error


def create_app(
    monitor,
    credentials,
    chip="/dev/gpiochip0",
    secure=False,
    *,
    passwordless_settings_hosts=(),
):
    app = Flask(__name__)
    app.config.update(
        SECRET_KEY=credentials["session_secret"],
        PASSWORD_HASH=credentials["password_hash"],
        READ_TOKEN=credentials["read_token"],
        GPIO_CHIP=chip,
        PASSWORDLESS_SETTINGS=bool(passwordless_settings_hosts),
        TRUSTED_HOSTS=passwordless_settings_hosts or None,
        MAX_CONTENT_LENGTH=32768,
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Strict",
        SESSION_COOKIE_SECURE=secure,
        PERMANENT_SESSION_LIFETIME=timedelta(hours=12),
        SESSION_REFRESH_EACH_REQUEST=False,
    )
    app.extensions.update(monitor=monitor, demo=monitor.demo)
    limiter = LoginLimiter()
    app.register_blueprint(api)

    @app.before_request
    def demo_session():
        if monitor.demo and not admin() and request.endpoint != "static":
            session["admin"] = True

    @app.after_request
    def headers(response):
        if request.endpoint != "static":
            response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"
        )
        return response

    @app.errorhandler(HTTPException)
    def http_error(exc):
        if request.path.startswith("/api/"):
            return error(exc.code, "http_error", exc.name)
        return exc

    @app.context_processor
    def globals_for_pages():
        if "csrf" not in session:
            session["csrf"] = secrets.token_urlsafe(24)
        return {
            "csrf": session["csrf"],
            "is_admin": admin(),
            "can_edit_settings": allowed_settings(),
            "demo": monitor.demo,
            "version": __version__,
        }

    @app.route("/login", methods=["GET", "POST"])
    def login():
        if request.method == "GET":
            return render_template("login.html", page="Sign in")
        if not csrf():
            return render_template(
                "login.html", page="Sign in", message="Reload the sign-in form."
            ), 403
        result = limiter.check(request.form.get("password", ""))
        if result is None:
            return render_template(
                "login.html", page="Sign in", message="Wait a minute and try again."
            ), 429
        if not result:
            return render_template(
                "login.html", page="Sign in", message="Incorrect password."
            ), 401
        session.clear()
        session.permanent = True
        session["admin"] = True
        return redirect(url_for("dashboard"), code=303)

    @app.post("/logout")
    def logout():
        if not csrf():
            return error(403, "csrf", "The form token is missing or invalid.")
        session.clear()
        return redirect(url_for("login"), code=303)

    @app.get("/")
    def dashboard():
        if not allowed_read():
            return redirect(url_for("login"))
        return render_template("dashboard.html", page="Dashboard")

    @app.get("/history")
    def history_page():
        if not allowed_read():
            return redirect(url_for("login"))
        return render_template("history.html", page="History")

    @app.get("/settings")
    def settings():
        if not allowed_settings():
            return redirect(url_for("login"))
        return render_template("settings.html", page="Settings")

    @app.get("/live")
    def live():
        if not allowed_settings():
            return redirect(url_for("login"))
        return render_template("live.html", page="Live View")

    @app.get("/diagnostics")
    def diagnostics():
        if not admin():
            return redirect(url_for("login"))
        return render_template("diagnostics.html", page="Diagnostics")

    return app
