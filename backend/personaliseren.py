import math
from kledingkast import stukken_voor
from aanbevelen import zoek_outfits

# Nederlandse namen van de types
TYPE_NAMEN = {
    "Tshirts": "T-shirts", "Tops": "topjes", "Shirts": "hemden", "Sweaters": "truien",
    "Sweatshirts": "sweaters", "Jeans": "jeans", "Trousers": "lange broeken", "Track Pants": "joggingbroeken",
    "Leggings": "leggings", "Shorts": "shorts", "Skirts": "rokjes", "Capris": "driekwartbroeken",
    "Dresses": "kleedjes", "Casual Shoes": "vrijetijdsschoenen", "Formal Shoes": "nette schoenen",
    "Sports Shoes": "sportschoenen", "Heels": "hakken", "Flats": "platte schoenen",
    "Sandals": "sandalen", "Flip Flops": "slippers", "Jackets": "jassen", "Rain Jacket": "regenjassen",
}

# Wat je aan de agent vraagt telt zwaarder dan een like
GEWICHT_VOORKEUR = 2


def kenmerken_van(stuk):
    """Kleur, type en gelegenheden van een stuk"""
    return [stuk["kleur"], stuk["type"]] + stuk["gelegenheden"].split(";")


def alle_kenmerken(tabel):
    """Elk kenmerk dat voorkomt krijgt 1 plaats in de vector"""
    kenmerken = []
    for stuk in tabel.to_dict("records"):
        for kenmerk in kenmerken_van(stuk):
            if kenmerk not in kenmerken:
                kenmerken.append(kenmerk)
    return kenmerken


def stuk_naar_vector(stuk, kenmerken):
    """1 als het stuk het kenmerk heeft, anders 0"""
    eigen = kenmerken_van(stuk)
    return [1 if kenmerk in eigen else 0 for kenmerk in kenmerken]


def cosine(a, b):
    """
    Cosine similarity: hoe goed wijzen 2 vectoren dezelfde kant op?
    (a · b) / (‖a‖ · ‖b‖)
    """
    product = 0
    norm_a = 0
    norm_b = 0
    for i in range(len(a)):
        product += a[i] * b[i]
        norm_a += a[i] ** 2
        norm_b += b[i] ** 2
    if norm_a == 0 or norm_b == 0:
        return 0
    return product / (math.sqrt(norm_a) * math.sqrt(norm_b))


def gemiddelde_vector(stukken, kenmerken):
    """Gemiddelde van de vectoren van een paar stukken"""
    som = [0] * len(kenmerken)
    for stuk in stukken:
        vector = stuk_naar_vector(stuk, kenmerken)
        for i in range(len(som)):
            som[i] += vector[i]
    return [waarde / max(len(stukken), 1) for waarde in som]


def profiel_maken(tabel, kenmerken, leuk, niet_leuk, voorkeur):
    """
    Maakt een vector van je smaak (content-based filtering).

    De functie:
    1. Neemt het gemiddelde van de stukken die je leuk vond.
    2. Trekt het gemiddelde af van de stukken die je niet leuk vond.
    3. Telt er bij op wat je aan de agent vroeg (bv. blauw).

    Geen likes en geen voorkeur = None, want dan weten we nog niets (cold start).
    """
    leuke_stukken = tabel[tabel["id"].isin(leuk)].to_dict("records")
    stomme_stukken = tabel[tabel["id"].isin(niet_leuk)].to_dict("records")
    if len(leuke_stukken) == 0 and len(stomme_stukken) == 0 and len(voorkeur) == 0:
        return None

    plus = gemiddelde_vector(leuke_stukken, kenmerken)
    min = gemiddelde_vector(stomme_stukken, kenmerken)
    profiel = []
    for i in range(len(kenmerken)):
        waarde = plus[i] - min[i]
        if kenmerken[i] in voorkeur:
            waarde += GEWICHT_VOORKEUR
        profiel.append(waarde)
    return profiel


def smaak_tonen(profiel, kenmerken, alleen=None):
    """De 4 kenmerken die het zwaarst wegen in je smaak, in gewone woorden"""
    lijst = []
    for i in range(len(kenmerken)):
        if profiel[i] > 0 and (alleen is None or kenmerken[i] in alleen):
            lijst.append((profiel[i], TYPE_NAMEN.get(kenmerken[i], kenmerken[i])))
    lijst.sort(reverse=True)
    return [naam for waarde, naam in lijst[:4]]


def geef_outfits(tabel, keuzes, persoonlijk=True):
    """
    Geeft outfits voor deze keuzes.

    De functie:
    1. Laat stukken weg die je niet wil (bv. rood).
    2. Maakt je smaakprofiel en geeft elk stuk een score met cosine similarity.
    3. Zoekt outfits: persoonlijk = hoogste score eerst, baseline = willekeurig.
    4. Zet bij elk outfit hoe goed het bij je smaak past.

    Geeft de outfits en je smaak terug.
    """
    stukken = stukken_voor(tabel, keuzes["gender"])
    weg = keuzes["weglaten"]
    stukken = stukken[~stukken["kleur"].isin(weg) & ~stukken["type"].isin(weg)]

    kenmerken = alle_kenmerken(tabel)
    profiel = profiel_maken(tabel, kenmerken, keuzes["leuk"], keuzes["niet_leuk"], keuzes["voorkeur"])

    scores = None
    smaak = []
    if profiel is not None:
        scores = {}
        for stuk in stukken.to_dict("records"):
            scores[stuk["id"]] = cosine(profiel, stuk_naar_vector(stuk, kenmerken))
        smaak = smaak_tonen(profiel, kenmerken)

    outfits = zoek_outfits(
        stukken, keuzes["gelegenheid"], keuzes["temperatuur"], keuzes["regen"], keuzes["aantal"],
        extra_warmte=keuzes["extra_warmte"], scores=scores if persoonlijk else None,
    )

    for outfit in outfits:
        outfit["match"] = None
        if scores is not None:
            som = sum(scores[stuk["id"]] for stuk in outfit["stukken"])
            outfit["match"] = round(100 * max(som / len(outfit["stukken"]), 0))
            if persoonlijk:
                in_outfit = []
                for stuk in outfit["stukken"]:
                    in_outfit += kenmerken_van(stuk)
                redenen = smaak_tonen(profiel, kenmerken, alleen=in_outfit)
                if len(redenen) > 0:
                    outfit["uitleg"].insert(0, f"Past bij jouw smaak: {', '.join(redenen)}.")

    return outfits, smaak
