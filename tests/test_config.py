import unittest
import json
from datetime import datetime
from pathlib import Path

from main import produkt_soll_aktiviert
from core.rechner import (
    erstelle_rechner,
    erstelle_rechner_aus_config,
)
from engine.visualisierung import KapitalVerlauf


class ProduktAktivierungTest(unittest.TestCase):
    def test_deaktiviert_per_config_flag(self):
        self.assertFalse(produkt_soll_aktiviert({"aktiviert": False}))

    def test_aktiviert_per_default(self):
        self.assertTrue(produkt_soll_aktiviert({}))

    def test_deaktiviert_per_enabled_flag(self):
        self.assertFalse(produkt_soll_aktiviert({"enabled": False}))

    def test_config_und_zentrale_logik_bauen_gleiches_modell(self):
        config_pfad = Path(__file__).resolve().parents[1] / "config.json"
        with config_pfad.open("r", encoding="utf-8") as datei:
            config = json.load(datei)

        rechner = erstelle_rechner_aus_config(config)

        self.assertEqual(rechner.profil.geburtsdatum, config["profil"]["geburtsdatum"])
        self.assertEqual(
            rechner.steuer_rechner.persoenlicher_steuersatz,
            config["steuern"]["persoenlicher_steuersatz"],
        )
        self.assertGreater(len(rechner.produkte), 0)

    def test_ui_und_config_mapping_nutzen_gemeinsamen_rechnerkern(self):
        from datetime import date

        profil_ui = {
            "geburtsdatum": date(1995, 1, 1),
            "renteneintritt": date(2062, 1, 1),
            "wunschrente": 3000.0,
            "brutto": 4500.0,
            "inflation": 2.0,
            "gehaltssteigerung": 1.5,
            "anzahl_kinder": 1,
            "kindergeburtsjahre": [2025],
        }
        steuer_ui = {
            "kv_pv_voll": 18.5,
            "kv_pv_erm": 11.3,
            "steuersatz": 20.0,
            "abgeltung": 25.0,
            "soli": 5.5,
            "kirchen": 0.0,
            "teilfrei": 70.0,
        }

        rechner = erstelle_rechner(profil_ui, steuer_ui, [])

        self.assertEqual(rechner.profil.geburtsdatum, "1995-01-01")
        self.assertEqual(rechner.profil.renteneintrittsdatum, "2062-01-01")
        self.assertEqual(rechner.profil.anzahl_kinder, 1)

    def test_kapitalverlauf_endwert_stimmt_mit_endkapital_summe_ueberein(self):
        config_pfad = Path(__file__).resolve().parents[1] / "config.json"
        with config_pfad.open("r", encoding="utf-8") as datei:
            config = json.load(datei)

        rechner = erstelle_rechner_aus_config(config)
        verlauf = KapitalVerlauf(
            rechner.profil,
            rechner.steuer_rechner,
            rechner.produkte,
        ).berechne_verlauf()

        rentenmonat = datetime.strptime(
            rechner.profil.renteneintrittsdatum,
            "%Y-%m-%d",
        )
        gesamt_am_rentenbeginn = verlauf.loc[
            (verlauf["datum"] == rentenmonat)
            & (verlauf["produkt"] == "Gesamt"),
            "kapital",
        ].iloc[0]
        erwartetes_gesamt = sum(
            produkt.berechne_endkapital_nominal(rechner.profil)
            for produkt in rechner.produkte
        )

        self.assertAlmostEqual(gesamt_am_rentenbeginn, erwartetes_gesamt, places=2)


if __name__ == "__main__":
    unittest.main()
