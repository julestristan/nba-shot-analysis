"""Paramètres du projet : chemins, saisons, variables."""
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parents[1]   # tristan/
REPO_DIR = PROJECT_DIR.parent                        # racine du repo (data/ partagé)
DATA_GLOB = str(REPO_DIR / "data" / "NBA_*_Shots.csv")
MODELS_DIR = PROJECT_DIR / "models"
MODEL_PATH = MODELS_DIR / "shot_model.joblib"

# Saisons (SEASON_1 = année de fin, 2025 = saison 2024-25)
FIRST_SEASON = 2015
VALID_SEASON = 2024   # comparaison des modèles
TEST_SEASON = 2025    # évaluation finale, une seule fois

TARGET = "SHOT_MADE"
CAT_FEATURES = ["ACTION_TYPE"]
NUM_FEATURES = ["X_FT", "Y_FT", "SHOT_DIST_FT", "ABS_ANGLE", "IS_3PT", "QUARTER", "SECS_LEFT_PERIOD"]
FEATURES = CAT_FEATURES + NUM_FEATURES

# Position Y du panier dans chaque système de coordonnées (cf. archive/preprocessing_complet.ipynb §3)
HOOP_Y = {"feet": 5.819, "scaled": 5.832}
