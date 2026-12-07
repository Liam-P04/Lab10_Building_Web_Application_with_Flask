# Engineering Data Analytics Web Application
**Topic ID:** GRD-04 — Peak Shaving Discharge
**Course:** Computer Programming 1, TUP Manila

## Dataset
- Name/URL/License: PV-Battery EMS Operational Dataset, https://data.mendeley.com/datasets/p4bvdjrgzr/1, CC BY 4.0.
- Variables: timestamp, photovoltaic power, load, battery power, grid exchange, battery energy, and battery state of charge.
- Unique filter: retain charging/discharging battery observations (`P_BAT >= 0.05 kW` or `P_BAT <= -0.05 kW`) with SOC from 10% to 90%.

## Retained from Laboratory Activity 10
Flask structure, `models.py`, `forms.py`, Flask-Login, Flask-WTF, SQLite accounts, base template.

## New features
Animated Sign In / Sign Up / Sign Out, protected dashboard, 8-stage pipeline (`analysis/`), 4 static graphs,
2 playable Plotly animations, protected output routes, "Run Analysis" button.

## Setup
```bash
python -m venv venv
venv\Scripts\activate            # Windows   (Mac/Linux: source venv/bin/activate)
pip install -r requirements.txt
copy .env.example .env           # then open .env and set SECRET_KEY (never commit .env)
```
The empty account database (`instance/users.db`) is created automatically on first launch.

## Run
```bash
flask --app app run
```
Open http://127.0.0.1:5000 → **Sign Up** → **Sign In** → Dashboard → **Run Analysis / Refresh Results**.
Alternatively regenerate outputs without the web app: `python main.py`.

## Outputs
`outputs/static/` (PNG graphs), `outputs/animations/` (self-contained HTML), `outputs/tables/` (JSON/CSV), `data/cleaned_data.csv`.
Served only through login-protected routes. Play/Pause buttons are inside each animation.

## Known limitations
The dataset contains one day of one-minute operational records. Battery power is signed
(positive = discharging, negative = charging). The analysis describes observed associations
and does not prove that battery operation caused a peak-shaving effect. A validated
peak-shaving baseline and longer chronological data would be needed for control claims.
