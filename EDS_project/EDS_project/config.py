"""Project configuration. EDIT the TOPIC dict to match YOUR approved Topic ID."""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
OUTPUT_DIR = BASE_DIR / "outputs"
(BASE_DIR / "instance").mkdir(exist_ok=True)


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY")          # kept OUTSIDE source code (.env)
    SQLALCHEMY_DATABASE_URI = "sqlite:///" + str(BASE_DIR / "instance" / "users.db")
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"


# ---------------------------------------------------------------------------
# TOPIC CONFIG  (example = AIM-01 using the AI4I 2020 dataset)
# Change these values to your own Topic ID / dataset / unique filter.
# ---------------------------------------------------------------------------
TOPIC = {
    "topic_id": "GRD-04",
    "title": "Battery Discharge and Load Behavior in a Grid-Connected PV EMS",
    "problem": ("Grid-connected PV systems can use battery discharge to support load demand "
                "and reduce grid import. This project examines measured one-minute load, "
                "battery power, grid exchange, and battery state of charge."),
    "purpose": ("A protected web dashboard that regenerates statistics, static graphs "
                "and animations from the approved dataset."),
    "dataset_name": "PV-Battery EMS Operational Dataset",
    "dataset_url": "https://data.mendeley.com/datasets/p4bvdjrgzr/1",
    "license": "CC BY 4.0",
    "synthetic": False,
    "dataset_path": DATA_DIR / "pv_battery_ems.csv",
    "cleaned_path": DATA_DIR / "cleaned_data.csv",

    # columns
    "numeric_cols": ["LOAD", "P_BAT", "P_GRID", "SOC_REAL"],
    "x_col": "P_BAT",
    "y_col": "LOAD",
    "group_col": "Battery mode",
    "groups": ["Discharging", "Charging"],
    "order_col": "TIME",
    "time_col": "TIME",
    "units": {"LOAD": "kW", "P_BAT": "kW", "P_GRID": "kW", "SOC_REAL": "%"},

    # UNIQUE FILTER  (applied in order; every step is logged)
    # ops: "in", "==", ">=", "<=", "between"
    "filters": [
        {"column": "Battery mode", "op": "in", "value": ["Discharging", "Charging"]},
        {"column": "SOC_REAL", "op": "between", "value": [10, 90]},
    ],

    # physically valid ranges -> values outside are FLAGGED and excluded
    "valid_ranges": {
        "LOAD": [0, 100],
        "P_BAT": [-100, 100],
        "P_GRID": [-100, 100],
        "SOC_REAL": [0, 100],
    },
    "ddof": 1,   # 1 = sample statistics, 0 = full population
}
