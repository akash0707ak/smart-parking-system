from flask import Flask, abort, render_template_string, request, redirect, session
import os
import secrets
import sqlite3
import click
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = os.environ.get("PARKING_SECRET_KEY") or secrets.token_hex(32)
app.config.update(SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Lax")

DB = os.environ.get("PARKING_DB", "smart_parking.db")

# --- Initialize database ---
def init_db():
    conn = sqlite3.connect(DB)
    c = conn.cursor()
    # Users table
    c.execute('''CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    username TEXT UNIQUE NOT NULL,
                    name TEXT NOT NULL,
                    password TEXT NOT NULL,
                    role TEXT NOT NULL
                )''')
    # Parking spots table
    c.execute('''CREATE TABLE IF NOT EXISTS parking_spots (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    lat REAL NOT NULL,
                    lng REAL NOT NULL
                )''')
    conn.commit()
    conn.close()

init_db()

@app.cli.command("create-admin")
@click.option("--username", default="admin", show_default=True)
@click.password_option()
def create_admin(username, password):
    """Create a local administrator; no default password is shipped."""
    if len(password) < 12:
        raise click.ClickException("Use at least 12 characters.")
    try:
        with sqlite3.connect(DB) as conn:
            conn.execute(
                "INSERT INTO users(username,name,password,role) VALUES (?,?,?,?)",
                (username, "Administrator", generate_password_hash(password), "admin"),
            )
    except sqlite3.IntegrityError:
        raise click.ClickException("That username already exists.") from None
    click.echo("Administrator created.")

@app.before_request
def protect_forms():
    if "_csrf" not in session:
        session["_csrf"] = secrets.token_urlsafe(24)
    if request.method == "POST" and not secrets.compare_digest(
        session["_csrf"], request.form.get("_csrf", "")
    ):
        abort(400, "Reload the page and try again.")


# --- Templates ---
TEMPLATE = '''
<!doctype html>
<html>
<head>
    <title>Smart Parking System</title>
    <style>
    body { font-family: Arial; background:#2980b9; display:flex; justify-content:center; padding-top:20px; }
    .box { background: rgba(255,255,255,0.95); padding:20px; border-radius:15px; width:500px; }
    input,button { padding:10px; margin:5px; border-radius:5px; border:1px solid #ccc; width:95%; }
    .parking-item { margin:5px 0; }
    </style>
</head>
<body>
<div class="box">
{% if not session.get('username') %}
<h2>Login</h2>
<form method="post" action="/login">
<input type="hidden" name="_csrf" value="{{ session['_csrf'] }}">
<input type="text" name="username" placeholder="Username" required>
<input type="password" name="password" placeholder="Password" required>
<input type="submit" value="Login">
</form>
<p style="color:red;">{{ error }}</p>

<h3>Sign Up</h3>
<form method="post" action="/signup">
<input type="hidden" name="_csrf" value="{{ session['_csrf'] }}">
<input type="text" name="full_name" placeholder="Full Name" required>
<input type="text" name="new_username" placeholder="Username" required>
<input type="password" name="new_password" placeholder="Password" required>
<input type="submit" value="Sign Up">
</form>
<p style="color:red;">{{ signup_error }}</p>
<p style="color:green;">{{ signup_success }}</p>

{% else %}
<h2>Welcome, {{ session['name'] }} ({{ session['role'] }})</h2>
<form method="post" action="/logout"><input type="hidden" name="_csrf" value="{{ session['_csrf'] }}"><button type="submit">Logout</button></form>

{% if session['role']=='admin' %}
<h3>Manage Parking Spots</h3>
<form method="post" action="/add_parking">
<input type="hidden" name="_csrf" value="{{ session['_csrf'] }}">
<input type="text" name="parking_name" placeholder="Name" required>
<input type="text" name="lat" placeholder="Latitude" required>
<input type="text" name="lng" placeholder="Longitude" required>
<input type="submit" value="Add Parking">
</form>

<h4>Existing Spots (Admin View)</h4>
{% for p in parking_spots %}
<div class="parking-item">
{{ p['name'] }} ({{ p['lat'] }}, {{ p['lng'] }})
<form style="display:inline;" method="post" action="/remove_parking">
<input type="hidden" name="_csrf" value="{{ session['_csrf'] }}">
<input type="hidden" name="remove_id" value="{{ p['id'] }}">
<button type="submit">Remove</button>
</form>
</div>
{% endfor %}
{% endif %}

<h3>Available Parking Spots</h3>
<ul>
{% for p in parking_spots %}
<li>{{ p['name'] }}</li>
{% endfor %}
</ul>

{% endif %}
</div>
</body>
</html>
'''

# --- Routes ---
@app.route("/", methods=["GET"])
def home():
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    c = conn.cursor()
    c.execute("SELECT * FROM parking_spots")
    spots = c.fetchall()
    conn.close()
    return render_template_string(TEMPLATE, parking_spots=spots, error="", signup_error="", signup_success="")

@app.route("/signup", methods=["POST"])
def signup():
    full_name = request.form['full_name'].strip()
    username = request.form['new_username'].strip()
    password = request.form['new_password']

    conn = sqlite3.connect(DB)
    c = conn.cursor()
    c.execute("SELECT * FROM users WHERE username=?", (username,))
    if c.fetchone():
        conn.close()
        return render_template_string(TEMPLATE, parking_spots=[], signup_error="Username already exists!", signup_success="", error="")
    hashed = generate_password_hash(password)
    c.execute("INSERT INTO users(username,name,password,role) VALUES (?,?,?,?)", (username, full_name, hashed, 'user'))
    conn.commit()
    conn.close()
    return render_template_string(TEMPLATE, parking_spots=[], signup_error="", signup_success="User created! You can login now.", error="")

@app.route("/login", methods=["POST"])
def login():
    username = request.form['username'].strip()
    password = request.form['password']
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    c = conn.cursor()
    c.execute("SELECT * FROM users WHERE username=?", (username,))
    user = c.fetchone()
    conn.close()
    if user and check_password_hash(user['password'], password):
        session['username'] = user['username']
        session['name'] = user['name']
        session['role'] = user['role']
        return redirect("/")
    else:
        return render_template_string(TEMPLATE, parking_spots=[], error="Invalid username or password", signup_error="", signup_success="")

@app.route("/logout", methods=["POST"])
def logout():
    session.clear()
    return redirect("/")

@app.route("/add_parking", methods=["POST"])
def add_parking():
    if session.get('role') != 'admin':
        return redirect("/")
    name = request.form['parking_name']
    try:
        lat = float(request.form['lat'])
        lng = float(request.form['lng'])
    except (ValueError, KeyError):
        abort(400, "Enter valid latitude and longitude.")
    if not name.strip() or not (-90 <= lat <= 90 and -180 <= lng <= 180):
        abort(400, "Enter a name and valid coordinates.")
    conn = sqlite3.connect(DB)
    c = conn.cursor()
    c.execute("INSERT INTO parking_spots(name,lat,lng) VALUES (?,?,?)", (name, lat, lng))
    conn.commit()
    conn.close()
    return redirect("/")

@app.route("/remove_parking", methods=["POST"])
def remove_parking():
    if session.get('role') != 'admin':
        return redirect("/")
    remove_id = int(request.form['remove_id'])
    conn = sqlite3.connect(DB)
    c = conn.cursor()
    c.execute("DELETE FROM parking_spots WHERE id=?", (remove_id,))
    conn.commit()
    conn.close()
    return redirect("/")

if __name__ == "__main__":
    app.run(host="127.0.0.1", debug=False)
