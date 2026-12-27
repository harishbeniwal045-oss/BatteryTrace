import sqlite3
from flask import Flask, flash, redirect, render_template, request, url_for
from database import get_connection, init_db

app = Flask(__name__)
app.secret_key = "batterytrace-local-key"
VALID_STATUSES = ("Active", "In Repair", "Reused", "Recycled")

@app.route("/")
def index():
    with get_connection() as conn:
        stats = conn.execute("""
            SELECT COUNT(*) AS total,
                   SUM(CASE WHEN status='Active' THEN 1 ELSE 0 END) AS active,
                   SUM(CASE WHEN status='Reused' THEN 1 ELSE 0 END) AS reused,
                   SUM(CASE WHEN status='Recycled' THEN 1 ELSE 0 END) AS recycled,
                   ROUND(AVG(soh), 1) AS avg_soh
            FROM batteries
        """).fetchone()
        batteries = conn.execute("SELECT * FROM batteries ORDER BY created_at DESC").fetchall()
        events = conn.execute("SELECT * FROM lifecycle_events ORDER BY id DESC LIMIT 6").fetchall()
    return render_template("index.html", stats=stats, batteries=batteries, events=events)

@app.route("/search")
def search():
    q = request.args.get("q", "").strip().upper()
    if not q:
        return redirect(url_for("index"))
    with get_connection() as conn:
        exact = conn.execute("SELECT battery_id FROM batteries WHERE UPPER(battery_id)=?", (q,)).fetchone()
        if exact:
            return redirect(url_for("details", battery_id=exact["battery_id"]))
        batteries = conn.execute("SELECT * FROM batteries WHERE UPPER(battery_id) LIKE ?", (f"%{q}%",)).fetchall()
        stats = conn.execute("""
            SELECT COUNT(*) AS total,
                   SUM(CASE WHEN status='Active' THEN 1 ELSE 0 END) AS active,
                   SUM(CASE WHEN status='Reused' THEN 1 ELSE 0 END) AS reused,
                   SUM(CASE WHEN status='Recycled' THEN 1 ELSE 0 END) AS recycled,
                   ROUND(AVG(soh), 1) AS avg_soh
            FROM batteries
        """).fetchone()
        events = conn.execute("SELECT * FROM lifecycle_events ORDER BY id DESC LIMIT 6").fetchall()
    return render_template("index.html", stats=stats, batteries=batteries, events=events, search_query=q)

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        bid = request.form["battery_id"].strip().upper()
        try:
            with get_connection() as conn:
                conn.execute(
                    "INSERT INTO batteries (battery_id, model, manufacturer, capacity_kwh, soh, cycles, status, location, manufacture_date) VALUES (?, ?, ?, ?, ?, ?, 'Active', ?, ?)",
                    (bid, request.form["model"], request.form["manufacturer"], float(request.form["capacity_kwh"]),
                     float(request.form["soh"]), int(request.form.get("cycles") or 0), request.form["location"], request.form["manufacture_date"])
                )
                conn.execute(
                    "INSERT INTO lifecycle_events (battery_id, event_type, new_status, location, notes) VALUES (?, 'Registered', 'Active', ?, ?)",
                    (bid, request.form["location"], request.form.get("notes") or "Initial registration")
                )
                conn.execute(
                    "INSERT INTO health_logs (battery_id, soh, cycles, notes) VALUES (?, ?, ?, 'Initial health record')",
                    (bid, float(request.form["soh"]), int(request.form.get("cycles") or 0))
                )
            flash(f"Registered {bid}.", "success")
            return redirect(url_for("details", battery_id=bid))
        except sqlite3.IntegrityError:
            flash(f"Battery ID '{bid}' already exists.", "error")
    return render_template("register.html")

@app.route("/battery/<battery_id>")
def details(battery_id):
    with get_connection() as conn:
        b = conn.execute("SELECT * FROM batteries WHERE battery_id=?", (battery_id,)).fetchone()
        if not b:
            flash("Battery not found.", "error")
            return redirect(url_for("index"))
        events = conn.execute("SELECT * FROM lifecycle_events WHERE battery_id=? ORDER BY id DESC", (battery_id,)).fetchall()
        health = conn.execute("SELECT * FROM health_logs WHERE battery_id=? ORDER BY id DESC", (battery_id,)).fetchall()
    return render_template("details.html", b=b, events=events, health=health, statuses=VALID_STATUSES)

@app.route("/battery/<battery_id>/event", methods=["POST"])
def add_event(battery_id):
    with get_connection() as conn:
        conn.execute("UPDATE batteries SET status=?, location=? WHERE battery_id=?",
                     (request.form["new_status"], request.form["location"], battery_id))
        conn.execute("INSERT INTO lifecycle_events (battery_id, event_type, new_status, location, notes) VALUES (?, ?, ?, ?, ?)",
                     (battery_id, request.form["event_type"], request.form["new_status"], request.form["location"], request.form.get("notes", "")))
    flash("Lifecycle event saved.", "success")
    return redirect(url_for("details", battery_id=battery_id))

@app.route("/battery/<battery_id>/health", methods=["POST"])
def add_health(battery_id):
    soh = float(request.form["soh"])
    cycles = int(request.form["cycles"])
    with get_connection() as conn:
        conn.execute("UPDATE batteries SET soh=?, cycles=? WHERE battery_id=?", (soh, cycles, battery_id))
        conn.execute("INSERT INTO health_logs (battery_id, soh, cycles, notes) VALUES (?, ?, ?, ?)",
                     (battery_id, soh, cycles, request.form.get("notes", "")))
    flash("Health updated.", "success")
    return redirect(url_for("details", battery_id=battery_id))

@app.route("/recycling", methods=["GET", "POST"])
def recycling():
    if request.method == "POST":
        bid = request.form["battery_id"]
        action = request.form["action"]
        loc = request.form.get("location", "Recycling Facility")
        with get_connection() as conn:
            conn.execute("UPDATE batteries SET status=?, location=? WHERE battery_id=?", (action, loc, bid))
            conn.execute("INSERT INTO lifecycle_events (battery_id, event_type, new_status, location, notes) VALUES (?, ?, ?, ?, ?)",
                         (bid, "Repurposed" if action == "Reused" else "Recycled", action, loc, f"Marked as {action}"))
        flash(f"{bid} marked as {action}.", "success")
        return redirect(url_for("recycling"))
    with get_connection() as conn:
        batteries = conn.execute("SELECT * FROM batteries ORDER BY soh ASC").fetchall()
    return render_template("recycling.html", batteries=batteries)

if __name__ == "__main__":
    init_db()
    app.run(debug=True)
