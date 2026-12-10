"""Liste des matières premières suivies et de leurs codes douaniers.

Les codes sont ceux de la nomenclature combinée (NC) utilisée par Eurostat Comext :
6 chiffres = sous-position du Système harmonisé, 8 chiffres = détail européen.
Quand plusieurs codes sont listés, leurs valeurs et quantités sont additionnées.
Certains codes ont changé en 2012 (ex. vanille 090500 -> 090510) : on liste l'ancien et le nouveau,
qui ne se chevauchent pas dans le temps.

Matières écartées faute de code douanier fiable depuis 2007 : lavande/lavandin, géranium, jasmin,
vétiver, bergamote, lime. Leurs huiles « naturelles » (non déterpénées) sont regroupées avec
d'autres huiles dans un code fourre-tout. Il faudra d'autres sources pour elles.
"""

MATERIALS = [
    {
        "id": "vanille",
        "name": "Vanille (gousses)",
        "category": "Épices et gousses",
        "codes": ["090510", "090500"],
        "note": (
            "Gousses entières, venant en très grande majorité de Madagascar. "
            "Ce prix est la moyenne de toute la vanille importée par l'Europe, toutes qualités confondues : "
            "il est en général plus bas que les prix cités par les négociants ou la presse, "
            "qui portent souvent sur la vanille de belle qualité. "
            "Les importations d'un mois reflétant des contrats signés plus tôt, "
            "les pics y apparaissent aussi plus tard et moins hauts."
        ),
    },
    {
        "id": "vanilline",
        "name": "Vanilline (synthèse)",
        "category": "Molécules de synthèse",
        "codes": ["291241"],
        "note": "Molécule de synthèse, utile pour comparer avec la vanille naturelle.",
    },
    {
        "id": "orange",
        "name": "Huile essentielle d'orange",
        "category": "Agrumes",
        "codes": ["330112"],
        "note": "Orange douce et amère, hors néroli (fleur d'oranger).",
    },
    {
        "id": "citron",
        "name": "Huile essentielle de citron",
        "category": "Agrumes",
        "codes": ["330113"],
    },
    {
        "id": "rose",
        "name": "Rose (huile, concrète, absolue)",
        "category": "Fleurs et feuilles",
        "codes": ["33012942"],
        "note": "Code européen à 8 chiffres (huile de rose non déterpénée), créé en 2022 : pas d'historique avant.",
    },
    {
        "id": "menthe-poivree",
        "name": "Huile essentielle de menthe poivrée",
        "category": "Menthes",
        "codes": ["330124"],
    },
    {
        "id": "menthes",
        "name": "Autres huiles de menthe (dont menthe des champs)",
        "category": "Menthes",
        "codes": ["330125"],
        "note": "Inclut la menthe des champs (Mentha arvensis), cotée en Inde sous le nom « mentha oil ».",
    },
    {
        "id": "girofle-ylang",
        "name": "Girofle, niaouli et ylang-ylang (huiles)",
        "category": "Fleurs et feuilles",
        "codes": ["33012911", "33012931"],
        "note": "Les douanes regroupent ces trois huiles : le prix moyen mélange des produits différents.",
    },
    {
        "id": "resinoides",
        "name": "Résinoïdes (benjoin, labdanum, oliban…)",
        "category": "Résines",
        "codes": ["330130"],
    },
    {
        "id": "cardamome",
        "name": "Cardamome (graines)",
        "category": "Épices et gousses",
        "codes": ["090831", "090830"],
    },
    {
        "id": "girofle",
        "name": "Clou de girofle",
        "category": "Épices et gousses",
        "codes": ["090710", "090700"],
    },
    {
        "id": "muscade",
        "name": "Noix de muscade",
        "category": "Épices et gousses",
        "codes": ["090811", "090810"],
    },
    {
        "id": "macis",
        "name": "Macis (fleur de muscade)",
        "category": "Épices et gousses",
        "codes": ["090821", "090820"],
    },
]

