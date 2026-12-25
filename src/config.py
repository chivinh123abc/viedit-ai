"""Project configuration and constants for the OULAD Early-Warning ML project."""

import os
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"
DATA_RAW_DIR = DATA_DIR / "raw" / "oulad"
OUTPUT_ROOT = Path(os.environ.get("OULAD_OUTPUT_ROOT", ROOT_DIR)).resolve()
DATA_PROCESSED_DIR = OUTPUT_ROOT / "data" / "processed"
ARTIFACTS_DIR = OUTPUT_ROOT / "artifacts"
DEMO_DIR = OUTPUT_ROOT / "web" / "public" / "data"
REPORTS_DIR = OUTPUT_ROOT / "reports"
FIGURES_DIR = REPORTS_DIR / "figures"
TABLES_DIR = REPORTS_DIR / "tables"

OULAD_URLS = (
    "https://analyse.kmi.open.ac.uk/open_dataset/download",
    "https://archive.ics.uci.edu/static/public/349/open+university+learning+analytics+dataset.zip",
)

EXPECTED_OULAD_FILES = (
    "courses.csv",
    "assessments.csv",
    "vle.csv",
    "studentInfo.csv",
    "studentRegistration.csv",
    "studentAssessment.csv",
    "studentVle.csv",
)

KEY_COLS = ("code_module", "code_presentation", "id_student")

# Early-warning cutoff horizons in weeks (7 days per week, from Day 0 = module start).
HORIZON_WEEKS = (4, 8, 12, 16)

# Temporal cohort split: train on 2013 presentations, evaluate on 2014 presentations.
TRAIN_PRESENTATIONS = ("2013B", "2013J")
TEST_PRESENTATIONS = ("2014B", "2014J")

AT_RISK_RESULTS = ("Fail", "Withdrawn")
SUCCESS_RESULTS = ("Pass", "Distinction")

SENSITIVE_ATTRIBUTES = (
    "imd_band",
    "highest_education",
    "age_band",
    "gender",
    "disability",
    "region",
)

# Advisor intervention capacity budgets (top fraction of active students flagged).
CAPACITY_BUDGETS = (0.10, 0.15, 0.20, 0.25, 0.30)

RANDOM_SEED = 42


def ensure_directories() -> None:
    """Create standard output directories if they do not exist."""
    for path in (DATA_RAW_DIR, DATA_PROCESSED_DIR, ARTIFACTS_DIR, FIGURES_DIR, TABLES_DIR):
        path.mkdir(parents=True, exist_ok=True)
