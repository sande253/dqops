from __future__ import annotations

from flask import Blueprint, render_template

ui_bp = Blueprint("ui", __name__)


@ui_bp.get("/")
def index():
    return render_template("index.html")


@ui_bp.get("/checks")
def checks_page():
    return render_template("checks.html")


@ui_bp.get("/results")
def results_page():
    return render_template("results.html")


@ui_bp.get("/incidents")
def incidents_page():
    return render_template("incidents.html")


@ui_bp.get("/dashboard")
def dashboard_page():
    return render_template("dashboard.html")


@ui_bp.get("/connections-mgmt")
def connections_mgmt_page():
    return render_template("connections.html")


@ui_bp.get("/schedules-mgmt")
def schedules_mgmt_page():
    return render_template("schedules_mgmt.html")


@ui_bp.get("/definitions")
def definitions_page():
    return render_template("definitions.html")


@ui_bp.get("/stats")
def stats_page():
    return render_template("stats.html")


@ui_bp.get("/metadata")
def metadata_page():
    return render_template("metadata.html")
