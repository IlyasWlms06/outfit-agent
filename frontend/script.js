document.addEventListener("DOMContentLoaded", function() {
    let formulier = document.getElementById("formulier");
    let agentformulier = document.getElementById("agentformulier");
    let gender = document.getElementById("gender");
    let melding = document.getElementById("melding");
    let resultaten = document.getElementById("resultaten");

    // Namen van de slots
    let slotNamen = { top: "Top", broek: "Broek", kleed: "Kleed", schoenen: "Schoenen", jas: "Jas" };

    // Geheugen van de agent: de keuzes tot nu toe. Leeg na een nieuwe zoekopdracht.
    let agentKeuzes = null;

    // ----- Smaak: likes bewaren in de browser, apart voor man en vrouw -----
    let smaken = { man: { leuk: [], niet_leuk: [] }, vrouw: { leuk: [], niet_leuk: [] } };
    try {
        let bewaard = JSON.parse(localStorage.getItem("smaken"));
        if (bewaard && bewaard.man && bewaard.vrouw) smaken = bewaard;
    } catch (err) {
        // Geen localStorage? Dan onthouden we de likes alleen tot je herlaadt
    }

    function bewaarSmaak() {
        try {
            localStorage.setItem("smaken", JSON.stringify(smaken));
        } catch (err) {}
        toonSmaak();
    }

    function toonSmaak(kenmerken) {
        let smaak = smaken[gender.value];
        let tekst = "Nog geen likes. Geef outfits een 👍 of 👎, dan leert de app jouw smaak.";
        if (smaak.leuk.length + smaak.niet_leuk.length > 0) {
            tekst = smaak.leuk.length + " stukken 👍 en " + smaak.niet_leuk.length + " stukken 👎";
            if (kenmerken && kenmerken.length > 0) tekst += ". Je houdt vooral van " + kenmerken.join(", ") + ".";
        }
        document.getElementById("smaak").textContent = tekst;
        document.getElementById("vergelijk").disabled = smaak.leuk.length === 0;
        document.getElementById("wis").disabled = smaak.leuk.length + smaak.niet_leuk.length === 0;
    }

    // Like of dislike geldt voor alle stukken van de outfit
    function geefMening(outfit, soort) {
        let smaak = smaken[gender.value];
        let andere = soort === "leuk" ? "niet_leuk" : "leuk";
        for (let stuk of outfit.stukken) {
            smaak[andere] = smaak[andere].filter(id => id !== stuk.id);
            if (!smaak[soort].includes(stuk.id)) smaak[soort].push(stuk.id);
        }
        bewaarSmaak();
    }

    // ----- API -----
    function keuzesUitFormulier() {
        return {
            gender: gender.value,
            gelegenheid: document.getElementById("gelegenheid").value,
            temperatuur: document.getElementById("temperatuur").value,
            regen: document.getElementById("regen").checked,
            aantal: document.getElementById("aantal").value,
            leuk: smaken[gender.value].leuk.join(","),
            niet_leuk: smaken[gender.value].niet_leuk.join(",")
        };
    }

    // Vraagt iets aan de API. Geeft null als het niet lukt.
    async function vraagApi(url, opties) {
        melding.textContent = "Outfits worden gezocht...";
        try {
            let res = await fetch(url, opties);
            let data = await res.json();
            if (!res.ok) {
                melding.textContent = data.error || "Er ging iets mis";
                return null;
            }
            melding.textContent = "";
            return data;
        } catch (err) {
            melding.textContent = "Er ging iets mis: kan de API niet bereiken";
            return null;
        }
    }

    // Formulier versturen = outfits vragen aan de API
    formulier.addEventListener("submit", async function(event) {
        event.preventDefault(); // Pagina niet herladen
        agentKeuzes = null;
        toonAgent("");

        let data = await vraagApi("/api/aanbevelingen?" + new URLSearchParams(keuzesUitFormulier()));
        if (!data) return;
        toonSmaak(data.smaak);
        toonLijst(data.outfits);
        if (data.bericht) melding.textContent = data.bericht;
    });

    // Baseline en persoonlijk naast elkaar
    document.getElementById("vergelijk").addEventListener("click", async function() {
        let data = await vraagApi("/api/vergelijk?" + new URLSearchParams(keuzesUitFormulier()));
        if (!data) return;
        toonSmaak(data.smaak);
        resultaten.innerHTML = "";
        let rij = document.createElement("div");
        rij.className = "vergelijking";
        rij.appendChild(maakKolom("Baseline (zonder smaak)", data.baseline));
        rij.appendChild(maakKolom("Persoonlijk", data.persoonlijk));
        resultaten.appendChild(rij);
    });

    // Vraag aan de agent
    agentformulier.addEventListener("submit", async function(event) {
        event.preventDefault();
        let veld = document.getElementById("vraag");
        if (veld.value.trim() === "") return;

        // Eerdere vragen meesturen, maar wel met de nieuwste likes
        let keuzes = keuzesUitFormulier();
        if (agentKeuzes) keuzes = { ...agentKeuzes, leuk: keuzes.leuk, niet_leuk: keuzes.niet_leuk };

        let data = await vraagApi("/api/agent", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ vraag: veld.value, keuzes: keuzes })
        });
        if (!data) return;
        agentKeuzes = data.keuzes;
        veld.value = "";
        toonAgent(data.antwoord);
        toonLijst(data.outfits);
    });

    document.getElementById("wis").addEventListener("click", function() {
        smaken[gender.value] = { leuk: [], niet_leuk: [] };
        bewaarSmaak();
    });

    // Andere persoon = andere smaak en een nieuw gesprek
    gender.addEventListener("change", function() {
        agentKeuzes = null;
        toonAgent("");
        resultaten.innerHTML = "";
        toonSmaak();
    });

    // ----- Tonen -----
    function toonAgent(antwoord) {
        document.getElementById("antwoord").textContent = antwoord;
    }

    function toonLijst(outfits) {
        resultaten.innerHTML = "";
        for (let i = 0; i < outfits.length; i++) {
            resultaten.appendChild(maakOutfit(outfits[i], i + 1));
        }
    }

    function maakKolom(titel, outfits) {
        let kolom = document.createElement("div");
        let kop = document.createElement("h2");
        let som = 0;
        for (let outfit of outfits) som += outfit.match;
        kop.textContent = titel;
        if (outfits.length > 0) kop.textContent += ": " + Math.round(som / outfits.length) + "% match";
        kolom.appendChild(kop);
        for (let i = 0; i < outfits.length; i++) {
            kolom.appendChild(maakOutfit(outfits[i], i + 1));
        }
        return kolom;
    }

    // Maakt 1 outfit als kaart
    function maakOutfit(outfit, nummer) {
        let kaart = document.createElement("div");
        kaart.className = "card outfit";

        let titel = document.createElement("h3");
        titel.textContent = "Outfit " + nummer + " ";
        if (outfit.match !== null) {
            let badge = document.createElement("span");
            badge.className = "badge";
            badge.textContent = outfit.match + "% match";
            titel.appendChild(badge);
        }
        kaart.appendChild(titel);

        // Stukken met foto
        let stukken = document.createElement("div");
        stukken.className = "stukken";
        for (let stuk of outfit.stukken) {
            let blok = document.createElement("div");
            blok.className = "stuk";
            blok.innerHTML = `
                <img src="/${stuk.foto}" alt="${stuk.naam}">
                <p class="slot">${slotNamen[stuk.slot]}</p>
                <p class="naam">${stuk.naam}</p>
                <p class="kleur"><span class="bol ${stuk.kleur}"></span>${stuk.kleur}</p>
            `;
            stukken.appendChild(blok);
        }
        kaart.appendChild(stukken);

        // Uitleg
        let lijst = document.createElement("ul");
        lijst.className = "uitleg";
        for (let zin of outfit.uitleg) {
            let item = document.createElement("li");
            item.textContent = zin;
            lijst.appendChild(item);
        }
        kaart.appendChild(lijst);

        // Duim omhoog en omlaag
        let knoppen = document.createElement("div");
        knoppen.className = "duimen";
        let duimen = [["👍", "leuk", "Leuk"], ["👎", "niet_leuk", "Niet leuk"]];
        for (let [teken, soort, label] of duimen) {
            let knop = document.createElement("button");
            knop.type = "button";
            knop.className = "knop-licht";
            knop.textContent = teken + " " + label;
            knop.addEventListener("click", function() {
                geefMening(outfit, soort);
                for (let k of knoppen.children) k.classList.remove("gekozen");
                knop.classList.add("gekozen");
            });
            knoppen.appendChild(knop);
        }
        kaart.appendChild(knoppen);

        return kaart;
    }

    toonSmaak();
});
