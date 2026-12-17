import os
import random
import sys

# De code van de backend gebruiken
script_dir = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(script_dir, "..", "backend"))
from kledingkast import kledingkast_inladen, stukken_voor
from personaliseren import geef_outfits

# Nepgebruikers met een geheime smaak: (gender, kolom, waarde)
GEBRUIKERS = [
    ("vrouw", "kleur", "blauw"),
    ("vrouw", "kleur", "roze"),
    ("vrouw", "type", "Jeans"),
    ("vrouw", "type", "Dresses"),
    ("man", "kleur", "blauw"),
    ("man", "kleur", "grijs"),
    ("man", "type", "Shirts"),
    ("man", "type", "Sweatshirts"),
]
RONDES = 30


def meet(tabel, gender, kolom, waarde):
    """
    Meet hoeveel % van de outfits iets heeft naar de geheime smaak.

    De functie:
    1. De gebruiker liket 2 willekeurige stukken naar zijn smaak.
    2. Vraagt 3 outfits aan de baseline en 3 persoonlijke outfits.
    3. Telt de outfits met een ander stuk naar zijn smaak (gelikete stukken tellen niet).
    """
    stukken = stukken_voor(tabel, gender)
    naar_smaak = stukken[stukken[kolom] == waarde]["id"].tolist()
    raak = {"baseline": 0, "persoonlijk": 0}
    totaal = {"baseline": 0, "persoonlijk": 0}

    for ronde in range(RONDES):
        leuk = random.sample(naar_smaak, 2)
        keuzes = {
            "gender": gender, "gelegenheid": None, "temperatuur": 15.0, "regen": False, "aantal": 3,
            "extra_warmte": 0, "leuk": leuk, "niet_leuk": [], "weglaten": [], "voorkeur": [],
        }
        for naam in raak:
            outfits, smaak = geef_outfits(tabel, keuzes, persoonlijk=(naam == "persoonlijk"))
            for outfit in outfits:
                nieuw = [s for s in outfit["stukken"] if s["id"] in naar_smaak and s["id"] not in leuk]
                totaal[naam] += 1
                if len(nieuw) > 0:
                    raak[naam] += 1

    return 100 * raak["baseline"] / totaal["baseline"], 100 * raak["persoonlijk"] / totaal["persoonlijk"]


if __name__ == "__main__":
    random.seed(42)
    tabel = kledingkast_inladen()
    print(f"{'Gebruiker':<22}{'Baseline':>10}{'Persoonlijk':>13}")
    som_baseline = 0
    som_persoonlijk = 0
    for gender, kolom, waarde in GEBRUIKERS:
        baseline, persoonlijk = meet(tabel, gender, kolom, waarde)
        som_baseline += baseline
        som_persoonlijk += persoonlijk
        print(f"{gender + ', ' + waarde:<22}{baseline:>9.0f}%{persoonlijk:>12.0f}%")
    print(f"{'Gemiddeld':<22}{som_baseline / len(GEBRUIKERS):>9.0f}%{som_persoonlijk / len(GEBRUIKERS):>12.0f}%")
