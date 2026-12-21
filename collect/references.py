"""Prix de référence par forme de produit, rareté et concentration des producteurs.

Ces données servent à juger si un prix calculé (valeur ÷ poids en douane, enchère, relevé) est plausible.

- `bounds` : bornes larges en €/kg, valables sur toute la période. Un prix en dehors est physiquement
  impossible pour ce produit (exemple : de l'« huile d'iris » à 2 $/kg ne peut pas être de l'iris, puisqu'il
  faut plusieurs centaines de kilos de rhizome pour en faire un kilo). Le point est retiré de la courbe,
  affiché à part et expliqué. Quand la borne vient d'un raisonnement (rendement × prix de la matière première)
  plutôt que d'une source, `bounds_why` l'explique.
- `ranges` : fourchettes du marché datées et sourcées. Un prix en dehors (avec une marge, car les douanes
  mélangent les qualités) est signalé mais conservé.
- `rarity` / `producers` : rendement, production mondiale et pays producteurs. Une matière rare ou produite
  par un ou deux pays connaît des hausses brutales qui sont réelles : les seuils statistiques sont alors
  élargis, et la page l'indique.

Les fourchettes sont volontairement larges : les sources publiques sont des rapports de négociants cités par
des tiers, des articles de presse ou des blogs spécialisés. `reliability` le dit pour chaque source :
« officielle », « négociant », « presse », « blog » ou « estimation du site ».
"""

S_ULTRA = {"name": "Ultra International, rapports de marché saisonniers (cités par Scento, vérifiés le 8 oct. 2026)",
           "url": "https://www.scento.com/blog/perfume-ingredient-prices-2026", "reliability": "négociant"}
S_SCENTREE_IRIS = {"name": "ScenTree, fiche Iris pallida (rendements, teneur en irones, prix indicatifs)",
                   "url": "https://www.scentree.co/en/Iris_pallida_absolute.html", "reliability": "blog"}
S_PP_ORRIS = {"name": "Première Peau, « Orris Root: Perfumery's 5-Year Wait » (volumes par pays, beurre à 13 % d'irones)",
              "url": "https://premierepeau.com/blogs/news/orris-root-perfumerys-5-year-wait-premiere-peau", "reliability": "blog"}
S_FRATER_IRIS = {"name": "Fraterworks, « Iris Naturals, a primer » (oct. 2024)",
                 "url": "https://fraterworks.com/blogs/information/iris-naturals-a-primer", "reliability": "négociant"}
S_SCENTO_IRIS = {"name": "Scento, « L'iris en parfumerie 2026 »",
                 "url": "https://www.scento.com/fr/blog/iris-in-perfume-why-costs-more-than-gold", "reliability": "blog"}
S_HERB_ORRIS = {"name": "Herb Wholesalers, racine d'iris germanica du Maroc, coupée (prix de détail, 87 AUD/kg)",
                "url": "https://www.herbwholesalers.com/shop/products/orris-root", "reliability": "négociant"}
S_BNR_ROSE = {"name": "Radio nationale bulgare (BNR), « Bulgarian rose oil keeps its top place on world market »",
              "url": "https://bnr.bg/en/post/100837137/bulgarian-rose-oil-keeps-its-top-place-on-world-market", "reliability": "presse"}
S_BTA_ROSE = {"name": "Agence bulgare BTA, entretien avec un expert de la rose à huile (production 2,5 à 4,5 t/an)",
              "url": "https://www.bta.bg/en/news/322061-expert-on-oil-bearing-rose-production-in-bulgaria", "reliability": "presse"}
S_PP_PRICES = {"name": "Première Peau, « Most Expensive Perfume Ingredients: Real Prices » (2025-2026)",
               "url": "https://premierepeau.com/blogs/news/most-expensive-perfume-ingredients-real-prices-pp", "reliability": "blog"}
S_BCM_VANILLE = {"name": "Banque centrale de Madagascar, prix moyen à l'export (via Agence Ecofin et Escale Bleue, cités par Scento)",
                 "url": "https://www.scento.com/blog/perfume-ingredient-prices-2026", "reliability": "officielle"}
