# Modèle xFG — probabilité de réussite d'un tir (Tristan)

Un modèle de bout en bout : preprocessing → optimisation → test → interprétation SHAP → application Streamlit.

| Dossier | Contenu |
|---|---|
| `shot_model/` | `config.py` (paramètres), `preprocessing.py`, `model.py` (modèle, baselines, optimisation, SHAP), `train.py` |
| `notebooks/modelisation.ipynb` | résultats commentés (comparaison, test, calibration, SHAP, Tough Shot Makers) |
| `app/streamlit_app.py` | application (ne réentraîne pas le modèle) |
| `output/modelisation/` | graphiques |
| `models/` | modèle et résultats générés (non versionné) |

Toutes les commandes se lancent **depuis la racine du repo**, Docker Desktop ouvert.

## 0. Prérequis

Les CSV `NBA_*_Shots.csv` (2014-15 → 2024-25) doivent être dans `data/` à la racine du repo
([source](https://github.com/DomSamangy/NBA_Shots_04_25)).

## 1. Démarrer le conteneur

```
docker compose up -d --build
```

> Sans connexion à Docker Hub, `--build` échoue : si l'image existe déjà, lancer
> `docker compose up -d` (sans `--build`).

Vérifier que les librairies sont installées :

```
docker exec jupyter-csv python -c "import shap, streamlit; print('ok')"
```

## 2. Entraîner le modèle (~5-10 min)

```
docker exec -it -w /app/tristan jupyter-csv python -m shot_model.train
```

Étapes affichées : choix des saisons → optimisation → comparaison des modèles → test final.
Tout est sauvegardé dans `tristan/models/` (modèle, `results.json`, `tuning.csv`, prédictions du test).

## 3. Générer les analyses (SHAP, Tough Shot Makers)

```
docker exec -it -w /app/tristan/notebooks jupyter-csv jupyter nbconvert --to notebook --execute --inplace modelisation.ipynb
```

Ou ouvrir le notebook dans Jupyter : http://localhost:8000 → `tristan/notebooks/modelisation.ipynb`.

Les graphiques vont dans `tristan/output/modelisation/`, les tableaux pour l'appli dans `tristan/models/`.

## 4. Lancer l'application

```
docker exec -it -w /app/tristan jupyter-csv streamlit run app/streamlit_app.py --server.address 0.0.0.0
```

Puis ouvrir http://localhost:8501 (`Ctrl+C` pour arrêter).

## Résumé

| Étape | Commande | Produit |
|---|---|---|
| Conteneur | `docker compose up -d --build` | environnement Python |
| Entraînement | `python -m shot_model.train` | `models/shot_model.joblib`, `models/results.json` |
| Analyses | `jupyter nbconvert … modelisation.ipynb` | graphiques, `shap_importance.csv`, `tough_shot_makers.csv` |
| Application | `streamlit run app/streamlit_app.py` | http://localhost:8501 |

Les étapes 2 et 3 ne sont à refaire que si les données ou le code du modèle changent.

## Problèmes fréquents

| Symptôme | Solution |
|---|---|
| `failed to resolve source metadata … no such host` | pas d'accès à Docker Hub : `docker compose up -d` sans `--build`, vérifier la connexion / le proxy |
| L'appli affiche « Modèle introuvable » | lancer l'étape 2 |
| Onglets Interprétation / Tough Shot Makers vides | lancer l'étape 3 |
| Port 8501 déjà utilisé | l'appli tourne déjà : ouvrir http://localhost:8501 |
| Le script semble bloqué sur l'étape 1 | normal, les résultats s'affichent à la fin de chaque étape |
