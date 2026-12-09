# Prix des matières premières de parfumerie

Site statique qui affiche les prix de la vanille, d'huiles essentielles, de résinoïdes et d'épices de parfumerie,
en euros et en dollars, avec leur historique.

## Sources

| Source | Ce qu'on en tire | Fréquence |
|---|---|---|
| Eurostat Comext (DS-045409) | Prix moyen à l'import de l'UE (valeur ÷ poids), total et par pays d'origine, depuis 2002 | Mensuelle |
| Spices Board India | Enchères de petite cardamome (prix moyen du jour pondéré par les quantités), depuis juillet 2019 | Quotidienne |
| Spices Board India | Prix de gros du marché de Cochin : clou de girofle, noix de muscade sans coque, macis (`collect/spices_market.py`), depuis octobre 2024 | Quotidienne |
| US Census Bureau | Importations des États-Unis par code HTS à 10 chiffres (huiles essentielles détaillées, épices, vanilline), clé `CENSUS_API_KEY` | Mensuelle |
| HM Revenue & Customs | Importations du Royaume-Uni par code NC à 8 chiffres (`collect/hmrc.py`), API OData sans clé, en livres sterling | Mensuelle |
| Eurostat (Pays-Bas, Espagne) | Importations hors UE des pays-ports, même jeu de données que l'UE (`eurostat.fetch_material(..., reporter="NL")`) | Mensuelle |
| Comex Stat (Brésil) | Exportations du Brésil par code NCM à 8 chiffres : orange, lime, eucalyptus, bois de rose (`collect/comexstat.py`), sans clé | Mensuelle |
| UN Comtrade | Exportations des pays producteurs (Madagascar, Indonésie, Bulgarie, Guatemala, Inde, Brésil…), prix moyen FOB, codes SH6 ; clés `FIRST_COMTRADE_API_KEY` puis `SECONDARY_COMTRADE_API_KEY` | Mensuelle ou annuelle |
| Banque centrale européenne | Taux de change EUR/USD et EUR/INR | Quotidienne |

La liste des matières et de leurs codes douaniers est dans `collect/materials.py`.
Les contrôles de cohérence entre sources (`collect/verify.py`) sont recalculés à chaque collecte ; un écart anormal déclenche une alerte.

## Organisation

```
collect/          scripts Python de collecte
  materials.py    matières suivies et codes douaniers
  eurostat.py     importations UE (API Comext)
  spices_board.py enchères de cardamome
  ecb.py          taux de change BCE
  run.py          lance tout et écrit site/data/*.json
data/             données brutes conservées (CSV, versionnées)
site/             site statique (HTML, CSS, JS, graphiques ECharts)
.github/workflows/update.yml  collecte quotidienne + publication
```

## Lancer en local

```bash
pip install -r requirements.txt
python collect/run.py                       # mise à jour
python collect/backfill_cardamom.py --last 592  # historique de la cardamome (lent, reprend où il s'est arrêté)
python -m http.server -d site 8000          # puis ouvrir http://localhost:8000
```

## Publication

Le workflow GitHub Actions collecte les données chaque jour à 14 h UTC (après les enchères indiennes du jour), enregistre les fichiers dans le dépôt
puis publie le dossier `site/` sur GitHub Pages. GitHub Pages gratuit demande un dépôt public ;
avec un dépôt privé, Cloudflare Pages (gratuit) est une alternative.

## Points à vérifier avant une mise en ligne publique

- Conditions de réutilisation du Spices Board India (aucune publiée sur leur site).
- Pour ajouter UN Comtrade : confirmer avec comtrade@un.org que les prix calculés peuvent être affichés.

## Base de données

Les données brutes vont dans une base PostgreSQL (Supabase) dès que le secret GitHub `DATABASE_URL`
existe ; sans lui, la collecte continue d'écrire les fichiers CSV de `data/`.

- Schéma : `collect/db.py` (tables dans le schéma `prix`, non exposé par l'API publique de Supabase) :
  `sources`, `series`, `observations` (une ligne par série, période, pays partenaire et détail),
  `fx_rates`, `comparisons`, `comparison_series`.
- Migration initiale des CSV : onglet *Actions* → *Mise à jour des prix* → *Run workflow*, case « migrer » cochée.
  En local : `DATABASE_URL=postgresql://… python collect/migrate_csv.py` (sans `DATABASE_URL` : fichier `data/prix.sqlite`).
  Le script peut être relancé sans créer de doublons.
- Le site reste statique : la collecte écrit dans la base, puis génère les fichiers JSON de `site/data/`.
