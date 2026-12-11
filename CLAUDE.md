# Règles du dépôt

Claude gère le code de bout en bout. Ces règles s'appliquent à chaque modification.

## Principes

- **Simple** : la solution la plus directe qui marche. Pas d'abstraction tant qu'elle ne sert pas au moins deux fois.
- **Réutilisable** : une seule fonction par besoin. Avant d'écrire du code, chercher s'il existe déjà
  (`collect/store.py` pour lire et écrire les données, `collect/materials.py` pour les matières et codes douaniers,
  `collect/families.py` pour le classement du site, `site/app.js` pour le code commun aux pages).
- **Facile à maintenir** : petites fonctions, un module par source, pas de valeur en dur répétée (constantes en tête de module).
- **Clair** : noms explicites, docstring en tête de chaque module (source, licence, unités), commentaires pour le *pourquoi*,
  pas pour le *quoi*.
- **Bonnes pratiques** : annotations de type en Python ; aucun secret dans le code (variables d'environnement
  `DATABASE_URL`, `CENSUS_API_KEY`, `FIRST_COMTRADE_API_KEY`, `SECONDARY_COMTRADE_API_KEY`) ; appels réseau
  avec délai d'attente et nouvelles tentatives ; supprimer le code mort plutôt que le commenter.

## Organisation

- `collect/` : un script Python par source (`eurostat.py`, `hmrc.py`, `census.py`…), orchestré par `run.py`,
  qui écrit `site/data/*.json`. Contrôle de plausibilité et score de confiance : `quality.py`.
- `site/` : site statique (HTML, CSS, JS, ECharts dans `vendor/`), sans étape de compilation.
- `tests/` : tests pytest, lancés avant chaque collecte par `.github/workflows/update.yml`.
- La base Supabase (schéma `prix`, `collect/db.py`) est la source de vérité ; `data/*.csv` est figé.

## Conventions

- Code, commentaires, messages de commit et textes du site **en français**.
- Python : PEP 8, lignes de 120 caractères au plus. Toute nouvelle dépendance va dans `requirements.txt`
  et doit se justifier.
- Toute nouvelle série est rattachée à une matière dans `collect/families.py`, sinon `tests/test_families.py` échoue.
- Toute nouvelle source est décrite dans le tableau « Sources » du `README.md` (ce qu'on en tire, fréquence, licence).
- Prix : toujours afficher l'unité et la devise (EUR et USD). Une donnée douteuse passe par `quality.py`,
  elle n'est jamais supprimée en silence.

## Avant chaque PR

```bash
python -m pytest -q tests        # doit passer
python collect/quality.py        # recontrôle les fichiers publiés, sans réseau
python collect/check_events.py   # si le catalogue d'événements a changé
```

Ajouter ou mettre à jour un test pour chaque correction ou nouveau calcul.

## Pull requests

- Une PR par sujet, titre et description en français.
- **Claude fusionne ses PR sans demander** une fois les tests verts, et résout les conflits lui-même.
- Conflit fréquent : `site/data/index.json`, réécrit chaque jour par la mise à jour des prix sur `main`.
  Prendre la version de `main`, puis lancer `python collect/families.py` pour rajouter les familles.
