"""Build the runtime model from UI or configuration input."""

import importlib
from datetime import date, datetime
from typing import Iterable, Mapping

from domain.profil import NutzerProfil
from domain.steuer_rechner import SteuerRechner
from application.renten_projektion import RentenProjektion


def _date_als_iso(value) -> str:
    if isinstance(value, (date, datetime)):
        return value.strftime("%Y-%m-%d")
    return str(value)


def erstelle_nutzerprofil(profil_daten: Mapping) -> NutzerProfil:
    if "renteneintrittsdatum" in profil_daten:
        renteneintritt = profil_daten["renteneintrittsdatum"]
    else:
        renteneintritt = profil_daten["renteneintritt"]

    if "wunschrente_heutige_kaufkraft" in profil_daten:
        wunschrente = profil_daten["wunschrente_heutige_kaufkraft"]
    else:
        wunschrente = profil_daten["wunschrente"]

    if "aktuelles_brutto_monat" in profil_daten:
        brutto = profil_daten["aktuelles_brutto_monat"]
    else:
        brutto = profil_daten["brutto"]

    return NutzerProfil(
        geburtsdatum=_date_als_iso(profil_daten["geburtsdatum"]),
        renteneintrittsdatum=_date_als_iso(renteneintritt),
        wunschrente_heutige_kaufkraft=float(wunschrente),
        aktuelles_brutto_monat=float(brutto),
        inflation_prozent=float(
            profil_daten.get(
                "inflation_prozent",
                profil_daten.get("inflation", 2.0),
            )
        ),
        gehaltssteigerung_prozent=float(
            profil_daten.get(
                "gehaltssteigerung_prozent",
                profil_daten.get("gehaltssteigerung", 2.0),
            )
        ),
        anzahl_kinder=int(profil_daten.get("anzahl_kinder", 0)),
        kindergeburtsjahre=list(profil_daten.get("kindergeburtsjahre", [])),
    )


def erstelle_steuerrechner(steuer_daten: Mapping) -> SteuerRechner:
    return SteuerRechner(
        kv_pv_satz_voll=float(
            steuer_daten.get(
                "kv_pv_satz_voll",
                steuer_daten.get("kv_pv_voll", 18.5),
            )
        ),
        kv_pv_satz_ermässigt=float(
            steuer_daten.get(
                "kv_pv_satz_ermässigt",
                steuer_daten.get("kv_pv_erm", 11.3),
            )
        ),
        persoenlicher_steuersatz=float(
            steuer_daten.get(
                "persoenlicher_steuersatz",
                steuer_daten.get("steuersatz", 20.0),
            )
        ),
        abgeltungsteuersatz_prozent=float(
            steuer_daten.get(
                "abgeltungsteuersatz_prozent",
                steuer_daten.get("abgeltung", 25.0),
            )
        ),
        solidaritaetszuschlag_prozent=float(
            steuer_daten.get(
                "solidaritaetszuschlag_prozent",
                steuer_daten.get("soli", 5.5),
            )
        ),
        kirchensteuer_prozent=float(
            steuer_daten.get(
                "kirchensteuer_prozent",
                steuer_daten.get("kirchen", 0.0),
            )
        ),
        teilfreistellung_prozent=float(
            steuer_daten.get(
                "teilfreistellung_prozent",
                steuer_daten.get("teilfrei", 70.0),
            )
        ),
    )


def produkt_soll_aktiviert(eintrag: Mapping) -> bool:
    if "aktiviert" in eintrag:
        return bool(eintrag["aktiviert"])
    if "enabled" in eintrag:
        return bool(eintrag["enabled"])
    return True


def erstelle_produkte(
    produkt_eintraege: Iterable[Mapping],
) -> list:
    produkte = []
    for eintrag in produkt_eintraege:
        if not produkt_soll_aktiviert(eintrag):
            continue

        modul_name = eintrag["modul_name"]
        klassen_name = eintrag["klassen_name"]
        parameter = dict(eintrag.get("parameter", {}))
        parameter.pop("aktiviert", None)
        parameter.pop("enabled", None)

        modul = importlib.import_module(f"domain.produkte.{modul_name}")
        produkt_klasse = getattr(modul, klassen_name)
        produkte.append(produkt_klasse(**parameter))
    return produkte


def erstelle_rechner(
    profil_daten: Mapping,
    steuer_daten: Mapping,
    produkt_eintraege: Iterable[Mapping],
) -> RentenProjektion:
    profil = erstelle_nutzerprofil(profil_daten)
    steuer_rechner = erstelle_steuerrechner(steuer_daten)
    projektion = RentenProjektion(profil=profil, steuer_rechner=steuer_rechner)

    for produkt in erstelle_produkte(produkt_eintraege):
        projektion.produkt_hinzufuegen(produkt)
    return projektion


def erstelle_rechner_aus_config(config: Mapping) -> RentenProjektion:
    return erstelle_rechner(
        profil_daten=config["profil"],
        steuer_daten=config.get("steuern", {}),
        produkt_eintraege=config.get("produkte", []),
    )