S_FOODNAV = {"name": "FoodNavigator, « 10 big ingredients concentrated in a single region » (oct. 2026)",
             "url": "https://www.foodnavigator.com/Article/2026/10/21/10-ingredients-concentred-in-one-region/", "reliability": "presse"}
S_PP_VETIVER = {"name": "Première Peau, « Vetiver from Haiti: Geopolitics of a Root »",
                "url": "https://premierepeau.com/blogs/news/vetiver-from-haiti-geopolitics-of-a-root", "reliability": "blog"}
S_RIO_YLANG = {"name": "The Rio Times, l'ylang-ylang des Comores (2026)",
               "url": "https://www.riotimesonline.com/comoros-ylang-ylang-perfume-economy-2026/", "reliability": "presse"}
S_REPUBLIC_PATCH = {"name": "Republic World, l'Indonésie fournit 80 % du patchouli mondial",
                    "url": "https://www.republicworld.com/lifestyle/what-s-driving-indonesia-s-patchouli-oil-industry-supplies-80-of-global-market-with-price-tag-of-147-per-kilogram",
                    "reliability": "presse"}
S_CB_SAFRAN = {"name": "Commodity Board, « Saffron prices fall in Iran as new crop weighs on market » (FOB Téhéran, 15 déc. 2026)",
               "url": "https://commodity-board.com/saffron-prices-fall-in-iran-as-new-crop-weighs-on-market",
               "reliability": "négociant"}
S_SOLE_SAFRAN = {"name": "Il Sole 24 Ore, « Saffron, 90% comes from Iran » (avril 2026)",
                 "url": "https://en.ilsole24ore.com/art/90-per-cent-saffron-arrives-from-iran-stocks-only-six-months-AI6fp0QC",
                 "reliability": "presse"}
S_SITE = {"name": "Borne large fixée par le site (voir l'explication)", "url": None, "reliability": "estimation du site"}

