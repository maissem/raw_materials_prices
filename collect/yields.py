"""Rendements de transformation sourcés : combien de kilos de matière première pour un kilo d'extrait.

Données lues par `estimates.py`, qui en déduit des prix estimés dans les deux sens (plante → extrait et inverse).
Chaque entrée de TRANSFORMATIONS décrit une étape :

- `matiere` : identifiant de la matière dans `families.py` (page où l'estimation s'affiche) ;
- `kg` : kilos de matière première pour 1 kg de produit, [meilleur rendement, moins bon rendement] ;
- `share` (facultatif) : part de la matière première dans le prix du produit, à la place de DEFAULT_SHARE ;
- `raw_prices` / `product_prices` : prix observés. Le premier de chaque liste sert de base au calcul, tous sont
  comparés à l'estimation. C'est soit une série du site (`series`), soit une cotation datée et sourcée, par kilo.

Les huiles d'agrumes sont absentes : l'écorce est un coproduit du jus, son prix ne dépend pas du rendement.
Aucune entrée sans source de rendement (santal, cèdre, romarin… restent à documenter).
"""

from references import PRODUCTS, S_PP_ORRIS, S_SCENTREE_IRIS

# Part de la matière première dans le prix de l'extrait ; le reste paie combustible, main-d'œuvre, pertes et marges.
DEFAULT_SHARE = [0.33, 0.80]
DEFAULT_SHARE_WHY = ("Hypothèse du site : la matière première pèse 33 à 80 % du prix de l'extrait. "
                     "Deux repères publiés : "
                     "33 à 63 % pour le vétiver d'Haïti (2011), 46 % pour l'ylang-ylang de Mayotte (2017). "
                     "La borne haute est élargie pour les extraits peu transformés.")
SHARE_SOURCES = [
    {"name": "PNUE, « Vetiver in Southwest Haiti » (2011) : 13 000 à 23 800 $ de racines par fût vendu 190 à 200 $/kg",
     "url": "https://www.vetiver.org/HAI_Freeman_UNEP_Vetiver_Report_2011_0.pdf", "reliability": "officielle"},
    {"name": "DAAF de Mayotte, état des lieux de l'ylang (mars 2017) : 84 €/l de culture et récolte sur 182 €/l",
     "url": "https://daaf.mayotte.agriculture.gouv.fr/IMG/pdf/Mars_-Etat_des_lieux_Ylang_74_cle8b51bf.pdf",
     "reliability": "officielle"},
]

S_CLOVE = {"name": "Revue scientifique (PMC7290900) : 10 à 20 % d'huile dans les boutons de girofle",
           "url": "https://pmc.ncbi.nlm.nih.gov/articles/PMC7290900", "reliability": "scientifique"}
S_FAO_NUTMEG = {"name": "FAO, composition de la muscade (5 à 15 % d'huile) et du macis (4 à 17 %)",
                "url": "https://www.fao.org/4/x5047E/x5047E0a.htm", "reliability": "officielle"}
S_PP_CARDAMOM = {"name": "Première Peau, cardamome : 4,5 à 9,6 % d'huile par hydrodistillation",
                 "url": "https://premierepeau.com/pages/glossary-terms/cardamom", "reliability": "blog"}
S_BNR_YIELD = {"name": "Radio nationale bulgare (BNR) : 3 000 à 5 000 kg de fleurs pour 1 kg d'huile",
               "url": "https://new.bnr.bg/en/post/101658605/bulgarian-rose-oil-high-price-around-the-world-and-underpaid-manual-labor-at-home",
               "reliability": "presse"}
S_NOVINITE = {"name": "Novinite, contrats d'achat des fleurs à 3,80 à 4 leva/kg (27 mai 2025)",
              "url": "https://www.novinite.com/articles/232513/Cold+Weather+Scorches+Rose+Buds+in+Bulgaria%E2%80%99s+Rose+Valley,+Yield+Drops+Sharply",
              "reliability": "presse"}
