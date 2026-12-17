import json
import re
from personaliseren import cosine, geef_outfits, TYPE_NAMEN

# Woorden voor kleuren en soorten -> hoe ze in de kledingkast heten
KENMERK_WOORDEN = {
    "zwart": ["zwart"], "wit": ["wit"], "grijs": ["grijs"], "grijze": ["grijs"],
    "navy": ["navy"], "donkerblauw": ["navy"], "blauw": ["blauw"], "lichtblauw": ["blauw"],
    "beige": ["beige"], "bruin": ["bruin"], "rood": ["rood"], "rode": ["rood"], "roze": ["roze"],
    "paars": ["paars"], "groen": ["groen", "olijfgroen"], "oranje": ["oranje"],
    "t-shirt": ["Tshirts"], "tshirt": ["Tshirts"], "topje": ["Tops"], "hemd": ["Shirts"], "blouse": ["Shirts"],
    "trui": ["Sweaters"], "sweater": ["Sweatshirts"], "hoodie": ["Sweatshirts"],
    "jeans": ["Jeans"], "broek": ["Trousers"], "jogging": ["Track Pants"], "legging": ["Leggings"],
    "short": ["Shorts"], "rok": ["Skirts"], "kleed": ["Dresses"], "jurk": ["Dresses"],
    "hak": ["Heels"], "sneaker": ["Casual Shoes", "Sports Shoes"], "sandal": ["Sandals"], "slipper": ["Flip Flops"],
}

GELEGENHEID_WOORDEN = {
    "casual": "casual", "school": "casual", "dagelijks": "casual",
    "formeel": "formeel", "formele": "formeel", "werk": "formeel", "kantoor": "formeel", "feest": "formeel",
    "trouw": "formeel", "chique": "formeel", "net": "formeel",
    "sport": "sport", "fitness": "sport", "gym": "sport",
}

NIET_WOORDEN = ["geen", "niet", "zonder", "weg", "minder"]

# Simpel 'embedding-model': elk onderdeel van de vector telt hoeveel woorden er over dat onderwerp gaan
WOORDENSCHAT = {
    "warmte": ["warm", "koud", "kouder", "fris", "dik", "luchtig", "koel", "heet", "graden"],
    "regen": ["regen", "droog", "paraplu"],
    "gelegenheid": list(GELEGENHEID_WOORDEN),
    "niet": NIET_WOORDEN,
    "graag": ["graag", "meer", "liever", "hou", "wil"],
    "kenmerk": list(KENMERK_WOORDEN),
}


def woorden_in(tekst):
    """Knipt een zin in woorden"""
    return re.findall(r"[a-z0-9à-ÿ\-]+", tekst.lower())


def zoek_woorden(tekst, lijst):
    """Welke woorden uit de lijst staan in de tekst? 'blauwe' telt ook als 'blauw'"""
    gevonden = []
    for woord in woorden_in(tekst):
        # Langste eerst, anders wint 'wit' van een langer woord
        for begin in sorted(lijst, key=len, reverse=True):
            if woord.startswith(begin):
                gevonden.append(begin)
                break
    return gevonden


def embed(tekst):
    """Maakt van een zin een vector"""
    return [len(zoek_woorden(tekst, woorden)) for woorden in WOORDENSCHAT.values()]


# ----- De tools van de agent -----
# Elke tool past de keuzes aan en geeft (argumenten, zin) terug. Lukt het niet, dan None.

def pas_warmte_aan(tekst, keuzes):
    getal = re.search(r"-?\d+", tekst)
    if getal and "graden" in tekst:
        temperatuur = int(getal.group())
        if temperatuur < -40 or temperatuur > 50:
            return None
        keuzes["temperatuur"] = float(temperatuur)
        keuzes["extra_warmte"] = 0
        return {"temperatuur": temperatuur}, f"Ik reken nu met {temperatuur} graden"

    niet = len(zoek_woorden(tekst, NIET_WOORDEN)) > 0
    if len(zoek_woorden(tekst, ["luchtig", "koel", "frisser", "kouder"])) > 0:
        warmer = niet
    elif len(zoek_woorden(tekst, ["koud", "fris"])) > 0:
        warmer = True
    elif "te warm" in tekst or "is warm" in tekst or "heet" in tekst:
        warmer = False
    else:
        warmer = not niet

    stap = 1 if warmer else -1
    if abs(keuzes["extra_warmte"] + stap) > 3:
        return None
    keuzes["extra_warmte"] += stap
    return {"stap": stap}, "Ik koos een warmere top" if warmer else "Ik koos een luchtigere top"


def zet_regen(tekst, keuzes):
    niet = len(zoek_woorden(tekst, NIET_WOORDEN + ["droog"])) > 0
    keuzes["regen"] = not niet
    return {"regen": not niet}, "Ik hou geen rekening meer met regen" if niet else "Ik hou rekening met regen"


def kies_gelegenheid(tekst, keuzes):
    gevonden = zoek_woorden(tekst, GELEGENHEID_WOORDEN)
    if len(gevonden) == 0 or len(zoek_woorden(tekst, NIET_WOORDEN)) > 0:
        return None
    gelegenheid = GELEGENHEID_WOORDEN[gevonden[0]]
    keuzes["gelegenheid"] = gelegenheid
    return {"gelegenheid": gelegenheid}, f"Ik zocht outfits voor {gelegenheid}"


def kenmerken_in(tekst):
    """Welke kleuren en soorten staan er in de tekst?"""
    kenmerken = []
    for woord in zoek_woorden(tekst, KENMERK_WOORDEN):
        kenmerken += KENMERK_WOORDEN[woord]
    return kenmerken