PRODUCTS = {
    # ----- Iris : trois produits très différents, tous issus du rhizome (la « racine ») -----
    "iris-rhizome": {
        "name": "Iris : rhizome séché (racine d'iris)", "family": "iris", "form": "matière végétale",
        "description": ("La matière première de base. En parfumerie, l'iris ne vient pas de la fleur mais du rhizome "
                        "d'Iris pallida (Toscane) ou d'Iris germanica (Maroc, Chine), séché et vieilli 3 ans pour que "
                        "les irones, molécules odorantes, se forment. La fleur elle-même n'est pas distillée : "
                        "les notes « fleur d'iris » des parfums sont recomposées."),
        "bounds": [3, 200],
        "bounds_why": ("Une racine séchée vendue en vrac reste un produit agricole : au-delà de 200 €/kg ce serait du "
                       "détail en petits sachets, en dessous de 3 €/kg un produit sans rapport."),
        "ranges": [{"from": "2024-01", "to": "2026-12", "lo": 10, "hi": 60, "cur": "EUR",
                    "sources": [S_HERB_ORRIS, S_SITE],
                    "comment": ("Peu de prix publics. Le détail tourne autour de 50 €/kg (iris germanica du Maroc). "
                                "Contrôle de cohérence : avec 500 kg de rhizome par kilo de beurre (rendement 0,2 %) "
                                "et un beurre à 10 000 à 15 000 €/kg, le rhizome ne peut guère dépasser 20 à 30 €/kg "
                                "pour l'extracteur. Fiabilité faible.")}],
        "rarity": {"level": "élevée", "text": "Culture lente : 3 ans en terre puis 3 ans de séchage avant extraction.",
                   "sources": [S_PP_ORRIS]},
        "producers": [{"country": "Maroc", "share": 0.48}, {"country": "Chine", "share": 0.40},
                      {"country": "Italie (Toscane)", "share": 0.12}],
        "producers_text": ("Environ 250 t de rhizome séché par an dans le monde : Maroc ~120 t, Chine ~100 t "
                           "(Iris germanica), Italie le reste (Iris pallida, la plus recherchée). Parts arrondies."),
        "producers_sources": [S_PP_ORRIS],
    },
    "iris-beurre": {
        "name": "Iris : beurre d'iris (concrète, 10 à 20 % d'irones)", "family": "iris", "form": "extrait",
        "description": ("Obtenu par distillation à la vapeur du rhizome broyé : une pâte cireuse (d'où le nom de "
                        "beurre) qui contient 10 à 20 % d'irones. C'est la forme la plus utilisée par les parfumeurs."),
        "bounds": [3000, 60000],
        "bounds_why": ("Rendement d'environ 0,2 % : 500 kg de rhizome séché pour 1 kg de beurre. Même à 5 €/kg de "
                       "rhizome, la matière seule coûte 2 500 €, avant 6 ans de culture, de séchage et la distillation."),
        "ranges": [{"from": "2024-01", "to": "2026-12", "lo": 10000, "hi": 15000, "cur": "EUR",
                    "sources": [S_SCENTREE_IRIS, S_PP_ORRIS],
                    "comment": ("ScenTree donne environ 10 000 à 12 000 €/kg ; Première Peau cite 13 500 €/kg pour un "
                                "beurre standard à 13 % d'irones. Certains articles annoncent 40 000 à 100 000 $/kg "
                                "pour le « beurre » : ce chiffre correspond en réalité à l'absolue.")}],
        "rarity": {"level": "très élevée", "yield_kg_raw_per_kg": 500,
                   "text": "≈ 500 kg de rhizome séché (≈ 1,5 t de rhizome frais) pour 1 kg de beurre. Production mondiale de l'ordre de 200 kg par an.",
                   "sources": [S_SCENTREE_IRIS, S_PP_ORRIS]},
        "producers": [{"country": "Italie / France (extraction)", "share": 0.6}, {"country": "Maroc", "share": 0.25},
                      {"country": "Chine", "share": 0.15}],
        "producers_text": "Extraction concentrée chez quelques maisons françaises et italiennes. Parts indicatives (estimation du site).",
        "producers_sources": [S_SCENTREE_IRIS, S_SITE],
    },
    "iris-absolue": {
        "name": "Iris : absolue d'iris (60 à 80 % d'irones)", "family": "iris", "form": "extrait",
        "description": ("Obtenue en lavant le beurre à l'alcool pour en retirer les acides gras : 60 à 80 % d'irones. "
                        "L'une des matières les plus chères de la parfumerie."),
        "bounds": [15000, 200000],
        "bounds_why": "Rendement d'environ 0,04 % : 2 500 kg de rhizome séché, ou 5 kg de beurre, pour 1 kg d'absolue.",
        "ranges": [{"from": "2024-01", "to": "2026-12", "lo": 40000, "hi": 100000, "cur": "EUR",
                    "sources": [S_SCENTREE_IRIS, S_SCENTO_IRIS, S_FRATER_IRIS, S_PP_PRICES],
                    "comment": ("ScenTree : 40 000 à 50 000 €/kg ; Scento : environ 92 000 à 100 000 €/kg ; "
                                "Fraterworks : « bien au-delà de 100 000 $/kg ». Les écarts reflètent la teneur en irones.")}],
        "rarity": {"level": "très élevée", "yield_kg_raw_per_kg": 2500,
                   "text": "≈ 2 500 kg de rhizome séché pour 1 kg d'absolue.", "sources": [S_SCENTREE_IRIS]},
        "producers": [{"country": "France / Italie (extraction)", "share": 0.8}, {"country": "Autres", "share": 0.2}],
        "producers_text": "Quelques extracteurs seulement. Parts indicatives (estimation du site).",
        "producers_sources": [S_SITE],
    },
    # Ce que les douanes appellent « huile d'iris » : beurre, absolue, mais aussi résinoïde et dilutions.
    "iris-code-douanier": {
        "name": "Iris : tout extrait (code douanier « huiles d'iris »)", "family": "iris", "form": "code douanier",
        "description": ("Le code douanier mélange le beurre, l'absolue et des formes diluées ou moins concentrées "
                        "(résinoïde, beurre coupé). Le rhizome séché, lui, relève d'un autre code (plantes)."),
        "bounds": [300, 200000],
        "bounds_why": ("Même l'extrait d'iris le moins concentré (résinoïde, rendement 3 à 4 %) demande 25 à 35 kg de "
                       "rhizome séché par kilo. En dessous de 300 €/kg, il ne peut pas s'agir d'un extrait d'iris : "
                       "erreur de déclaration, autre produit, ou parfum de synthèse « note iris »."),
        "ranges": [],
        "children": ["iris-rhizome", "iris-beurre", "iris-absolue"],
    },
    # ----- Autres matières de luxe -----
    "rose-huile": {
        "name": "Rose : huile essentielle (Rosa damascena)", "family": "rose", "form": "huile essentielle",
        "description": "Distillée à la vapeur à partir des pétales, surtout en Bulgarie et en Turquie.",
        "bounds": [800, 30000],
        "bounds_why": ("Il faut environ 1 t de pétales (3 à 4 t les mauvaises années) pour 1 kg d'huile, et encore "
                       "~400 kg pour 1 kg de concrète (rendement ~0,25 %, estimation du site), déclarée sous le même code. "
                       "En dessous de 800 €/kg, il s'agit de rose reconstituée, diluée ou d'une autre matière."),
        "ranges": [{"from": "2024-01", "to": "2026-12", "lo": 6000, "hi": 14000, "cur": "EUR",
                    "sources": [S_ULTRA, S_BNR_ROSE],
                    "comment": "Ultra International : 12 750 $/kg pour la Bulgarie (été 2026), 9 000 $/kg pour l'Azerbaïdjan (printemps 2026). BNR : 5 000 à 6 000 €/kg (années précédentes)."}],
        "rarity": {"level": "très élevée", "yield_kg_raw_per_kg": 1000,
                   "text": "≈ 1 t de pétales cueillis à la main pour 1 kg d'huile ; la Bulgarie produit 2,5 à 4,5 t d'huile par an.",
                   "sources": [S_BNR_ROSE, S_BTA_ROSE]},
        "producers": [{"country": "Bulgarie", "share": 0.5}, {"country": "Turquie", "share": 0.4}, {"country": "Autres", "share": 0.1}],
        "producers_text": "Bulgarie et Turquie dominent la production d'huile de rose de Damas (parts indicatives, estimation du site).",
        "producers_sources": [S_BTA_ROSE, S_SITE],
    },
    "rose-absolue": {
        "name": "Rose : absolue (Rosa centifolia, Grasse)", "family": "rose", "form": "absolue",
        "description": "Extraite au solvant, à partir des pétales de rose centifolia (Grasse, Maroc).",
        "bounds": [800, 30000],
        "ranges": [{"from": "2025-01", "to": "2026-12", "lo": 7000, "hi": 14000, "cur": "EUR",
                    "sources": [S_PP_PRICES], "comment": "8 000 à 15 000 $/kg pour la centifolia de Grasse."}],
    },
    "jasmin-absolue": {
        "name": "Jasmin : absolue (grandiflorum, sambac)", "family": "jasmin", "form": "absolue",
        "description": "Extraite au solvant des fleurs, cueillies à la main la nuit (Inde, Égypte, Grasse).",
        "bounds": [200, 30000],
        "bounds_why": "Il faut environ 700 kg de fleurs pour 1 kg d'absolue ; la concrète, moins chère, reste au-dessus de 200 €/kg.",
        "ranges": [{"from": "2025-01", "to": "2026-12", "lo": 2800, "hi": 14000, "cur": "EUR",
                    "sources": [S_ULTRA, S_PP_PRICES],
                    "comment": "Inde : 3 300 à 3 900 $/kg ; Égypte : 3 100 à 3 600 $/kg (Ultra International, 2025-2026) ; Grasse : 6 000 à 15 000 $/kg."}],
        "rarity": {"level": "élevée", "text": "Cueillette manuelle de nuit, très exigeante en main-d'œuvre.", "sources": [S_PP_PRICES]},
        "producers": [{"country": "Inde", "share": 0.5}, {"country": "Égypte", "share": 0.4}, {"country": "Autres", "share": 0.1}],
        "producers_text": "Inde et Égypte dominent (parts indicatives, estimation du site).", "producers_sources": [S_SITE],
    },
    "santal-album": {
        "name": "Santal : huile de Santalum album (Inde)", "family": "santal", "form": "huile essentielle",
        "bounds": [500, 10000],
        "ranges": [{"from": "2025-01", "to": "2026-12", "lo": 1600, "hi": 4500, "cur": "EUR", "sources": [S_PP_PRICES],
                    "comment": "2 000 à 5 000 $/kg (Mysore) ; repère officiel indien vers 1 750 $/kg."}],
        "rarity": {"level": "très élevée", "text": "Arbres de plusieurs décennies, exploitation très réglementée en Inde.", "sources": [S_PP_PRICES]},
    },
    "santal-spicatum": {
        "name": "Santal : huile de Santalum spicatum (Australie)", "family": "santal", "form": "huile essentielle",
        "bounds": [300, 6000],
        "ranges": [{"from": "2025-01", "to": "2026-12", "lo": 900, "hi": 1900, "cur": "EUR", "sources": [S_ULTRA, S_PP_PRICES],
                    "comment": "1 200 $/kg (Ultra International, printemps 2026) ; 1 000 à 2 000 $/kg (Première Peau)."}],
    },
    "santal-code-douanier": {
        "name": "Santal et amyris (code douanier américain « huiles de santal »)", "family": "santal", "form": "code douanier",
        "description": ("Le code mélange le vrai santal (Australie, Inde, plusieurs centaines à milliers d'euros le kilo) "
                        "et l'amyris des Antilles, une huile bon marché d'un autre arbre."),
        "bounds": [5, 10000], "ranges": [], "children": ["santal-album", "santal-spicatum", "amyris"],
    },
    "amyris": {
        "name": "Amyris (« santal des Antilles »)", "family": "santal", "form": "huile essentielle",
        "bounds": [5, 300], "ranges": [],
        "description": "Huile bon marché d'un autre arbre (Amyris balsamifera), déclarée sous le même code que le santal aux États-Unis.",
    },
    "vanille-gousses": {
        "name": "Vanille : gousses préparées", "family": "vanille", "form": "épice",
        "bounds": [8, 800],
        "bounds_why": "Le prix a varié de ~20 $/kg (2014, 2025) à ~600 $/kg (2018) : les bornes couvrent tout cet historique.",
        "ranges": [{"from": "2025-07", "to": "2026-12", "lo": 25, "hi": 75, "cur": "EUR", "sources": [S_BCM_VANILLE],
                    "comment": "Prix moyen à l'export de Madagascar : 38 $/kg (4e trim. 2025) ; vanille noire 50 à 70 $/kg (1er sem. 2026)."}],
        "rarity": {"level": "moyenne", "text": "Pollinisation manuelle, 9 mois de maturation puis plusieurs mois de préparation.", "sources": [S_FOODNAV]},
        "producers": [{"country": "Madagascar", "share": 0.8}, {"country": "Autres", "share": 0.2}],
        "producers_text": "Madagascar produit plus de 80 % de la vanille mondiale.", "producers_sources": [S_FOODNAV],
    },
    "patchouli": {
        "name": "Patchouli : huile essentielle", "family": "patchouli", "form": "huile essentielle",
        "bounds": [10, 400],
        "ranges": [{"from": "2024-07", "to": "2026-12", "lo": 45, "hi": 210, "cur": "EUR", "sources": [S_ULTRA, S_REPUBLIC_PATCH],
                    "comment": "200 à 225 $/kg à l'automne 2024, 79 $/kg à l'été 2026 (Ultra International)."}],
        "producers": [{"country": "Indonésie", "share": 0.8}, {"country": "Autres", "share": 0.2}],
        "producers_text": "L'Indonésie fournit environ 80 % du patchouli mondial.", "producers_sources": [S_REPUBLIC_PATCH],
    },
    "vetiver": {
        "name": "Vétiver : huile essentielle", "family": "vetiver", "form": "huile essentielle",
        "bounds": [40, 1200],
        "ranges": [{"from": "2025-07", "to": "2026-12", "lo": 250, "hi": 550, "cur": "EUR", "sources": [S_ULTRA],
                    "comment": "Haïti : 550 $/kg (automne 2025) ; Inde : 325 à 380 $/kg (2025-2026)."}],
        "producers": [{"country": "Haïti", "share": 0.5}, {"country": "Autres", "share": 0.5}],
        "producers_text": "Haïti produit environ la moitié de l'huile de vétiver mondiale.", "producers_sources": [S_PP_VETIVER],
    },
    "ylang": {
        "name": "Ylang-ylang : huile essentielle", "family": "ylang", "form": "huile essentielle",
        "bounds": [20, 700], "ranges": [],
        "producers": [{"country": "Comores", "share": 0.6}, {"country": "Madagascar et Mayotte", "share": 0.4}],
        "producers_text": "Les Comores produisent 50 à 70 % de l'ylang-ylang mondial.", "producers_sources": [S_RIO_YLANG],
    },
    "safran": {
        "name": "Safran : stigmates séchés (Crocus sativus)", "family": "safran", "form": "épice",
        "description": ("Les trois stigmates rouges de la fleur de crocus, cueillis et séchés à la main. Utilisé en "
                        "parfumerie pour ses notes cuirées et miellées (safranal), en absolue ou recomposé."),
        "bounds": [150, 60000],
        "bounds_why": ("Il faut environ 150 000 fleurs, cueillies et émondées à la main, pour 1 kg de safran sec. Même "
                       "dans les pays où la main-d'œuvre coûte le moins, un prix sous 150 €/kg ne peut pas être du safran "
                       "pur : déchets de fleur (style jaune), carthame ou safran coupé."),
        "ranges": [{"from": "2026-01", "to": "2026-12", "lo": 790, "hi": 1300, "cur": "EUR",
                    "sources": [S_CB_SAFRAN],
                    "comment": ("Safran iranien en vrac, FOB Téhéran : 790 €/kg (« bunch ») à 1 110 €/kg (« negin ») en "
                                "décembre 2026, contre 970 à 1 300 €/kg avant la récolte. Les safrans AOP européens "
                                "(Italie, Espagne) se vendent bien plus cher, mais en très petites quantités.")}],
        "rarity": {"level": "très élevée", "yield_kg_raw_per_kg": 150000,
                   "text": "≈ 150 000 fleurs pour 1 kg de safran sec ; production mondiale d'environ 300 t par an.",
                   "sources": [S_SOLE_SAFRAN]},
        "producers": [{"country": "Iran", "share": 0.9}, {"country": "Autres (Afghanistan, Inde, Espagne…)", "share": 0.1}],
        "producers_text": "L'Iran produit environ 90 % du safran mondial.", "producers_sources": [S_SOLE_SAFRAN, S_CB_SAFRAN],
    },
}

