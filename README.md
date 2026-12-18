# Smart Parking System

An academic Flask and SQLite web app for managing parking spots. Visitors can sign up and sign in to view spot names. Administrators can add and remove spots and view their coordinates. This version has no map, live sensors, or reservation checkout.

## Run on Windows

Open PowerShell in this folder:

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m flask --app app create-admin
.\.venv\Scripts\python.exe app.py
```

Open http://127.0.0.1:5000/. The administrator command prompts for a password; the username is `admin` by default and can be changed with `--username`. The database is created on first run. For persistent sessions across restarts set `PARKING_SECRET_KEY` locally. Never commit that key or the database.

This is a local academic demo, not a production deployment.
