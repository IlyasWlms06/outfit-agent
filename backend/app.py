import os
from flask import Flask, jsonify, request, send_from_directory
from kledingkast import kledingkast_inladen, stukken_voor
from personaliseren import geef_outfits
from agent import agent_vraag

app = Flask(__name__)

# Foto's staan in data/fotos
script_dir = os.path.dirname(__file__)
FOTO_MAP = os.path.join(script_dir, "data", "fotos")

# Kledingkast 1 keer inladen bij het opstarten
# Ander CSV-bestand gebruiken? Zet KLEDINGKAST_PAD
tabel = kledingkast_inladen(os.getenv("KLEDINGKAST_PAD"))

GENDERS = ["man", "vrouw"]
GELEGENHEDEN = ["casual", "formeel", "sport"]


@app.route("/fotos/<bestand>")
def foto(bestand):
    """Geeft een foto uit data/fotos terug"""
    return send_from_directory(FOTO_MAP, bestand)


@app.route("/api/health")
def health():
    """Check of de app draait"""
    return jsonify({"status": "ok", "stukken": len(tabel)})


@app.route("/api/kledingkast")
def kledingkast():
    """Alle stukken, of alleen die van man of vrouw"""
    gender = request.args.get("gender")

    if gender is None:
        stukken = tabel
    elif gender in GENDERS:
        stukken = stukken_voor(tabel, gender)
    else:
        return jsonify({"error": "Ongeldige invoer: gender moet man of vrouw zijn"}), 400

    return jsonify(stukken.to_dict("records"))


def lijst_lezen(waarde):
    """Maakt een lijst van "1,2,3" of van een echte lijst"""
    if isinstance(waarde, list):
        return [str(w) for w in waarde]
    return [w for w in str(waarde or "").split(",") if w != ""]


def keuzes_lezen(data):
    """
    Leest de keuzes van de gebruiker en checkt ze.
    Geeft (keuzes, None) terug, of (None, foutmelding).
    """
    gender = data.get("gender")
    gelegenheid = data.get("gelegenheid") or None
    temperatuur = data.get("temperatuur")
    regen = str(data.get("regen", "false")).lower() == "true"

    if gender not in GENDERS:
        return None, "gender moet man of vrouw zijn"

    if gelegenheid is not None and gelegenheid not in GELEGENHEDEN:
        return None, "gelegenheid moet casual, formeel of sport zijn"

    if temperatuur is None or temperatuur == "":
        temperatuur = None
    else:
        try:
            temperatuur = float(temperatuur)
        except (ValueError, TypeError):
            return None, "temperatuur moet een getal zijn"
        if not -40 <= temperatuur <= 50:
            return None, "temperatuur moet tussen -40 en 50 liggen"

    try:
        aantal = int(data.get("aantal") or 3)
        extra_warmte = int(data.get("extra_warmte") or 0)
        leuk = [int(i) for i in lijst_lezen(data.get("leuk"))]
        niet_leuk = [int(i) for i in lijst_lezen(data.get("niet_leuk"))]
    except (ValueError, TypeError):
        return None, "aantal, extra_warmte, leuk en niet_leuk moeten getallen zijn"
    if aantal < 1 or aantal > 10:
        return None, "aantal moet tussen 1 en 10 liggen"
    if extra_warmte < -3 or extra_warmte > 3:
        return None, "extra_warmte moet tussen -3 en 3 liggen"

    return {
        "gender": gender,
        "gelegenheid": gelegenheid,
        "temperatuur": temperatuur,
        "regen": regen,
        "aantal": aantal,
        "extra_warmte": extra_warmte,
        "leuk": leuk,
        "niet_leuk": niet_leuk,
        "weglaten": lijst_lezen(data.get("weglaten")),
        "voorkeur": lijst_lezen(data.get("voorkeur")),
    }, None


@app.route("/api/aanbevelingen")
def aanbevelingen():
    """
    Geeft outfits met uitleg terug.

    Parameters in de url:
    - gender: man of vrouw (moet)
    - gelegenheid: casual, formeel of sport
    - temperatuur: in °C
    - regen: true of false
    - aantal: 1 tot 10 (standaard 3)
    - leuk en niet_leuk: id's van stukken, bv. 123,456

    Zonder leuk en niet_leuk krijg je de baseline.
    """
    keuzes, fout = keuzes_lezen(request.args)
    if fout:
        return jsonify({"error": f"Ongeldige invoer: {fout}"}), 400

    outfits, smaak = geef_outfits(tabel, keuzes)

    bericht = None
    if len(outfits) == 0:
        bericht = "Geen outfit gevonden met deze keuzes. Probeer minder filters."

    return jsonify({"vraag": keuzes, "smaak": smaak, "outfits": outfits, "bericht": bericht})


@app.route("/api/vergelijk")
def vergelijk():
    """Zelfde parameters als aanbevelingen, maar geeft de baseline en persoonlijk naast elkaar"""
    keuzes, fout = keuzes_lezen(request.args)
    if fout:
        return jsonify({"error": f"Ongeldige invoer: {fout}"}), 400

    baseline, smaak = geef_outfits(tabel, keuzes, persoonlijk=False)
    persoonlijk, smaak = geef_outfits(tabel, keuzes)
    if len(smaak) == 0:
        return jsonify({"error": "Geef eerst een outfit een 👍, anders is er niets te vergelijken"}), 400

    return jsonify({"vraag": keuzes, "smaak": smaak, "baseline": baseline, "persoonlijk": persoonlijk})


@app.route("/api/agent", methods=["POST"])
def agent():
    """
    Verfijnt de outfits met een vraag in gewone taal.
    Verwacht JSON: {"vraag": "iets warmer en geen rood", "keuzes": {"gender": "vrouw"}}
    """
    data = request.get_json(silent=True)
    if not isinstance(data, dict) or not isinstance(data.get("keuzes"), dict):
        return jsonify({"error": "Ongeldige invoer: stuur een vraag en keuzes mee"}), 400

    vraag = str(data.get("vraag") or "").strip()
    if vraag == "" or len(vraag) > 200:
        return jsonify({"error": "Ongeldige invoer: typ een vraag van maximaal 200 tekens"}), 400

    keuzes, fout = keuzes_lezen(data["keuzes"])
    if fout:
        return jsonify({"error": f"Ongeldige invoer: {fout}"}), 400

    return jsonify(agent_vraag(vraag, keuzes, tabel))


if __name__ == "__main__":
    port = int(os.getenv("PORT", 5000))
    app.run(host="0.0.0.0", port=port)
