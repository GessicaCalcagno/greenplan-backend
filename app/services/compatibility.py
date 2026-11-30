"""Motore di compatibilità pianta / progetto. Funzione pura, senza database."""

LIGHT_ORDER = ["shade", "partial_shade", "full_sun"]
WIND_ORDER = {"low": 0, "medium": 1, "high": 2}

# Temperature di riferimento invernali per zona: STIME INDICATIVE DA VALIDARE.
ZONE_REFERENCE_TEMP_C = {
    "alpine": -15,
    "apennine": -10,
    "po_valley": -8,
    "adriatic": -5,
    "ligurian_tyrrhenian": 0,
    "mediterranean": 3,
}

DISCLAIMER = "Indicazione basata sui dati disponibili, non una garanzia."


def evaluate(project, plant) -> dict:
    reasons: list[dict] = []
    warnings: list[dict] = []
    state = {"points": 0, "blocking": False, "missing": False}

    def add(rule: str, severity: str, message: str) -> None:
        reasons.append({"rule": rule, "severity": severity, "message": message})
        if severity == "penalty":
            pass

    def missing(rule: str, what: str) -> None:
        state["missing"] = True
        add(rule, "note", f"Dato mancante: {what}")

    outdoor = project.space_type != "indoor"
    environment = "outdoor" if outdoor else "indoor"

    # Regola 0: tipo di spazio
    suitable = plant.suitable_spaces or []
    if not suitable:
        missing("space", "interno/esterno")
    elif environment not in suitable:
        state["blocking"] = True
        if environment == "outdoor":
            add("space", "blocking", "È una pianta da interno: all'esterno non è adatta")
        else:
            add("space", "blocking", "È una pianta da esterno: in casa non è adatta")
    else:
        add("space", "ok", "Il tipo di spazio va bene")

    # Regola 1: luce
    needs = [n for n in (plant.light_needs or []) if n in LIGHT_ORDER]
    if project.sunlight not in LIGHT_ORDER or not needs:
        missing("light", "luce")
    else:
        effective = LIGHT_ORDER.index(project.sunlight)
        if outdoor and project.cover_type == "covered":
            effective = max(0, effective - 1)
        need_idx = [LIGHT_ORDER.index(n) for n in needs]
        nearest = min(need_idx, key=lambda n: abs(effective - n))
        distance = abs(effective - nearest)
        too_much = effective > nearest
        if distance == 0:
            add("light", "ok", "La luce disponibile va bene")
        elif distance == 1:
            state["points"] += 1
            add(
                "light",
                "penalty",
                "C'è più luce di quella che preferisce" if too_much else "C'è meno luce di quella che preferisce",
            )
        else:
            state["blocking"] = True
            add(
                "light",
                "blocking",
                "C'è troppa luce per questa pianta" if too_much else "C'è troppo poca luce per questa pianta",
            )

    if outdoor:
        # Regola 2: vento
        if project.wind_exposure not in WIND_ORDER or plant.wind_tolerance not in WIND_ORDER:
            missing("wind", "vento")
        else:
            wind_points = max(0, WIND_ORDER[project.wind_exposure] - WIND_ORDER[plant.wind_tolerance])
            if wind_points:
                state["points"] += wind_points
                add("wind", "penalty", "Il vento di questo spazio può essere troppo per la pianta")
            else:
                add("wind", "ok", "Il vento va bene")

        # Regola 3: gelo
        reference = ZONE_REFERENCE_TEMP_C.get(project.climate_zone)
        if reference is None or plant.min_temp_c is None:
            missing("frost", "temperatura minima o zona climatica")
        else:
            gap = float(plant.min_temp_c) - reference
            if gap <= 0:
                add("frost", "ok", "Regge il freddo della tua zona")
            elif gap <= 5:
                state["points"] += 1
                add("frost", "penalty", "Proteggila d'inverno")
            else:
                state["blocking"] = True
                add("frost", "blocking", "Il freddo della tua zona è troppo per questa pianta")

        # Regola 4: copertura
        if project.cover_type == "covered":
            add("cover", "note", "Spazio coperto: l'irrigazione è solo manuale")
        elif project.cover_type == "partial":
            add("cover", "note", "Spazio parzialmente coperto: controlla quanta pioggia arriva")

    # Regola 5: animali (avviso separato, non cambia il livello)
    if getattr(project, "has_pets", False):
        pets = (plant.toxicity or {}).get("pets", "unknown")
        if pets == "toxic":
            warnings.append({"rule": "pets", "message": "Tossica per cani e gatti"})
        elif pets == "unknown":
            warnings.append({"rule": "pets", "message": "Tossicità per gli animali da verificare"})

    points = state["points"]
    if state["blocking"] or points >= 3:
        level = "low"
    elif points >= 1:
        level = "partial"
    else:
        level = "high"

    return {
        "level": level,
        "points": points,
        "missing_data": state["missing"],
        "reasons": reasons,
        "warnings": warnings,
        "disclaimer": DISCLAIMER,
    }