# Huiles suivies grâce aux douanes américaines (codes HTS d'importation à 10 chiffres).
# Les codes sans données sont simplement ignorés ; la liste complète des codes trouvés
# est enregistrée dans data/census/codes_3301.csv à chaque mise à jour.
US_MATERIALS = [
    {"id": "us-patchouli", "name": "Huile essentielle de patchouli", "codes": ["3301295129"]},
    {"id": "us-rose", "name": "Huile essentielle de rose", "codes": ["3301295135"],
     "note": ("Ce code mélange des huiles de rose très chères (plusieurs milliers de dollars le kilo) et des produits beaucoup moins chers déclarés sous le même code. La moyenne toutes origines est donc trompeuse : comparez plutôt les pays d'origine dans le graphique (France, Turquie, Bulgarie…).")},
    {"id": "us-romarin", "name": "Huile essentielle de romarin", "codes": ["3301295137"]},
    {"id": "us-santal", "name": "Huile essentielle de santal", "codes": ["3301295139"],
     "note": ("Deux produits très différents partagent ce code : le santal d'Australie (environ 900 $/kg) et l'« amyris », souvent appelé santal des Antilles, venu surtout de République dominicaine (environ 40 $/kg). Comparez les pays d'origine plutôt que la moyenne.")},
    {"id": "us-vetiver", "name": "Huile essentielle de vétiver", "codes": ["3301295142"]},
    {"id": "us-ylang", "name": "Huile essentielle d'ylang-ylang (et cananga)", "codes": ["3301295143"]},
    {"id": "us-geranium", "name": "Huile essentielle de géranium", "codes": ["3301295116"]},
    {"id": "us-jasmin", "name": "Jasmin (huile, absolue)", "codes": ["3301295117"],
     "note": ("Prix très variable d'un mois à l'autre : ce code mélange des absolues de jasmin "
              "(plusieurs milliers de dollars le kilo) et des produits bien moins chers. "
              "Regardez la tendance sur plusieurs mois plutôt que la variation d'un mois.")},
    {"id": "us-lavande", "name": "Huile essentielle de lavande et lavandin", "codes": ["3301295118"]},
    {"id": "us-bergamote", "name": "Huile essentielle de bergamote", "codes": ["3301195110"]},
    {"id": "us-petitgrain", "name": "Huile essentielle de petit-grain", "codes": ["3301295133"]},
    {"id": "us-iris", "name": "Iris : extraits (beurre, absolue)", "codes": ["3301292000"],
     "note": ("Ce code « huiles d'iris » regroupe le beurre d'iris (10 à 20 % d'irones, de l'ordre de 10 000 à 15 000 €/kg), "
              "l'absolue (60 à 80 % d'irones, 40 000 à 100 000 €/kg) et des formes diluées. Le rhizome séché n'en fait pas partie. "
              "Des volumes importants y sont aussi déclarés à 1 à 5 $/kg, surtout depuis la Chine : à ce prix, ce ne peut pas être un "
              "extrait d'iris. La moyenne affichée est recalculée sans ces déclarations ; la moyenne brute reste visible en pointillés.")},
    {"id": "us-cedre", "name": "Huile essentielle de bois de cèdre", "codes": ["3301295109"]},
    {"id": "us-girofle", "name": "Huile essentielle de clou de girofle", "codes": ["3301295113"]},
    {"id": "us-muscade", "name": "Huile essentielle de muscade", "codes": ["3301295125"]},
    {"id": "us-citronnelle", "name": "Huile essentielle de citronnelle", "codes": ["3301295111"]},
    {"id": "us-menthe-champs", "name": "Huile de menthe des champs (Mentha arvensis)", "codes": ["3301250010"]},
    # Équivalents américains de matières suivies en Europe, pour comparer les sources
    {"id": "us-orange", "name": "Huile essentielle d'orange", "codes": ["3301120000"]},
    {"id": "us-citron", "name": "Huile essentielle de citron", "codes": ["3301130000"]},
    {"id": "us-menthe-poivree", "name": "Huile essentielle de menthe poivrée", "codes": ["3301240000"]},
    {"id": "us-resinoides", "name": "Résinoïdes", "codes": ["3301300000"]},
    {"id": "us-vanille", "name": "Vanille (gousses)", "codes": ["0905100000"], "category": "Épices et gousses (importations des États-Unis)",
     "note": "Gousses entières, non broyées."},
    {"id": "us-cardamome", "name": "Cardamome (graines)", "codes": ["0908310000"], "category": "Épices et gousses (importations des États-Unis)"},
    {"id": "us-clou-girofle", "name": "Clou de girofle", "codes": ["0907100000"], "category": "Épices et gousses (importations des États-Unis)"},
    {"id": "us-noix-muscade", "name": "Noix de muscade", "codes": ["0908110000"], "category": "Épices et gousses (importations des États-Unis)"},
    {"id": "us-macis", "name": "Macis (fleur de muscade)", "codes": ["0908210000"], "category": "Épices et gousses (importations des États-Unis)"},
    {"id": "us-vanilline", "name": "Vanilline (synthèse)", "codes": ["2912410000"], "category": "Molécules de synthèse (importations des États-Unis)"},
]

