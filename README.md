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
| UN Comtrade | Exportations des pays producteurs (Madagascar, Indonésie, Bulgarie, Guatemala, Inde, Brésil, Iran, Espagne…), prix moyen FOB, codes SH6 ; clés `FIRST_COMTRADE_API_KEY` puis `SECONDARY_COMTRADE_API_KEY` | Mensuelle ou annuelle |
| Banque centrale européenne | Taux de change EUR/USD et EUR/INR | Quotidienne |
| EIA (via FRED, série MCOILBRENTEU ; à défaut copie GitHub datasets/oil-prices, PDDL) | Prix spot du pétrole Brent, $/baril | Mensuelle |
| Rendements publiés (FAO, IFEAT, CBI, FranceAgriMer, National Horticulture Board, articles scientifiques) et rapports de marché Ultra International | Kilos de matière première par kilo d'extrait et cotations de négociant, saisis à la main avec leur lien dans `collect/yields.py` ; seuls des chiffres isolés sont cités | À la main |
| NOAA Climate Prediction Center | Indice ONI d'El Niño / La Niña, épisodes calculés selon la définition NOAA | Mensuelle |

La liste des matières et de leurs codes douaniers est dans `collect/materials.py`.
Les contrôles de cohérence entre sources (`collect/verify.py`) sont recalculés à chaque collecte ; un écart anormal déclenche une alerte.

## Organisation

```
collect/          scripts Python de collecte
  materials.py    matières suivies et codes douaniers
  eurostat.py     importations UE (API Comext)
  spices_board.py enchères de cardamome
  ecb.py          taux de change BCE
  context.py      Brent et indice ONI (El Niño / La Niña)
  events.py       catalogue des événements datés et sourcés (à compléter à la main)
  impacts.py      exposition de chaque série (pays d'origine, route par la mer Rouge, El Niño) et sensibilité mesurée au pétrole et à El Niño
  build_events.py relie chaque événement aux seules séries qu'il touche et mesure la variation qui a suivi
  check_events.py vérifie le catalogue (format, dates, mots-clés, liens) : python collect/check_events.py --liens
  run.py          lance tout et écrit site/data/*.json
  references.py   prix de référence par forme de produit (iris : rhizome, beurre, absolue…), sources, rareté, producteurs
  yields.py       rendements de transformation sourcés (plante → extrait) et cotations associées
  estimates.py    prix estimés par les rendements dans les deux sens, comparés aux prix observés
  quality.py      contrôle de plausibilité, moyennes corrigées, score de confiance, rapport qualite.md
tests/            tests des contrôles (python -m pytest -q tests), lancés avant chaque collecte
data/             liste des codes douaniers américains ; CSV locaux quand on lance la collecte sans base
site/             site statique (HTML, CSS, JS, graphiques ECharts)
.github/workflows/update.yml  collecte quotidienne + publication
```

## Lancer en local

```bash
pip install -r requirements.txt
python collect/run.py                       # mise à jour
python collect/backfill_cardamom.py --last 592  # historique de la cardamome (lent, reprend où il s'est arrêté)
python collect/quality.py                   # recontrôle les fichiers publiés (sans réseau)
python -m pytest -q tests                   # tests et auto-évaluation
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
- Migration faite le 2 décembre 2026 ; les CSV historiques ont été retirés du dépôt le 14 décembre
  (toujours disponibles dans l'historique Git et dans les sauvegardes hebdomadaires de la base).
- Migration initiale des CSV : onglet *Actions* → *Mise à jour des prix* → *Run workflow*, case « migrer » cochée.
  En local : `DATABASE_URL=postgresql://… python collect/migrate_csv.py` (sans `DATABASE_URL` : fichier `data/prix.sqlite`).
  Le script peut être relancé sans créer de doublons.
- Le site reste statique : la collecte écrit dans la base, puis génère les fichiers JSON de `site/data/`.

## Événements

Le catalogue `collect/events.py` liste les événements (politique, climat, transport maritime, pétrole, droits de douane)
avec leur date, au moins une source et, pour chaque matière touchée, le canal (récolte, réglementation, droits de douane…),
les pays concernés, le sens et le délai attendus. Les événements mondiaux (mer Rouge, El Niño, pétrole) sont reliés aux matières
par des règles calculées sur les données (`collect/impacts.py`). À chaque collecte, `build_events.py` écrit `site/data/events.json`
(événements, séries concernées, variation des prix 6 mois après comparée aux 3 mois avant) et `site/data/contexte.json`
(Brent, indice ONI, épisodes El Niño / La Niña). Les graphiques affichent les événements en traits pointillés numérotés ;
la page `evenements.html` les rassemble. Tests : `python -m unittest discover tests`.