S_IFEAT_JASMINE = {"name": "IFEAT, rapport socio-économique sur le jasmin : 2,6 à 3,1 kg de concrète "
                           "par tonne de fleurs, "
                           "55 à 61 % d'absolue dans la concrète (Égypte)",
                   "url": "https://www.sniaa.org/files/articles/2023/06/4-Socio-Economic-Report-JASMINE.pdf",
                   "reliability": "profession"}
S_BENINI = {"name": "Benini et al. 2010 (Université de Liège) : 2 à 2,5 % d'huile dans les fleurs d'ylang-ylang",
            "url": "https://orbi.uliege.be/bitstream/2268/78427/1/benini%20et%20al%202010.pdf", "reliability": "scientifique"}
S_NHB_PATCHOULI = {"name": "National Horticulture Board (Inde) : 2,5 à 3,5 % d'huile dans les feuilles séchées",
                   "url": "https://www.nhb.gov.in/pdf/aroma/patchouli/pat003.pdf", "reliability": "officielle"}
S_CBI_GERANIUM = {"name": "CBI (Pays-Bas) : 300 à 500 kg de plante pour 1 kg d'huile de géranium",
                  "url": "https://cbi.eu/market-information/natural-ingredients-cosmetics/rose-geranium-oil",
                  "reliability": "officielle"}
S_FAM_LAVENDER = {"name": "FranceAgriMer, livret lavande : jusqu'à 200 kg de fleurs fraîches par litre d'huile",
                  "url": "https://www-rec.franceagrimer.fr/content/download/15451/document/Livret_lavande.pdf",
                  "reliability": "officielle"}
S_NHB_LAVENDER = {"name": "National Horticulture Board (Inde) : 1,2 à 1,5 % d'huile de lavande",
                  "url": "https://www.nhb.gov.in/pdf/aroma/lavender/lav002.pdf", "reliability": "officielle"}
S_MENTHOL = {"name": "Research Inventy : l'huile naturelle donne 40 à 50 % de menthol et 50 à 60 % d'huile démentholée",
             "url": "https://www.slideshare.net/slideshow/c046008012/36783378", "reliability": "scientifique"}
S_VANILLA = {"name": "ChemicalBook, extrait de vanille : rendement de 25 à 30 % (oléorésine)",
             "url": "https://m.chemicalbook.com/CASEN_8024-06-4.htm", "reliability": "base documentaire"}


def _ultra(label: str, usd: float, date: str, season: str) -> dict:
    """Cotation d'un rapport de marché saisonnier du négociant Ultra International."""
    return {"label": label, "lo": usd, "hi": usd, "cur": "USD", "date": date,
            "source": {"name": f"Ultra International, rapport de marché {season}", "reliability": "négociant",
                       "url": f"https://ultranl.com/market/market-report-{ULTRA_PAGES[season]}/"}}


ULTRA_PAGES = {"printemps 2026": "spring-2026", "automne 2026": "autumn-2026"}


def _reference(key: str) -> dict:
    """Fourchette de marché déjà sourcée dans `references.py`."""
    rg = PRODUCTS[key]["ranges"][0]
    return {"label": f"{PRODUCTS[key]['name']}, fourchette de référence", "lo": rg["lo"], "hi": rg["hi"],
            "cur": rg["cur"], "date": rg["to"], "source": rg["sources"][0]}