# Même matière suivie par plusieurs sources : une page de comparaison par entrée.
COMPARISONS = [
    {"id": "vanille", "name": "Vanille (gousses)", "series": ["vanille", "us-vanille"]},
    {"id": "cardamome", "name": "Cardamome", "series": ["cardamome", "us-cardamome", "cardamome-encheres"]},
    {"id": "girofle", "name": "Clou de girofle", "series": ["girofle", "us-clou-girofle", "girofle-cochin"]},
    {"id": "muscade", "name": "Noix de muscade", "series": ["muscade", "us-noix-muscade", "muscade-cochin"]},
    {"id": "macis", "name": "Macis", "series": ["macis", "us-macis", "macis-cochin"]},
    {"id": "vanilline", "name": "Vanilline", "series": ["vanilline", "us-vanilline"]},
    {"id": "orange", "name": "Huile essentielle d'orange", "series": ["orange", "us-orange"]},
    {"id": "citron", "name": "Huile essentielle de citron", "series": ["citron", "us-citron"]},
    {"id": "menthe-poivree", "name": "Huile de menthe poivrée", "series": ["menthe-poivree", "us-menthe-poivree"]},
    {"id": "menthe-champs", "name": "Menthe des champs (et autres menthes)", "series": ["menthes", "us-menthe-champs"]},
    {"id": "rose", "name": "Huile de rose", "series": ["rose", "us-rose"]},
    {"id": "resinoides", "name": "Résinoïdes", "series": ["resinoides", "us-resinoides"]},
]

US_CATEGORY = "Huiles essentielles (importations des États-Unis)"
US_NOTE = ("Prix moyen des importations des États-Unis (valeur en douane ÷ poids), toutes origines et qualités confondues. "
           "Les douanes américaines distinguent cette huile, contrairement aux douanes européennes.")

# Prix de gros quotidiens relevés par le Spices Board sur le marché de Cochin (Inde).
# grades : qualités retenues (None = toutes) ; plusieurs relevés le même jour sont ramenés à leur médiane.
INDIA_MARKETS = [
    {"id": "girofle-cochin", "name": "Clou de girofle : marché de Cochin (Inde)", "spice": "Clove", "grades": None},
    {"id": "muscade-cochin", "name": "Noix de muscade sans coque : marché de Cochin (Inde)", "spice": "Nutmeg", "grades": ["Without Shell"]},
    {"id": "macis-cochin", "name": "Macis rouge : marché de Cochin (Inde)", "spice": "Mace", "grades": ["Red"]},
]

# Exportations des pays producteurs (UN Comtrade), prix moyen FOB à l'export.
# freq : M (mensuel) quand le pays publie des données mensuelles, sinon A (annuel).
COMTRADE_CATEGORY = "Exportations des pays producteurs"
COMTRADE = [
    {"id": "export-vanille-madagascar", "name": "Vanille exportée par Madagascar", "reporter": 450, "codes": ["0905"], "freq": "A"},
    {"id": "export-girofle-madagascar", "name": "Clou de girofle exporté par Madagascar", "reporter": 450, "codes": ["0907"], "freq": "A"},
    {"id": "export-girofle-indonesie", "name": "Clou de girofle exporté par l'Indonésie", "reporter": 360, "codes": ["0907"], "freq": "M"},
    {"id": "export-muscade-indonesie", "name": "Noix de muscade exportée par l'Indonésie", "reporter": 360, "codes": ["090811", "090810"], "freq": "M"},
    {"id": "export-macis-indonesie", "name": "Macis exporté par l'Indonésie", "reporter": 360, "codes": ["090821", "090820"], "freq": "M"},
    {"id": "export-cardamome-guatemala", "name": "Cardamome exportée par le Guatemala", "reporter": 320, "codes": ["090831", "090830"], "freq": "M"},
    {"id": "export-cardamome-inde", "name": "Cardamome exportée par l'Inde", "reporter": 699, "codes": ["090831", "090830"], "freq": "M"},
    {"id": "export-huiles-indonesie", "name": "Huiles essentielles exportées par l'Indonésie (surtout patchouli)", "reporter": 360, "codes": ["330129"], "freq": "M",
     "note": "Code 330129 « autres huiles essentielles » : pour l'Indonésie, il s'agit surtout de patchouli, mais aussi de clou de girofle (feuilles), citronnelle, vétiver ou cananga."},
    {"id": "export-huiles-bulgarie", "name": "Huiles essentielles exportées par la Bulgarie (rose, lavande)", "reporter": 100, "codes": ["330129"], "freq": "M",
     "note": "Code 330129 « autres huiles essentielles » : pour la Bulgarie, surtout de l'huile de rose (très chère) et de l'huile de lavande (bien moins chère). Le prix moyen dépend donc beaucoup de la part de chacune selon les mois."},
    {"id": "export-huiles-comores", "name": "Huiles essentielles exportées par les Comores (surtout ylang-ylang)", "reporter": 174, "codes": ["330129"], "freq": "A",
     "note": "Code 330129 « autres huiles essentielles » : pour les Comores, essentiellement de l'ylang-ylang."},
    {"id": "export-orange-bresil", "name": "Huile essentielle d'orange exportée par le Brésil", "reporter": 76, "codes": ["330112"], "freq": "M"},
    {"id": "export-citron-argentine", "name": "Huile essentielle de citron exportée par l'Argentine", "reporter": 32, "codes": ["330113"], "freq": "A"},
    {"id": "export-menthe-poivree-inde", "name": "Huile de menthe poivrée exportée par l'Inde", "reporter": 699, "codes": ["330124"], "freq": "M"},
    {"id": "export-menthes-inde", "name": "Autres huiles de menthe exportées par l'Inde (menthe des champs)", "reporter": 699, "codes": ["330125"], "freq": "M"},
    {"id": "export-vanilline-chine", "name": "Vanilline exportée par la Chine", "reporter": 156, "codes": ["291241"], "freq": "A"},
]
COMTRADE_NOTE = ("Prix moyen à l'export déclaré par le pays producteur (valeur FOB ÷ poids net), toutes qualités et "
                 "destinations confondues, calculé à partir des données UN Comtrade. C'est le prix au départ du pays, "
                 "avant transport et droits d'entrée.")