def in_gewone_woorden(kenmerken):
    return " en ".join(TYPE_NAMEN.get(k, k) for k in kenmerken)


def laat_weg(tekst, keuzes):
    kenmerken = kenmerken_in(tekst)
    if len(kenmerken) == 0:
        return None
    keuzes["weglaten"] = keuzes["weglaten"] + [k for k in kenmerken if k not in keuzes["weglaten"]]
    keuzes["voorkeur"] = [k for k in keuzes["voorkeur"] if k not in kenmerken]
    return {"kenmerken": kenmerken}, f"Ik liet {in_gewone_woorden(kenmerken)} weg"


def geef_voorkeur(tekst, keuzes):
    kenmerken = kenmerken_in(tekst)
    if len(kenmerken) == 0:
        return None
    keuzes["voorkeur"] = keuzes["voorkeur"] + [k for k in kenmerken if k not in keuzes["voorkeur"]]
    keuzes["weglaten"] = [k for k in keuzes["weglaten"] if k not in kenmerken]
    return {"kenmerken": kenmerken}, f"Ik zette outfits met {in_gewone_woorden(kenmerken)} eerst"


# De agent leest alleen de beschrijving om te kiezen, nooit de code
TOOLS = [
    ("pas_warmte_aan", "Maakt de outfit warmer of luchtiger als het koud, fris of warm is, of op een aantal graden", pas_warmte_aan),
    ("zet_regen", "Houdt rekening met regen, een paraplu of droog weer", zet_regen),
    ("kies_gelegenheid", "Kiest outfits voor casual, formeel, werk, feest of sport", kies_gelegenheid),
    ("laat_weg", "Laat iets weg: geen, niet of zonder rood, zwart of hakken", laat_weg),
    ("geef_voorkeur", "Zoekt liever blauw, rood, jeans of hakken, graag", geef_voorkeur),
]


def kies_tool(tekst):
    """Vergelijkt de vraag met elke beschrijving. De hoogste cosine wint."""
    vraag = embed(tekst)
    beste = None
    hoogste = 0
    for tool in TOOLS:
        score = cosine(vraag, embed(tool[1]))
        if score > hoogste:
            hoogste = score
            beste = tool
    return beste, hoogste


def agent_vraag(vraag, keuzes, tabel):
    """
    Verfijnt de outfits op basis van een vraag in gewone taal.

    De functie:
    1. Sense: knipt de vraag in stukjes ("iets warmer en geen rood" = 2 stukjes).
    2. Plan: kiest per stukje de tool die er het best bij past.
    3. Act: voert de tool uit en zoekt nieuwe outfits.
    4. Learn: geen outfits gevonden? Dan past hij zijn plan aan en probeert opnieuw.
       Lukt het nog niet, dan blijft alles zoals het was en moet de gebruiker kiezen.
    """
    log = [f"Sense: \"{vraag}\""]
    zinnen = []
    tekst = vraag.lower().replace("°c", " graden").replace("°", " graden")
    outfits, smaak = geef_outfits(tabel, keuzes)

    for deel in re.split(r"\ben\b|\bmaar\b|,|\.|!|\?", tekst):
        if deel.strip() == "":
            continue

        tool, score = kies_tool(deel)
        if tool is None:
            log.append(f"Plan: geen tool past bij \"{deel.strip()}\"")
            zinnen.append(f"Ik begrijp \"{deel.strip()}\" niet")
            continue
        naam, beschrijving, functie = tool

        nieuw = dict(keuzes)
        resultaat = functie(deel, nieuw)
        if resultaat is None:
            log.append(f"Plan: {naam} (cosine {score:.2f})")
            log.append("Learn: mislukt, de tool kan hier niets mee")
            zinnen.append(f"Met \"{deel.strip()}\" kan ik niets doen")
            continue
        argumenten, zin = resultaat
        aanroep = json.dumps({"function": naam, "arguments": argumenten}, ensure_ascii=False)
        log.append(f"Plan: {aanroep} (cosine {score:.2f})")

        # Poging 1: gewoon. Daarna telkens 1 oude keuze loslaten.
        pogingen = [(nieuw, "")]
        if nieuw["extra_warmte"] != 0 and naam != "pas_warmte_aan":
            pogingen.append(({**nieuw, "extra_warmte": 0}, ", maar dan zonder warmer of luchtiger"))
        if nieuw["gelegenheid"] is not None and naam != "kies_gelegenheid":
            pogingen.append(({**nieuw, "gelegenheid": None}, f", maar dan niet meer alleen voor {nieuw['gelegenheid']}"))

        gelukt = False
        for nummer, (poging, extra) in enumerate(pogingen, start=1):
            gevonden, nieuwe_smaak = geef_outfits(tabel, poging)
            log.append(f"Act: poging {nummer}, {len(gevonden)} outfits gevonden")
            if len(gevonden) > 0:
                keuzes, outfits, smaak = poging, gevonden, nieuwe_smaak
                zinnen.append(zin + extra)
                log.append("Learn: gelukt")
                gelukt = True
                break
            log.append("Learn: geen outfits, plan aanpassen")
        if not gelukt:
            log.append("Stop: de gebruiker moet kiezen")
            zinnen.append(f"Met \"{deel.strip()}\" vind ik geen outfits, dus dat heb ik niet aangepast")

    if len(zinnen) == 0:
        zinnen.append("Typ bijvoorbeeld \"iets warmer\" of \"geen rood\"")

    return {
        "antwoord": ". ".join(zinnen) + ".",
        "log": log,
        "keuzes": keuzes,
        "outfits": outfits,
        "smaak": smaak,
    }