# Bornes larges pour les autres matières (estimation du site, sans fourchette de marché publique fiable).
_SIMPLE = {
    "cardamome": ("Cardamome verte (graines)", [2, 90]), "girofle": ("Clou de girofle", [1, 30]),
    "muscade": ("Noix de muscade", [1, 40]), "macis": ("Macis", [2, 60]),
    "orange-huile": ("Huile d'orange", [1, 45]), "citron-huile": ("Huile de citron", [3, 120]),
    "menthe-poivree": ("Huile de menthe poivrée", [5, 150]), "menthe-champs": ("Huile de menthe des champs", [4, 100]),
    "vanilline": ("Vanilline (synthèse et bio-vanilline)", [4, 1000]),
    "resinoides": ("Résinoïdes", [2, 600]), "geranium": ("Huile de géranium", [15, 500]),
    "lavande": ("Huile de lavande et lavandin", [8, 250]), "bergamote": ("Huile de bergamote", [15, 350]),
    "petitgrain": ("Huile de petit-grain", [5, 250]), "romarin": ("Huile de romarin", [4, 150]),
    "cedre": ("Huile de bois de cèdre", [3, 400]), "citronnelle": ("Huile de citronnelle", [3, 80]),
    "girofle-huile": ("Huile de clou de girofle", [4, 120]), "muscade-huile": ("Huile de muscade", [10, 250]),
    "huiles-diverses": ("Huiles essentielles diverses", [3, 30000]),
    "menthol": ("Menthol (naturel ou de synthèse)", [3, 150]), "lime-huile": ("Huile de lime (citron vert)", [5, 300]),
    "eucalyptus-huile": ("Huile d'eucalyptus", [2, 100]), "bois-de-rose-huile": ("Huile de bois de rose", [30, 3000]),
}
for _k, (_n, _b) in _SIMPLE.items():
    PRODUCTS.setdefault(_k, {"name": _n, "family": _k, "form": "", "bounds": _b, "ranges": [],
                             "bounds_why": "Borne large fixée par le site : bien au-delà des prix historiques connus de cette matière."})

