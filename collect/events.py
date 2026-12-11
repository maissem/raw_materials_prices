"""Catalogue des événements qui peuvent expliquer une variation de prix.

Chaque événement est daté et renvoie à au moins une source vérifiable. Le texte est rédigé ici
(pas de copie des articles). Les dates et les chiffres cités ont été vérifiés sur les sources
indiquées le jour noté dans « verifie_le ».

Champs :
- id : identifiant unique (minuscules, chiffres, tirets) ;
- date : AAAA-MM-JJ, ou AAAA-MM quand seul le mois est sûr ;
- fin : date de fin facultative (même format), pour un épisode qui dure ;
- type : politique | climat | logistique | energie | commerce | sanitaire ;
- titre, resume : texte affiché sur le site ;
- portee : « mondiale » ou « matiere » (simple classement pour la page des événements) ;
- impacts : pour un événement qui touche des matières précises, la liste des liens, chacun avec :
    matieres : mots-clés désignant les séries (« vanille » couvre vanille, us-vanille,
      miroir-vanille-madagascar… mais pas vanilline) ;
    pays : pays d'origine touchés (codes ISO). Une série n'est reliée que si au moins 10 % de ce qu'elle
      mesure vient de ces pays, d'après ses propres données (None = tous les pays) ;
    canal : par où passe l'effet (récolte, réglementation, droits de douane, transport…) ;
    grandeur : « prix » (par défaut) ou « volume » quand c'est le volume importé qui doit réagir ;
    sens : « hausse », « baisse » ou None si le sens est incertain ;
    sens_source : « source » quand la source l'annonce, « mecanisme » quand c'est notre raisonnement ;
    delai : [a, b] mois après l'événement où l'effet doit apparaître ;
    pourquoi : explication courte ;
- regle : pour un événement mondial, la règle qui choisit les matières touchées à partir des données
  (voir impacts.py) : « mer-rouge » (route maritime), « el-nino » (pays de production), « petrole »
  (sensibilité mesurée au Brent), ou None (aucune matière reliée) ;
- sources : liste de {nom, url, date}. La première est la source principale.

Pour ajouter un événement : remplir tous les champs, puis lancer `python collect/check_events.py --liens`
qui vérifie le format, les dates, les mots-clés et que chaque lien répond.
"""

VERIFIE_LE = "2026-12-08"

TYPES = {
    "politique": "Décision politique",
    "climat": "Climat et catastrophe naturelle",
    "logistique": "Transport maritime",
    "energie": "Pétrole et énergie",
    "commerce": "Droits de douane",
    "sanitaire": "Crise sanitaire",
}

