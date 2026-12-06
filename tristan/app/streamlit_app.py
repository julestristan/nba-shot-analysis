"""Application Streamlit : xFG, la probabilité de réussite d'un tir NBA.

Depuis le dossier tristan/ :  streamlit run app/streamlit_app.py
(Le modèle doit avoir été entraîné avant : python -m shot_model.train)
"""
import json
import sys
from pathlib import Path

import joblib
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import shap
import streamlit as st
from matplotlib.patches import Arc, Circle, Rectangle

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from shot_model.config import FEATURES, MODEL_PATH, MODELS_DIR  # noqa: E402
from shot_model.preprocessing import add_features  # noqa: E402

FIG_DIR = MODELS_DIR.parent / "output" / "modelisation"

st.set_page_config(page_title="NBA xFG", page_icon="🏀", layout="wide")


@st.cache_resource
def load_model():
    bundle = joblib.load(MODEL_PATH)
    return bundle, shap.TreeExplainer(bundle["model"]["clf"])


@st.cache_data
def load_results():
    results = json.loads((MODELS_DIR / "results.json").read_text())
    read = lambda name: pd.read_csv(MODELS_DIR / name, index_col=0) if (MODELS_DIR / name).exists() else None
    return results, read("shap_importance.csv"), read("tough_shot_makers.csv")


def draw_court(ax):
    """Demi-terrain en pieds, panier en (0, 0)."""
    lines = [Circle((0, 0), 0.75, fill=False), Rectangle((-3, -1.25), 6, 0, fill=False),
             Rectangle((-8, -5.25), 16, 19, fill=False), Arc((0, 13.75), 12, 12, theta1=0, theta2=180),
             Arc((0, 0), 8, 8, theta1=0, theta2=180), Rectangle((-22, -5.25), 0, 14.2, fill=False),
             Rectangle((22, -5.25), 0, 14.2, fill=False), Arc((0, 0), 47.5, 47.5, theta1=22, theta2=158),
             Rectangle((-25, -5.25), 50, 47, fill=False)]
    for patch in lines:
        patch.set_color("#555555")
        ax.add_patch(patch)
    ax.set_xlim(-25.5, 25.5)
    ax.set_ylim(-6, 41)
    ax.set_aspect("equal")
    ax.axis("off")


if not MODEL_PATH.exists():
    st.error("Modèle introuvable : lancez d'abord `python -m shot_model.train`.")
    st.stop()

bundle, explainer = load_model()
model = bundle["model"]
results, shap_importance, tough = load_results()

st.title("🏀 NBA xFG — quelle est la probabilité qu'un tir rentre ?")
tab_projet, tab_predict, tab_perf, tab_shap, tab_players = st.tabs(
    ["Projet", "Prédire un tir", "Performances", "Interprétation", "Tough Shot Makers"])

with tab_projet:
    st.markdown(f"""
Le modèle prédit la **probabilité de réussite d'un tir (xFG)** à partir de sa position, du type de tir
et du moment du match, **sans savoir qui tire**.

* Données : tirs NBA de saison régulière, saisons **{bundle['first_season'] - 1}-{str(bundle['first_season'])[2:]} → 2024-25**
* Modèle : gradient boosting (`HistGradientBoostingClassifier`), hyperparamètres optimisés
* Test final sur la saison **2024-25**, jamais vue pendant l'entraînement
""")
    c1, c2, c3 = st.columns(3)
    c1.metric("AUC (test)", f"{results['test']['AUC']:.3f}")
    c2.metric("Log-loss (test)", f"{results['test']['log_loss']:.3f}")
    c3.metric("Brier (test)", f"{results['test']['brier']:.3f}")
    st.caption("Limite : les données ne contiennent ni la distance du défenseur ni le shot clock.")

