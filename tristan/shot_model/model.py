"""Modèle (gradient boosting), baselines, métriques, optimisation et explications SHAP."""
import pandas as pd
import shap
from scipy.stats import loguniform, randint
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss, log_loss, roc_auc_score
from sklearn.model_selection import RandomizedSearchCV
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler, TargetEncoder

from shot_model.config import CAT_FEATURES, FEATURES, NUM_FEATURES, TARGET

PARAM_DIST = {
    "clf__learning_rate": loguniform(0.02, 0.3),
    "clf__max_leaf_nodes": randint(15, 128),
    "clf__min_samples_leaf": randint(20, 500),
    "clf__l2_regularization": loguniform(1e-3, 10),
}


def make_model(**params):
    # ACTION_TYPE -> taux de réussite du type de tir (calculé sans fuite, par validation croisée).
    # On évite les catégories natives du boosting : SHAP les explique mal.
    prep = ColumnTransformer([("cat", TargetEncoder(random_state=0), CAT_FEATURES),
                              ("num", "passthrough", NUM_FEATURES)],
                             verbose_feature_names_out=False)
    clf = HistGradientBoostingClassifier(max_iter=500, early_stopping=True, random_state=0, **params)
    return Pipeline([("prep", prep), ("clf", clf)])


def baselines():
    def logistic(num, cat):
        prep = ColumnTransformer([("num", StandardScaler(), num),
                                  ("cat", OneHotEncoder(handle_unknown="ignore"), cat)])
        return Pipeline([("prep", prep), ("clf", LogisticRegression(max_iter=2000))])
    return {"Logistique · distance seule": logistic(["SHOT_DIST_FT"], []),
            "Logistique · toutes les variables": logistic(NUM_FEATURES, CAT_FEATURES)}


def scores(y, p):
    return {"AUC": roc_auc_score(y, p), "log_loss": log_loss(y, p), "brier": brier_score_loss(y, p)}


def fit_score(model, train, evalset):
    model.fit(train[FEATURES], train[TARGET])
    return scores(evalset[TARGET], model.predict_proba(evalset[FEATURES])[:, 1])


def season_folds(df, n=3):
    """Validation croisée temporelle : on apprend sur les saisons passées, on valide sur la suivante."""
    seasons = df["SEASON_1"].to_numpy()
    return [((seasons < s).nonzero()[0], (seasons == s).nonzero()[0])
            for s in sorted(set(seasons))[-n:]]


def tune(train, n_iter=20, sample=0.3):
    """Recherche aléatoire des hyperparamètres, sur un échantillon du train pour aller vite."""
    data = train.sample(frac=sample, random_state=0).sort_values("SEASON_1")
    search = RandomizedSearchCV(make_model(), PARAM_DIST, n_iter=n_iter, cv=season_folds(data),
                                scoring="neg_log_loss", random_state=0, n_jobs=-1)
    search.fit(data[FEATURES], data[TARGET])
    params = {k.removeprefix("clf__"): v for k, v in search.best_params_.items()}
    results = (pd.DataFrame(search.cv_results_)
                 .sort_values("rank_test_score")
                 .filter(regex="^param_|mean_test_score|std_test_score"))
    return params, results


def explain(model, X):
    """Valeurs SHAP (en log-odds) pour chaque tir de X."""
    Xt = pd.DataFrame(model["prep"].transform(X[FEATURES]), columns=model["prep"].get_feature_names_out(),
                      index=X.index)
    explainer = shap.TreeExplainer(model["clf"])
    return explainer(Xt)