TRANSFORMATIONS = [
    {"id": "girofle-huile", "matiere": "girofle", "raw": "Clous de girofle", "product": "Huile de bouton de girofle",
     "kg": [5, 10], "sources": [S_CLOVE],
     "raw_prices": [{"series": "export-girofle-indonesie"}, {"series": "girofle"}],
     "product_prices": [_ultra("Huile de bouton de girofle, Indonésie", 28, "2026-04", "printemps 2026"),
                        {"series": "us-girofle"}],
     "comment": ("Le code douanier américain ne sépare pas l'huile de bouton des huiles de feuille et de tige, "
                 "tirées de sous-produits bien moins chers (feuille : 16,50 $/kg à l'automne 2026). La cotation du "
                 "négociant reste aussi sous le coût des clous exportés : les distillateurs emploient sans doute "
                 "des clous déclassés.")},
    {"id": "muscade-huile", "matiere": "muscade", "raw": "Noix de muscade", "product": "Huile de muscade",
     "kg": [6.7, 20], "sources": [S_FAO_NUTMEG],
     "raw_prices": [{"series": "export-muscade-indonesie"}, {"series": "muscade"}],
     "product_prices": [_ultra("Huile de muscade, Indonésie", 65, "2026-10", "automne 2026"), {"series": "us-muscade"}],
     "comment": ("Les distillateurs achètent surtout des noix cassées ou déclassées, moins chères que la noix "
                 "exportée.")},
    {"id": "macis-huile", "matiere": "macis", "raw": "Macis", "product": "Huile de macis",
     "kg": [5.9, 25], "sources": [S_FAO_NUTMEG],
     "raw_prices": [{"series": "export-macis-indonesie"}, {"series": "macis"}], "product_prices": []},
    {"id": "cardamome-huile", "matiere": "cardamome", "raw": "Cardamome (capsules)", "product": "Huile de cardamome",
     "kg": [10.4, 22.2], "sources": [S_PP_CARDAMOM],
     "raw_prices": [{"series": "export-cardamome-guatemala"}, {"series": "export-cardamome-inde"}],
     "product_prices": [_ultra("Huile de cardamome, Inde", 450, "2026-04", "printemps 2026")]},
    {"id": "rose-huile", "matiere": "rose", "raw": "Fleurs de rose de Damas", "product": "Huile de rose",
     "kg": [3000, 5000], "sources": [S_BNR_YIELD],
     "raw_prices": [{"label": "Fleurs de rose, Bulgarie, prix d'achat", "lo": 1.94, "hi": 2.05, "cur": "EUR",
                     "date": "2025-05", "source": S_NOVINITE}],
     "product_prices": [_ultra("Huile de rose, Bulgarie", 12874, "2026-10", "automne 2026"),
                        {"series": "rose"}, {"series": "us-rose"}],
     "comment": ("Les codes douaniers de la rose mêlent huile, concrète, absolue et produits dilués ou reconstitués : "
                 "un prix bien plus bas que l'estimation indique qu'il ne s'agit pas surtout d'huile pure.")},
    {"id": "jasmin-absolue", "matiere": "jasmin", "raw": "Fleurs de jasmin", "product": "Absolue de jasmin",
     "kg": [530, 700], "sources": [S_IFEAT_JASMINE], "raw_prices": [],
     "product_prices": [_ultra("Absolue de jasmin, Égypte", 3600, "2026-04", "printemps 2026"),
                        {"series": "us-jasmin"}],
     "comment": ("Repère : la cueillette seule est payée environ 2 $/kg de fleurs en Égypte (AFP, août 2025), "
                 "ce qui est un minimum pour le prix des fleurs.")},
    {"id": "iris-beurre", "matiere": "iris", "raw": "Rhizome d'iris séché", "product": "Beurre d'iris",
     "kg": [500, 500], "sources": [S_SCENTREE_IRIS, S_PP_ORRIS], "raw_prices": [],
     "product_prices": [_reference("iris-beurre")],
     "comment": ("La fourchette du rhizome sur la page des prix de référence vient en partie de ce même calcul : "
                 "elle n'est donc pas comparée.")},
    {"id": "iris-absolue", "matiere": "iris", "raw": "Beurre d'iris", "product": "Absolue d'iris",
     "kg": [5, 5], "sources": [S_SCENTREE_IRIS], "share": [0.60, 0.95],
     "share_why": ("Hypothèse du site : le beurre pèse 60 à 95 % du prix de l'absolue, car il ne reste qu'un lavage "
                   "à l'alcool."),
     "raw_prices": [_reference("iris-beurre")], "product_prices": [_reference("iris-absolue")]},
    {"id": "ylang-huile", "matiere": "ylang", "raw": "Fleurs d'ylang-ylang", "product": "Huile d'ylang-ylang",
     "kg": [40, 50], "sources": [S_BENINI], "raw_prices": [],
     "product_prices": [{"series": "ue-ylang-comores"}, {"series": "us-ylang"}]},
    {"id": "geranium-huile", "matiere": "geranium", "raw": "Géranium (plante fraîche)", "product": "Huile de géranium",
     "kg": [300, 500], "sources": [S_CBI_GERANIUM], "raw_prices": [], "product_prices": [{"series": "us-geranium"}]},
    {"id": "patchouli-huile", "matiere": "patchouli", "raw": "Feuilles de patchouli séchées",
     "product": "Huile de patchouli",
     "kg": [28.6, 40], "sources": [S_NHB_PATCHOULI], "raw_prices": [],
     "product_prices": [{"series": "us-patchouli"}],
     "comment": ("Probablement surestimé pour le producteur : la presse indonésienne citait environ 4 500 roupies "
                 "(0,25 €) les feuilles sèches en juillet 2024, sans préciser l'unité.")},
    {"id": "vetiver-huile", "matiere": "vetiver", "raw": "Racines de vétiver", "product": "Huile de vétiver",
     "kg": [80, 100], "sources": [SHARE_SOURCES[0]], "raw_prices": [],
     "product_prices": [_reference("vetiver"), {"series": "us-vetiver-haiti"}, {"series": "us-vetiver"}],
     "comment": ("Rendement de terrain en Haïti : environ 20 t de racines par fût de 200 à 249 kg. "
                 "En 2011, elles revenaient à 0,65 à 1,20 $/kg. Le calcul part du prix de négoce : la douane "
                 "américaine affiche presque chaque mois 77 €/kg depuis Haïti, "
                 "sans doute un prix interne entre filiales.")},
    {"id": "lavande-huile", "matiere": "lavande", "raw": "Lavande (sommités fleuries)", "product": "Huile de lavande",
     "kg": [67, 200], "sources": [S_NHB_LAVENDER, S_FAM_LAVENDER], "raw_prices": [],
     "product_prices": [_ultra("Huile de lavande, Bulgarie", 55, "2026-04", "printemps 2026")],
     "comment": ("La série douanière américaine n'est pas utilisée : elle mêle lavande et lavandin, qui rend "
                 "beaucoup plus d'huile.")},
    {"id": "vanille-oleoresine", "matiere": "vanille", "raw": "Gousses de vanille", "product": "Oléorésine de vanille",
     "kg": [3.3, 4], "sources": [S_VANILLA],
     "raw_prices": [{"series": "miroir-vanille-madagascar"}, {"series": "vanille"}], "product_prices": [],
     "comment": "Extrait brut à l'alcool ; l'absolue de parfumerie, plus concentrée, coûte davantage."},
    {"id": "menthol", "matiere": "menthol", "raw": "Huile de menthe des champs",
     "product": "Menthol naturel (cristaux)",
     "kg": [1.0, 1.4], "sources": [S_MENTHOL], "share": [0.70, 0.95],
     "share_why": ("Hypothèses du site : l'huile pèse 70 à 95 % du prix (simple cristallisation). "
                   "L'huile démentholée se vend aussi : le coût est réparti entre les deux produits, "
                   "soit au poids (1 kg pour 1 kg), soit en comptant "
                   "l'huile démentholée à moitié prix (1,4 kg)."),
     "raw_prices": [{"series": "us-menthe-champs"}, {"series": "export-menthes-inde"}],
     "product_prices": [{"series": "export-menthol-inde"}, {"series": "menthol"}, {"series": "us-menthol"}],
     "comment": "Les douanes ne séparent pas le menthol naturel du menthol de synthèse."},
]