with tab_predict:
    left, right = st.columns([1, 1])
    with left:
        x = st.slider("Position latérale (pieds, 0 = axe du panier)", -25.0, 25.0, 0.0, 0.5)
        y = st.slider("Distance le long du terrain (pieds depuis le panier)", -5.0, 40.0, 15.0, 0.5)
        actions = bundle["action_types"]
        action = st.selectbox("Type de tir", actions, index=actions.index("Jump Shot"))
        quarter = st.selectbox("Quart-temps", [1, 2, 3, 4, 5], index=3, format_func=lambda q: "Prolongation" if q == 5 else f"QT {q}")
        secs = st.slider("Secondes restantes dans la période", 0, 720 if quarter <= 4 else 300, 120)

    shot = add_features(pd.DataFrame([{"X_FT": x, "Y_FT": y, "ACTION_TYPE": action,
                                       "QUARTER": quarter, "SECS_LEFT_PERIOD": secs}]))
    p = model.predict_proba(shot[FEATURES])[0, 1]
    value = 3 if shot["IS_3PT"].iloc[0] else 2

    with right:
        c1, c2, c3 = st.columns(3)
        c1.metric("Probabilité de réussite", f"{p:.0%}")
        c2.metric("Valeur du tir", f"{value} pts")
        c3.metric("Points attendus", f"{p * value:.2f}")
        fig, ax = plt.subplots(figsize=(5, 4.6))
        draw_court(ax)
        ax.scatter([x], [y], s=180, color=plt.cm.RdYlGn(p), edgecolor="black", zorder=3)
        st.pyplot(fig)

    st.subheader("Pourquoi cette probabilité ?")
    Xt = pd.DataFrame(model["prep"].transform(shot[FEATURES]), columns=model["prep"].get_feature_names_out())
    contrib = pd.Series(explainer(Xt).values[0], index=Xt.columns).sort_values()
    fig, ax = plt.subplots(figsize=(8, 3.2))
    ax.barh(contrib.index, contrib.values, color=np.where(contrib > 0, "#2e8b57", "#c0392b"))
    ax.axvline(0, color="grey", lw=0.8)
    ax.set_xlabel("Contribution SHAP (log-odds) : vert = augmente la probabilité, rouge = la diminue")
    st.pyplot(fig)

with tab_perf:
    st.subheader("Comparaison des modèles (validation 2023-24)")
    st.dataframe(pd.DataFrame(results["comparison_valid"]).T.round(4), use_container_width=True)
    st.subheader("Choix de la fenêtre de saisons")
    st.dataframe(pd.DataFrame(results["windows"]).T.rename_axis("à partir de").round(4), use_container_width=True)
    st.subheader("Test final (2024-25)")
    st.json({k: round(v, 4) for k, v in results["test"].items()})
    if (FIG_DIR / "test_calibration.png").exists():
        st.image(str(FIG_DIR / "test_calibration.png"))

with tab_shap:
    if shap_importance is not None:
        st.subheader("Importance moyenne des variables (|SHAP|)")
        st.bar_chart(shap_importance["mean_abs_shap"])
    for name in ["shap_beeswarm.png", "shap_distance_temps.png"]:
        if (FIG_DIR / name).exists():
            st.image(str(FIG_DIR / name))
    if shap_importance is None:
        st.info("Exécutez notebooks/modelisation.ipynb pour générer les explications globales.")

with tab_players:
    st.markdown("Joueurs qui marquent **plus que ce que la difficulté de leurs tirs laisse prévoir** "
                "(saison 2024-25, ≥ 300 tirs).")
    if tough is not None:
        n = st.slider("Nombre de joueurs", 5, 50, 15)
        best, worst = st.columns(2)
        best.markdown("**Au-dessus de l'attendu**")
        best.dataframe(tough.head(n).round(3), use_container_width=True)
        worst.markdown("**En dessous de l'attendu**")
        worst.dataframe(tough.tail(n).iloc[::-1].round(3), use_container_width=True)
    else:
        st.info("Exécutez notebooks/modelisation.ipynb pour générer ce classement.")