EVENTS = [
    # --- Pétrole et énergie ---
    {
        "id": "opep-2014-maintien-production", "date": "2014-11-27", "type": "energie", "portee": "mondiale",
        "titre": "L'OPEP refuse de réduire sa production",
        "resume": "Réunie à Vienne, l'OPEP maintient son plafond de 30 millions de barils par jour malgré la baisse des cours. "
                  "Le Brent tombe le jour même à son plus bas niveau depuis quatre ans (environ 72 $ le baril) ; "
                  "la chute du pétrole se poursuit en 2015.",
        "regle": "petrole", "impacts": [],
        "sources": [
            {"nom": "OPEP, communiqué de presse", "url": "https://www.opec.org/pr-detail/84-27-nov-2014.html", "date": "2014-11-27"},
            {"nom": "NPR", "url": "https://www.npr.org/sections/thetwo-way/2014/11/27/367013836/opec-holds-production-steady-signaling-lower-fuel-prices", "date": "2014-11-27"},
        ],
    },
    {
        "id": "invasion-ukraine-2022", "date": "2022-02-24", "type": "energie", "portee": "mondiale",
        "titre": "Invasion de l'Ukraine : le pétrole dépasse 100 $",
        "resume": "Après l'invasion de l'Ukraine par la Russie, le Brent repasse au-dessus de 100 $ le baril le 28 février, "
                  "une première depuis 2014, puis frôle 115 $ le 2 mars.",
        "regle": "petrole", "impacts": [],
        "sources": [
            {"nom": "U.S. Energy Information Administration (EIA)", "url": "https://www.eia.gov/todayinenergy/detail.php?id=51498", "date": "2022-03-04"},
        ],
    },
    {
        "id": "ormuz-2026", "date": "2026-02-28", "type": "energie", "portee": "mondiale",
        "titre": "Guerre avec l'Iran : le détroit d'Ormuz quasiment fermé",
        "resume": "Après les frappes américaines et israéliennes sur l'Iran du 28 février, les Gardiens de la révolution annoncent "
                  "la fermeture du détroit d'Ormuz le 2 mars : le trafic passe d'environ 100 navires par jour à environ 5. "
                  "Le Brent atteint 94 $ le 9 mars, 50 % de plus qu'au début de l'année. Le trafic reste très réduit "
                  "pendant l'été (blocus américain repris le 14 juillet).",
        "regle": "petrole", "impacts": [],
        "sources": [
            {"nom": "Al Jazeera", "url": "https://www.aljazeera.com/news/2026/8/27/how-a-95-percent-drop-in-hormuz-traffic-changed-global-shipping", "date": "2026-08-27"},
            {"nom": "U.S. Energy Information Administration (EIA), STEO de mars 2026", "url": "https://www.eia.gov/pressroom/releases/press584.php", "date": "2026-03-10"},
        ],
    },
    {
        "id": "houthis-aramco-2026", "date": "2026-09-24", "type": "energie", "portee": "mondiale",
        "titre": "Attaques houthies contre des installations pétrolières saoudiennes",
        "resume": "Les Houthis du Yémen revendiquent des tirs de missiles et de drones sur Riyad et sur des installations "
                  "d'Aramco à Yanbu, sur la mer Rouge. Le Brent gagne plus de 3 % et dépasse 106 $ le baril.",
        "regle": "petrole", "impacts": [],
        "sources": [
            {"nom": "Al Jazeera", "url": "https://aljazeera.com/economy/2026/9/25/oil-prices-jump-after-yemens-houthis-claim-attacks-on-saudi-facilities", "date": "2026-09-25"},
        ],
    },

    # --- Transport maritime ---
    {
        "id": "suez-ever-given-2021", "date": "2021-03-23", "fin": "2021-03-29", "type": "logistique", "portee": "mondiale",
        "titre": "Le porte-conteneurs Ever Given bloque le canal de Suez",
        "resume": "Échoué en travers du canal le 23 mars, le navire bloque le passage entre l'Asie et l'Europe jusqu'à son "
                  "renflouement le 29 mars. Des centaines de navires attendent ou se déroutent, dans une période où le fret "
                  "maritime est déjà saturé par la reprise après le Covid.",
        "regle": "mer-rouge", "impacts": [],
        "sources": [
            {"nom": "NPR", "url": "https://www.npr.org/2021/03/29/982174644/ever-given-partially-afloat-as-salvage-teams-race-to-reopen-suez-canal", "date": "2021-03-29"},
        ],
    },
    {
        "id": "panama-secheresse-2023", "date": "2023-07-30", "type": "logistique", "portee": "mondiale",
        "titre": "Sécheresse : le canal de Panama limite le passage des navires",
        "resume": "Faute d'eau dans les lacs qui alimentent les écluses, l'autorité du canal ramène le nombre de passages "
                  "à environ 32 navires par jour, après avoir déjà limité le tirant d'eau des navires.",
        "regle": None, "impacts": [],
        "sources": [
            {"nom": "gCaptain", "url": "https://gcaptain.com/severe-drought-forces-panama-canal-to-restrict-number-of-daily-vessel-transits", "date": "2023-07-25"},
        ],
    },
    {
        "id": "mer-rouge-2023", "date": "2023-12-15", "type": "logistique", "portee": "mondiale",
        "titre": "Mer Rouge : les armateurs évitent le détroit de Bab el-Mandeb",
        "resume": "Après des attaques des Houthis contre des navires marchands, Maersk suspend ses passages par le détroit de "
                  "Bab el-Mandeb, suivi par d'autres armateurs. Pour relier l'océan Indien à l'Europe sans "
                  "passer par la mer Rouge et Suez, les navires doivent contourner l'Afrique.",
        "regle": "mer-rouge", "impacts": [],
        "sources": [
            {"nom": "S&P Global Commodity Insights", "url": "https://www.spglobal.com/energy/en/news-research/latest-news/crude-oil/121523-maersk-suspends-container-voyages-through-bab-al-mandab-strait-due-to-attacks", "date": "2023-12-15"},
        ],
    },

    # --- Climat (les épisodes El Niño et La Niña eux-mêmes sont calculés à partir de l'indice ONI de la NOAA) ---
    {
        "id": "el-nino-2015", "date": "2015-03-05", "type": "climat", "portee": "mondiale",
        "titre": "La NOAA annonce l'arrivée d'El Niño (2015-2016)",
        "resume": "L'agence américaine NOAA déclare l'installation d'El Niño. L'indice ONI culmine à +2,6 °C à "
                  "l'hiver 2015-2016.",
        "regle": "el-nino", "impacts": [],
        "sources": [
            {"nom": "NOAA Climate.gov", "url": "https://www.climate.gov/news-features/blogs/enso/march-2015-enso-discussion-el-ni%C3%B1o-here", "date": "2015-03-05"},
        ],
    },
    {
        "id": "el-nino-2023", "date": "2023-06-08", "type": "climat", "portee": "mondiale",
        "titre": "La NOAA annonce l'arrivée d'El Niño (2023-2024)",
        "resume": "La NOAA émet un avis « El Niño » : les conditions sont présentes et doivent se renforcer jusqu'à "
                  "l'hiver 2023-2024.",
        "regle": "el-nino", "impacts": [],
        "sources": [
            {"nom": "NOAA, Climate Prediction Center", "url": "https://cpc.ncep.noaa.gov/products/analysis_monitoring/enso_disc_jun2023/ensodisc.shtml", "date": "2023-06-08"},
        ],
    },
    {
        "id": "el-nino-2026", "date": "2026-06-11", "type": "climat", "portee": "mondiale",
        "titre": "La NOAA annonce l'arrivée d'El Niño (2026-2027)",
        "resume": "La NOAA émet un avis « El Niño » : les conditions sont présentes et doivent se renforcer jusqu'à "
                  "l'hiver 2026-2027. L'indice ONI dépasse +2 °C en juillet-septembre 2026.",
        "regle": "el-nino", "impacts": [],
        "sources": [
            {"nom": "NOAA, Climate Prediction Center", "url": "https://www.cpc.ncep.noaa.gov/products/analysis_monitoring/enso_disc_jun2026/ensodisc.shtml", "date": "2026-06-11"},
        ],
    },
    {
        "id": "cyclone-enawo-2017", "date": "2017-03-07", "type": "climat", "portee": "matiere",
        "titre": "Le cyclone Enawo frappe la côte de la vanille à Madagascar",
        "resume": "Cyclone tropical intense, Enawo touche le nord-est de Madagascar le 7 mars. La région Sava, qui produit "
                  "l'essentiel de la vanille de l'île, subit d'importants dégâts aux habitations et aux cultures. "
                  "Les prix de la vanille, déjà très élevés, montent encore en 2017.",
        "impacts": [
            {"matieres": ["vanille"], "pays": ["MG"], "canal": "récolte", "sens": "hausse", "sens_source": "source", "delai": [1, 9],
             "pourquoi": "La région Sava produit l'essentiel de la vanille malgache : lianes et gousses détruites, moins de vanille à vendre dans les mois suivants."},
        ],
        "sources": [
            {"nom": "ReliefWeb (OCHA), rapport de situation n° 1", "url": "https://reliefweb.int/report/madagascar/madagascar-cyclone-enawo-situation-report-no-1-9-march-2017", "date": "2017-03-09"},
            {"nom": "Aust & Hachmann, historique du marché de la vanille", "url": "https://www.austhachcanada.com/2026/11/11/a-history-of-boom-bust-and-policy-2013-2026/", "date": "2026-11-11"},
        ],
    },
    {
        "id": "cyclone-gamane-2024", "date": "2024-03-27", "type": "climat", "portee": "matiere",
        "titre": "Le cyclone Gamane frappe le nord-est de Madagascar",
        "resume": "Gamane touche terre le 27 mars dans le nord-est (régions Sava, Diana, Analanjirofo, Atsinanana) : "
                  "plus de 535 000 personnes touchées. Ses pluies et ses vents inondent les champs de vanille et arrachent les "
                  "gousses des lianes ; la récolte 2024 pourrait tomber à 1 000 tonnes.",
        "impacts": [
            {"matieres": ["vanille"], "pays": ["MG"], "canal": "récolte", "sens": "hausse", "sens_source": "mecanisme", "delai": [1, 9],
             "pourquoi": "La région Sava, première zone de vanille, est touchée en pleine maturation des gousses : moins de vanille à exporter."},
        ],
        "sources": [
            {"nom": "Organisation internationale pour les migrations (OIM)", "url": "https://www.iom.int/news/220000-urgently-need-humanitarian-aid-after-devastating-cyclone-northeast-madagascar", "date": "2024-04-09"},
            {"nom": "Bloomberg", "url": "https://www.bloomberg.com/news/articles/2024-04-04/after-chocolate-hit-vanilla-supplies-now-set-to-face-disruption", "date": "2024-04-04"},
        ],
    },
    {
        "id": "kerala-inondations-2018", "date": "2018-08", "type": "climat", "portee": "matiere",
        "titre": "Inondations au Kerala : récolte de cardamome très touchée",
        "resume": "Les pluies et inondations d'août 2018 frappent les districts d'Idukki et de Wayanad, principales zones de "
                  "culture. Les pertes de récolte de cardamome sont estimées entre 40 et 60 % et le prix passe d'environ "
                  "1 000 à près de 1 270 roupies le kilo en quelques semaines.",
        "impacts": [
            {"matieres": ["cardamome"], "pays": ["IN"], "canal": "récolte", "sens": "hausse", "sens_source": "source", "delai": [0, 6],
             "pourquoi": "Idukki et Wayanad sont les principales zones de culture de la cardamome en Inde : 40 à 60 % de la récolte perdue."},
        ],
        "sources": [
            {"nom": "Business Standard", "url": "https://business-standard.com/article/current-affairs/kerala-floods-make-pepper-cardamom-tea-costlier-by-up-to-50-118082201117_1.html", "date": "2018-08-22"},
        ],
    },
    {
        "id": "kerala-secheresse-2024", "date": "2024-02", "fin": "2024-05", "type": "climat", "portee": "matiere",
        "titre": "Sécheresse et chaleur extrême dans les plantations de cardamome d'Idukki",
        "resume": "De février à début mai 2024, le district d'Idukki (Kerala) connaît une chaleur proche de la sécheresse, "
                  "jusqu'à 140 jours sans pluie par endroits. Environ 15 700 hectares de cardamome sont détruits.",
        "impacts": [
            {"matieres": ["cardamome"], "pays": ["IN"], "canal": "récolte", "sens": "hausse", "sens_source": "mecanisme", "delai": [2, 10],
             "pourquoi": "Plantations détruites dans la principale région de culture indienne : moins de cardamome indienne sur le marché."},
        ],
        "sources": [
            {"nom": "Onmanorama", "url": "https://www.onmanorama.com/news/kerala/2025/02/22/kerala-cardamom-farmers-drought-relief.html", "date": "2025-02-22"},
        ],
    },
    {
        "id": "haiti-seisme-2021", "date": "2021-08-14", "type": "climat", "portee": "matiere",
        "titre": "Séisme dans le sud-ouest d'Haïti, région du vétiver",
        "resume": "Un séisme de magnitude 7,2 frappe le sud-ouest d'Haïti (départements du Sud, de Grand'Anse et des Nippes). "
                  "C'est autour des Cayes, dans le Sud, que se concentre la culture du vétiver haïtien.",
        "impacts": [
            {"matieres": ["vetiver"], "pays": ["HT"], "canal": "récolte", "sens": None, "sens_source": "mecanisme", "delai": [1, 9],
             "pourquoi": "Le vétiver haïtien est cultivé dans le sud-ouest, zone du séisme. Les sources ne disent pas si les champs et distilleries ont été touchés : effet incertain."},
        ],
        "sources": [
            {"nom": "USAID, fiche d'information n° 5", "url": "https://www.usaid.gov/sites/default/files/2022-05/08.20.2021_-_USAID-BHA_Haiti_Earthquake_Fact_Sheet_5.pdf", "date": "2021-08-20"},
            {"nom": "Associated Press (via Yahoo), sur la filière vétiver", "url": "https://www.yahoo.com/news/amid-crisis-haiti-fights-save-153614057.html", "date": "2019-06-28"},
        ],
    },
    {
        "id": "bresil-orange-2024", "date": "2024-05-10", "type": "climat", "portee": "matiere",
        "titre": "Brésil : récolte d'oranges 2024-2025 en chute de 24 %",
        "resume": "Le Fundecitrus prévoit 232,4 millions de caisses pour la ceinture agrumicole de São Paulo et du Minas Gerais, "
                  "24 % de moins que la saison précédente. En cause surtout la chaleur et le manque d'eau pendant la floraison, "
                  "et la progression du greening (maladie des agrumes). Le Brésil est le premier exportateur d'huile d'orange.",
        "impacts": [
            {"matieres": ["orange"], "pays": ["BR"], "canal": "récolte", "sens": "hausse", "sens_source": "mecanisme", "delai": [0, 9],
             "pourquoi": "L'huile d'orange est tirée des écorces lors de la fabrication du jus : moins d'oranges brésiliennes, moins d'huile."},
        ],
        "sources": [
            {"nom": "Citrus Industry Magazine (prévision Fundecitrus)", "url": "https://citrusindustry.net/2024/05/10/brazils-first-forecast-2024-25-citrus-season/", "date": "2024-05-10"},
        ],
    },
    {
        "id": "cyclones-fytia-gezani-2026", "date": "2026-01", "fin": "2026-02-10", "type": "climat", "portee": "matiere",
        "titre": "Cyclones Fytia puis Gezani à Madagascar",
        "resume": "Fin janvier, le cyclone Fytia touche Madagascar. Le 10 février, le cyclone tropical intense Gezani "
                  "(vents d'environ 180 km/h) frappe la côte est près de Toamasina, la plus touchée.",
        "impacts": [
            {"matieres": ["vanille", "girofle"], "pays": ["MG"], "canal": "récolte", "sens": None, "sens_source": "mecanisme", "delai": [1, 9],
             "pourquoi": "Cyclones sur la côte est de Madagascar. Les sources ne chiffrent pas les dégâts sur la vanille ni le girofle : effet incertain."},
        ],
        "sources": [
            {"nom": "Organisation météorologique mondiale (OMM)", "url": "https://wmo.int/node/38312", "date": "2026-02-10"},
        ],
    },

    # --- Vanille de Madagascar : décisions politiques ---
    {
        "id": "madagascar-prix-minimum-2020", "date": "2020-07", "type": "politique", "portee": "matiere",
        "titre": "Madagascar impose un prix minimum à l'export de la vanille",
        "resume": "Un prix plancher de 250 $ le kilo s'applique à la vanille exportée à partir de juillet 2020. "
                  "La vanille malgache ne peut plus être exportée en dessous de ce prix.",
        "impacts": [
            {"matieres": ["vanille"], "pays": ["MG"], "canal": "réglementation", "sens": None, "sens_source": "mecanisme", "delai": [0, 6],
             "pourquoi": "Un prix plancher empêche la vanille malgache de descendre sous 250 $/kg à l'export ; il ne fait pas monter un prix déjà au-dessus."},
        ],
        "sources": [
            {"nom": "Mintec", "url": "https://www.mintecglobal.com/top-stories/madagascar-lifts-minimum-export-price-on-vanilla", "date": "2023-05-31"},
        ],
    },
    {
        "id": "madagascar-fin-prix-minimum-2023", "date": "2023-05-05", "type": "politique", "portee": "matiere",
        "titre": "Madagascar supprime le prix minimum de la vanille à l'export",
        "resume": "Un arrêté interministériel du 5 mai 2023 lève le prix plancher de 250 $ le kilo. Il reste interdit de "
                  "vendre en dessous du « prix de revient », que des sources de marché situent autour de 140 à 150 $ le kilo. "
                  "Les stocks accumulés pèsent ensuite sur les prix.",
        "impacts": [
            {"matieres": ["vanille"], "pays": ["MG"], "canal": "réglementation", "sens": "baisse", "sens_source": "source", "delai": [0, 9],
             "pourquoi": "Sans plancher, les exportateurs peuvent vendre sous 250 $/kg pour écouler des stocks importants."},
        ],
        "sources": [
            {"nom": "L'Express de Madagascar (via AllAfrica)", "url": "https://fr.allafrica.com/stories/202305160433.html", "date": "2023-05-16"},
            {"nom": "Mintec", "url": "https://www.mintecglobal.com/top-stories/madagascar-lifts-minimum-export-price-on-vanilla", "date": "2023-05-31"},
            {"nom": "Aust & Hachmann, historique du marché de la vanille", "url": "https://www.austhachcanada.com/2026/11/11/a-history-of-boom-bust-and-policy-2013-2026/", "date": "2026-11-11"},
        ],
    },
    {
        "id": "madagascar-coup-etat-2025", "date": "2025-10-17", "type": "politique", "portee": "matiere",
        "titre": "Madagascar : le colonel Randrianirina prend le pouvoir",
        "resume": "Après trois semaines de manifestations de la jeunesse (à partir du 25 septembre) et la destitution du "
                  "président Rajoelina, le colonel Michaël Randrianirina prête serment le 17 octobre. Le nouveau pouvoir "
                  "annonce une réorganisation de la filière vanille.",
        "impacts": [
            {"matieres": ["vanille", "girofle"], "pays": ["MG"], "canal": "réglementation", "sens": None, "sens_source": "mecanisme", "delai": [0, 6],
             "pourquoi": "Changement de pouvoir et annonce d'une réforme de la filière : incertitude pour les exportateurs, sans sens de prix évident."},
        ],
        "sources": [
            {"nom": "Al Jazeera", "url": "https://www.aljazeera.com/news/2025/10/17/military-leader-randrianirina-sworn-in-as-madagascars-new-president", "date": "2025-10-17"},
        ],
    },
    {
        "id": "madagascar-taxe-vanille-2025", "date": "2025-11", "type": "politique", "portee": "matiere",
        "titre": "Madagascar suspend le prélèvement de 4 $ par kilo de vanille exportée",
        "resume": "Le chef de l'État confirme l'arrêt temporaire du prélèvement de 4 $ par kilo payé par les exportateurs "
                  "depuis 2023. Les activités du Conseil national de la vanille sont suspendues.",
        "impacts": [
            {"matieres": ["vanille"], "pays": ["MG"], "canal": "réglementation", "sens": "baisse", "sens_source": "mecanisme", "delai": [0, 6],
             "pourquoi": "4 $/kg de moins à payer par l'exportateur : un peu plus de marge pour baisser le prix, effet faible face à un prix de plusieurs dizaines de dollars."},
        ],
        "sources": [
            {"nom": "AllAfrica", "url": "https://fr.allafrica.com/stories/202511200115.html", "date": "2025-11-20"},
        ],
    },
    {
        "id": "madagascar-prix-plancher-verte-2026", "date": "2026-06", "type": "politique", "portee": "matiere",
        "titre": "Madagascar fixe un prix plancher pour la vanille verte",
        "resume": "Le Conseil des ministres fixe le prix minimum d'achat de la vanille verte aux producteurs : "
                  "10 000 ariary le kilo pour les gousses de plus de 13 cm, 5 000 ariary en dessous. "
                  "La campagne de commercialisation s'ouvre dans la région Sava.",
        "impacts": [
            {"matieres": ["vanille"], "pays": ["MG"], "canal": "réglementation", "sens": "hausse", "sens_source": "mecanisme", "delai": [3, 12],
             "pourquoi": "Un prix minimum payé aux planteurs pour la vanille verte augmente le coût de la vanille préparée, exportée plusieurs mois après."},
        ],
        "sources": [
            {"nom": "2424.mg", "url": "https://2424.mg/commerce-le-gouvernement-fixe-un-prix-entre-5-000-et-10-000-ar-le-kilo-pour-la-vanille-verte/", "date": "2026-06-27"},
        ],
    },

    # --- Droits de douane ---
    {
        "id": "usa-droits-madagascar-2025", "date": "2025-04-02", "type": "commerce", "portee": "matiere", "zone": "us",
        "titre": "Les États-Unis annoncent 47 % de droits sur les produits malgaches",
        "resume": "Dans ses droits de douane « réciproques », Washington fixe 47 % pour Madagascar, l'un des taux les plus "
                  "élevés. La vanille, dont les États-Unis sont un grand acheteur, est en première ligne. Le taux appliqué "
                  "est ensuite ramené plus bas.",
        "impacts": [
            {"matieres": ["vanille", "girofle"], "pays": ["MG"], "canal": "droits de douane", "grandeur": "volume", "sens": "baisse", "sens_source": "mecanisme", "delai": [1, 6],
             "pourquoi": "La valeur en douane ne comprend pas les droits : on attend surtout une baisse des volumes importés depuis Madagascar, pas du prix déclaré."},
        ],
        "sources": [
            {"nom": "Maison-Blanche, annexe I du décret du 2 avril 2025", "url": "https://www.whitehouse.gov/wp-content/uploads/2025/04/Annex-I.pdf", "date": "2025-04-02"},
            {"nom": "AllAfrica", "url": "https://fr.allafrica.com/stories/202504040330.html", "date": "2025-04-04"},
            {"nom": "Aust & Hachmann, historique du marché de la vanille", "url": "https://www.austhachcanada.com/2026/11/11/a-history-of-boom-bust-and-policy-2013-2026/", "date": "2026-11-11"},
        ],
    },
    {
        "id": "usa-exemption-agricole-2025", "date": "2025-11-13", "type": "commerce", "portee": "matiere", "zone": "us",
        "titre": "Les États-Unis exemptent épices, vanille et huiles essentielles des droits « réciproques »",
        "resume": "Un décret du 14 novembre 2025, applicable aux marchandises entrées à partir du 13 novembre, retire certains "
                  "produits agricoles des droits additionnels. Pour Madagascar, la vanille, le girofle, d'autres épices et "
                  "les huiles essentielles ne paient plus le droit additionnel de 15 %.",
        "impacts": [
            {"matieres": ["vanille", "girofle", "muscade", "macis", "cardamome"], "pays": None, "canal": "droits de douane", "grandeur": "volume", "sens": "hausse", "sens_source": "mecanisme", "delai": [1, 6],
             "pourquoi": "Droit supprimé : importer redevient moins cher, on attend une reprise des volumes importés plutôt qu'une hausse du prix déclaré."},
        ],
        "sources": [
            {"nom": "Maison-Blanche, décret présidentiel", "url": "https://www.whitehouse.gov/presidential-actions/2025/11/modifying-the-scope-of-the-reciprocal-tariff-with-respect-to-certain-agricultural-products/", "date": "2025-11-14"},
            {"nom": "L'Express de Madagascar", "url": "https://www.lexpress.mg/2025/11/exportation-washington-supprime-le.html", "date": "2025-11"},
        ],
    },

    # --- Crise sanitaire ---
    {
        "id": "covid-pandemie-2020", "date": "2020-03-11", "type": "sanitaire", "portee": "mondiale",
        "titre": "L'OMS qualifie le Covid-19 de pandémie",
        "resume": "Début des confinements dans de nombreux pays.",
        "regle": None, "impacts": [],
        "sources": [
            {"nom": "Organisation mondiale de la santé", "url": "https://www.who.int/news-room/speeches/item/who-director-general-s-opening-remarks-at-the-media-briefing-on-covid-19---11-march-2020", "date": "2020-03-11"},
        ],
    },
]
