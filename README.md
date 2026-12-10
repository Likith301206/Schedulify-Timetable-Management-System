# Schedulify – Timetable Generation and Management System

A locally runnable Flask + SQLite timetable management application.

## Features
- Admin authentication with hashed passwords
- Department, class, faculty, subject, classroom and time-slot management
- Faculty unavailability management
- Constraint-aware automatic timetable generation
- Faculty, room and section collision prevention during generation
- Timetable display and conflict check
- PDF and Excel export
- Demo seed data and Windows launcher

## Run on Windows
1. Extract `Schedulify.zip`.
2. Open the extracted `Schedulify` folder in VS Code.
3. Double-click `run.bat`, or run it from the terminal.
4. Open http://127.0.0.1:5000
5. Sign in with `admin` / `admin123`.

Python 3.10+ is recommended. Internet is required on first install to download Python packages and Bootstrap assets.

## Manual setup
```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python app.py
```

## Important notes
- The generator uses a constraint-aware greedy/backtracking-style placement strategy and refuses to save a partial timetable when it cannot place all requested sessions.
- For a production deployment, change `SECRET_KEY` and the demo password.
- Configure realistic faculty workloads, room types, capacities and availability before generating.
- Lab sessions are represented as individual periods; consecutive lab-block scheduling is a future enhancement.


## Update note
This build fixes the management-page rendering error caused by iterating over
the dictionary `values` method instead of the stored row values, enables
department creation, and hardens conflict-check output.