PRODUCTS["vanilline"]["bounds_why"] = ("La vanilline de synthèse vaut 8 à 20 $/kg, mais la bio-vanilline (issue d'acide férulique) "
                                       "partage le même code et dépasse plusieurs centaines de dollars le kilo.")
PRODUCTS["huiles-diverses"]["bounds_why"] = "Code fourre-tout (« autres huiles essentielles ») : seule une borne basse a du sens."

# Correspondance série → produit. `mixed` : le code douanier regroupe des produits de prix très différents.
# `origins` : produit attendu selon le pays d'origine (libellé tel qu'affiché dans la série).
SERIES = {
    "vanille": {"product": "vanille-gousses"}, "us-vanille": {"product": "vanille-gousses"},
    "export-vanille-madagascar": {"product": "vanille-gousses"}, "miroir-vanille-madagascar": {"product": "vanille-gousses"},
    "ue-vanille-madagascar": {"product": "vanille-gousses"}, "us-vanille-madagascar": {"product": "vanille-gousses"},
    "vanilline": {"product": "vanilline"}, "us-vanilline": {"product": "vanilline"},
    "export-vanilline-chine": {"product": "vanilline"}, "miroir-vanilline-chine": {"product": "vanilline"},
    "ue-vanilline-chine": {"product": "vanilline"}, "us-vanilline-chine": {"product": "vanilline"},
    "orange": {"product": "orange-huile"}, "us-orange": {"product": "orange-huile"}, "export-orange-bresil": {"product": "orange-huile"},
    "citron": {"product": "citron-huile"}, "us-citron": {"product": "citron-huile"},
    "export-citron-argentine": {"product": "citron-huile"}, "miroir-citron-argentine": {"product": "citron-huile"},
    "ue-citron-argentine": {"product": "citron-huile"}, "us-citron-argentine": {"product": "citron-huile"},
    "rose": {"product": "rose-huile", "mixed": True}, "us-rose": {"product": "rose-huile", "mixed": True},
    "menthe-poivree": {"product": "menthe-poivree"}, "us-menthe-poivree": {"product": "menthe-poivree"},
    "export-menthe-poivree-inde": {"product": "menthe-poivree"},
    "menthes": {"product": "menthe-champs"}, "us-menthe-champs": {"product": "menthe-champs"},
    "export-menthes-inde": {"product": "menthe-champs"},
    "girofle-ylang": {"product": "huiles-diverses", "mixed": True}, "ue-ylang-comores": {"product": "ylang"},
    "resinoides": {"product": "resinoides", "mixed": True}, "us-resinoides": {"product": "resinoides", "mixed": True},
    "cardamome": {"product": "cardamome"}, "us-cardamome": {"product": "cardamome"}, "cardamome-encheres": {"product": "cardamome"},
    "export-cardamome-guatemala": {"product": "cardamome"}, "export-cardamome-inde": {"product": "cardamome"},
    "girofle": {"product": "girofle"}, "us-clou-girofle": {"product": "girofle"}, "girofle-cochin": {"product": "girofle"},
    "export-girofle-indonesie": {"product": "girofle"}, "export-girofle-madagascar": {"product": "girofle"},
    "miroir-girofle-madagascar": {"product": "girofle"}, "ue-girofle-madagascar": {"product": "girofle"},
    "us-girofle-madagascar": {"product": "girofle"},
    "muscade": {"product": "muscade"}, "us-noix-muscade": {"product": "muscade"}, "muscade-cochin": {"product": "muscade"},
    "export-muscade-indonesie": {"product": "muscade"},
    "macis": {"product": "macis"}, "us-macis": {"product": "macis"}, "macis-cochin": {"product": "macis"},
    "export-macis-indonesie": {"product": "macis"},
    "safran": {"product": "safran", "mixed": True}, "us-safran": {"product": "safran", "mixed": True},
    "export-safran-iran": {"product": "safran"}, "miroir-safran-iran": {"product": "safran"},
    "ue-safran-iran": {"product": "safran"}, "export-safran-espagne": {"product": "safran", "mixed": True},
    "us-patchouli": {"product": "patchouli"}, "us-patchouli-indonesie": {"product": "patchouli"},
    "export-huiles-indonesie": {"product": "huiles-diverses", "mixed": True},
    "miroir-patchouli-indonesie": {"product": "huiles-diverses", "mixed": True},
    "us-vetiver": {"product": "vetiver"}, "us-vetiver-haiti": {"product": "vetiver"},
    "miroir-vetiver-haiti": {"product": "huiles-diverses", "mixed": True},
    "us-ylang": {"product": "ylang"}, "us-ylang-comores": {"product": "ylang"},
    "export-huiles-comores": {"product": "huiles-diverses", "mixed": True},
    "miroir-ylang-comores": {"product": "huiles-diverses", "mixed": True},
    "export-huiles-bulgarie": {"product": "huiles-diverses", "mixed": True},
    "us-jasmin": {"product": "jasmin-absolue", "mixed": True},
    "us-santal": {"product": "santal-code-douanier", "mixed": True,
                  "origins": {"Australie": "santal-spicatum", "Inde": "santal-album", "Nouvelle-Calédonie": "santal-spicatum",
                              "République dominicaine": "amyris", "Haïti": "amyris"}},
    "us-iris": {"product": "iris-code-douanier", "mixed": True},
    "us-geranium": {"product": "geranium"}, "us-lavande": {"product": "lavande"}, "us-bergamote": {"product": "bergamote"},
    "us-petitgrain": {"product": "petitgrain"}, "us-romarin": {"product": "romarin"}, "us-cedre": {"product": "cedre"},
    "us-citronnelle": {"product": "citronnelle"}, "us-girofle": {"product": "girofle-huile"}, "us-muscade": {"product": "muscade-huile"},
}

