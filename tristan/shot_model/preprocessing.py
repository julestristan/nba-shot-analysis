"""Chargement → nettoyage → features → découpage par saison."""
import glob

import numpy as np
import pandas as pd

from shot_model.config import DATA_GLOB, FIRST_SEASON, HOOP_Y, TARGET, TEST_SEASON, VALID_SEASON


def load(first_season=FIRST_SEASON):
    df = pd.concat([pd.read_csv(f) for f in sorted(glob.glob(DATA_GLOB))], ignore_index=True)
    return df[df["SEASON_1"] >= first_season].reset_index(drop=True)


def fix_coordinates(df):
    """Met toutes les saisons en pieds, panier en (0, 0).

    2019-20 → 2021-22 : coordonnées à l'échelle x0.1 avec l'axe X inversé. On les repère
    grâce aux corner 3, toujours à ~23 pieds de l'axe du panier.
    """
    corner = df[df["BASIC_ZONE"].str.contains("Corner 3")]
    scaled = df["SEASON_1"].map(corner.groupby("SEASON_1")["LOC_X"].apply(lambda s: s.abs().median() < 5))

    df["X_FT"] = np.where(scaled, -10 * df["LOC_X"], df["LOC_X"])
    df["Y_FT"] = np.where(scaled, 10 * (df["LOC_Y"] - HOOP_Y["scaled"]), df["LOC_Y"] - HOOP_Y["feet"])
    return df


def clean(df):
    df = df.drop_duplicates().drop(columns=["EVENT_TYPE"])  # EVENT_TYPE = la cible en texte (fuite)
    df[TARGET] = df[TARGET].astype(int)
    return fix_coordinates(df)


def is_three(x_ft, y_ft):
    """Tir à 3 pts d'après la position : coin (|x| >= 22 ft sous 8.95 ft) ou au-delà de 23.75 ft."""
    corner = (np.abs(x_ft) >= 22) & (y_ft <= 8.95)
    return (corner | (np.hypot(x_ft, y_ft) >= 23.75)).astype(int)


def add_features(df):
    """Variables du modèle. Marche aussi pour un tir saisi dans l'appli (X_FT, Y_FT, ACTION_TYPE,
    QUARTER, SECS_LEFT_PERIOD), sans les colonnes du CSV."""
    df = df.copy()
    df["SHOT_DIST_FT"] = np.hypot(df["X_FT"], df["Y_FT"])
    df["ABS_ANGLE"] = np.degrees(np.arctan2(df["X_FT"], df["Y_FT"])).abs()  # 0° = face au panier
    if "SHOT_TYPE" in df:
        df["IS_3PT"] = (df["SHOT_TYPE"] == "3PT Field Goal").astype(int)
    else:
        df["IS_3PT"] = is_three(df["X_FT"], df["Y_FT"])
    if "SECS_LEFT_PERIOD" not in df:
        df["SECS_LEFT_PERIOD"] = df["MINS_LEFT"] * 60 + df["SECS_LEFT"]
    return df


def split(df):
    """Train : saisons < VALID_SEASON · validation : VALID_SEASON · test : TEST_SEASON."""
    return (df[df["SEASON_1"] < VALID_SEASON],
            df[df["SEASON_1"] == VALID_SEASON],
            df[df["SEASON_1"] == TEST_SEASON])


def prepare(first_season=FIRST_SEASON):
    return split(add_features(clean(load(first_season))))