_EXTRA = {
    "vanille": ["export-vanille-madagascar"],
    "cardamome": ["export-cardamome-guatemala", "export-cardamome-inde"],
    "girofle": ["export-girofle-indonesie", "export-girofle-madagascar"],
    "muscade": ["export-muscade-indonesie"],
    "macis": ["export-macis-indonesie"],
    "vanilline": ["export-vanilline-chine"],
    "orange": ["export-orange-bresil"],
    "citron": ["export-citron-argentine"],
    "menthe-poivree": ["export-menthe-poivree-inde"],
    "menthe-champs": ["export-menthes-inde"],
    "rose": ["export-huiles-bulgarie"],
}
for _c in COMPARISONS:
    _c["series"] += _EXTRA.get(_c["id"], [])
COMPARISONS += [
    {"id": "patchouli", "name": "Patchouli", "series": ["us-patchouli", "export-huiles-indonesie"]},
    {"id": "ylang", "name": "Ylang-ylang", "series": ["us-ylang", "export-huiles-comores"]},
]

# Prix par pays d'origine. Pour chaque origine :
# - miroir : importations déclarées chaque mois par tous les pays acheteurs (Comtrade) ;
# - eu / us : la même origine dans les importations de l'UE (code pays Eurostat) et des États-Unis (code Census) ;
# - export : les exportations déclarées par le pays lui-même, quand elles existent.
ORIGIN_CATEGORY = "Prix par pays d'origine"
ORIGINS = [
    {"id": "vanille-madagascar", "name": "Vanille de Madagascar", "partner": 450, "codes": ["0905"],
     "eu": ("vanille", "MG"), "us": ("us-vanille", "7880"), "export": "export-vanille-madagascar"},
    {"id": "girofle-madagascar", "name": "Clou de girofle de Madagascar", "partner": 450, "codes": ["0907"],
     "eu": ("girofle", "MG"), "us": ("us-clou-girofle", "7880"), "export": "export-girofle-madagascar"},
    {"id": "ylang-comores", "name": "Huiles essentielles des Comores (ylang-ylang)", "partner": 174, "codes": ["330129"],
     "eu": ("girofle-ylang", "KM"), "us": ("us-ylang", "7890"), "export": "export-huiles-comores"},
    {"id": "patchouli-indonesie", "name": "Huiles essentielles d'Indonésie (surtout patchouli)", "partner": 360, "codes": ["330129"],
     "eu": None, "us": ("us-patchouli", "5600"), "export": "export-huiles-indonesie"},
    {"id": "vetiver-haiti", "name": "Huiles essentielles d'Haïti (vétiver)", "partner": 332, "codes": ["330129"],
     "eu": None, "us": ("us-vetiver", "2450"), "export": None},
    {"id": "citron-argentine", "name": "Huile essentielle de citron d'Argentine", "partner": 32, "codes": ["330113"],
     "eu": ("citron", "AR"), "us": ("us-citron", "3570"), "export": "export-citron-argentine"},
    {"id": "vanilline-chine", "name": "Vanilline de Chine", "partner": 156, "codes": ["291241"],
     "eu": ("vanilline", "CN"), "us": ("us-vanilline", "5700"), "export": "export-vanilline-chine"},
]
for _o in ORIGINS:
    COMPARISONS.append({"id": _o["id"], "name": _o["name"], "series": [
        s for s in [f"miroir-{_o['id']}", f"ue-{_o['id']}" if _o["eu"] else None,
                    f"us-{_o['id']}" if _o["us"] else None, _o["export"]] if s]})
