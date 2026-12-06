"""Entraînement de bout en bout : fenêtre de saisons → baselines → optimisation → test final → sauvegarde.

Depuis le dossier tristan/ :  python -m shot_model.train
"""
import json

import joblib
import numpy as np
import pandas as pd

from shot_model.config import FEATURES, MODEL_PATH, MODELS_DIR, TARGET
from shot_model.model import baselines, fit_score, make_model, scores, tune
from shot_model.preprocessing import prepare


def main():
    results = {}

    # 1. Fenêtre de saisons : le jeu a changé (révolution du 3 pts), les vieilles saisons aident-elles ?
    print("1. Choix de la fenêtre de saisons (validation 2023-24)")
    windows = {first: fit_score(make_model(), *prepare(first)[:2]) for first in [2015, 2018, 2020]}
    first = min(windows, key=lambda f: windows[f]["log_loss"])
    results["windows"] = windows
    results["first_season"] = first
    for f, s in windows.items():
        print(f"   à partir de {f} : AUC={s['AUC']:.4f}  log-loss={s['log_loss']:.4f}")
    print(f"   -> retenu : {first}")

    train, valid, test = prepare(first)

    # 2. Baselines vs modèle par défaut vs modèle optimisé, sur la validation
    print("\n2. Optimisation des hyperparamètres (recherche aléatoire, CV par saison)")
    params, tuning = tune(train)
    print("   meilleurs paramètres :", params)

    print("\n3. Comparaison sur la validation")
    p0 = np.full(len(valid), train[TARGET].mean())
    comparison = {"Constante (FG% moyen)": scores(valid[TARGET], p0)}
    for name, model in baselines().items():
        comparison[name] = fit_score(model, train, valid)
    comparison["Gradient boosting · par défaut"] = fit_score(make_model(), train, valid)
    comparison["Gradient boosting · optimisé"] = fit_score(make_model(**params), train, valid)
    results["comparison_valid"] = comparison
    print(pd.DataFrame(comparison).T.round(4).to_string())

    # 4. Modèle final : réentraîné sur train + validation, évalué UNE fois sur le test
    print("\n4. Test final (saison 2024-25)")
    final = make_model(**params)
    final.fit(pd.concat([train, valid])[FEATURES], pd.concat([train, valid])[TARGET])
    p_test = final.predict_proba(test[FEATURES])[:, 1]
    results["test"] = scores(test[TARGET], p_test)
    print("  ", {k: round(v, 4) for k, v in results["test"].items()})

    # 5. Sauvegarde : modèle, résultats, prédictions du test (pour l'analyse et l'appli)
    MODELS_DIR.mkdir(exist_ok=True)
    joblib.dump({"model": final, "params": params, "first_season": first,
                 "action_types": sorted(train["ACTION_TYPE"].unique())}, MODEL_PATH)
    results["params"] = {k: float(v) for k, v in params.items()}
    (MODELS_DIR / "results.json").write_text(json.dumps(results, indent=2))
    tuning.to_csv(MODELS_DIR / "tuning.csv", index=False)
    test.assign(xFG=p_test)[["PLAYER_ID", "PLAYER_NAME", "SHOT_TYPE"] + FEATURES + [TARGET, "xFG"]] \
        .to_parquet(MODELS_DIR / "test_predictions.parquet", index=False)
    print(f"\nSauvegardé dans {MODELS_DIR}/")


if __name__ == "__main__":
    main()