SERIES.update({
    "menthol": {"product": "menthol"}, "us-menthol": {"product": "menthol"},
    "export-menthol-inde": {"product": "menthol"}, "export-menthol-chine": {"product": "menthol"},
    "export-vanille-indonesie": {"product": "vanille-gousses"},
    "export-huiles-chine": {"product": "huiles-diverses", "mixed": True},
    "bresil-orange": {"product": "orange-huile"}, "bresil-lime": {"product": "lime-huile"},
    "bresil-eucalyptus": {"product": "eucalyptus-huile"}, "bresil-bois-de-rose": {"product": "bois-de-rose-huile"},
})
# Pays-ports (Pays-Bas, Espagne, Royaume-Uni) : même produit que la série de l'UE pour la même matière.
for _p in ("nl", "es", "uk"):
    for _m in ("vanille", "vanilline", "orange", "citron", "rose", "menthe-poivree", "menthes", "girofle-ylang",
               "resinoides", "cardamome", "girofle", "muscade", "macis", "safran", "menthol"):
        SERIES[f"{_p}-{_m}"] = {k: v for k, v in SERIES[_m].items() if k != "origins"}

# Séries qui gagnent à être recalculées sans les origines dont le prix est impossible pour le produit.
# (Le santal n'en fait pas partie : l'amyris bon marché est un vrai produit, il faut regarder les origines.)
CORRECT_TOTAL = {"us-iris", "us-rose", "rose", "us-jasmin", "safran", "us-safran"}

FAMILIES = {
    "iris": "Iris", "rose": "Rose", "jasmin": "Jasmin", "santal": "Santal", "vanille": "Vanille",
    "patchouli": "Patchouli", "vetiver": "Vétiver", "ylang": "Ylang-ylang", "safran": "Safran",
}
