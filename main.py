import json
import os
from core.rechner import (
    erstelle_rechner_aus_config,
    produkt_soll_aktiviert as zentrale_produkaktivierung,
)
from engine.csv_export import CsvExport
from typing import Mapping


def produkt_soll_aktiviert(eintrag: Mapping) -> bool:
    """Rueckwaertskompatibler Alias fuer die zentrale Aktivierungslogik."""
    return zentrale_produkaktivierung(eintrag)


def main():
    config_pfad = "config.json"

    if not os.path.exists(config_pfad):
        print(f"Fehler: Die Datei '{config_pfad}' konnte nicht gefunden werden.")
        return

    with open(config_pfad, "r", encoding="utf-8") as datei:
        daten = json.load(datei)

    rechner = erstelle_rechner_aus_config(daten)

    # 5. Report ausgeben
    rechner.generiere_report()

    # 6. Monatliche Projektion als CSV exportieren
    export = CsvExport(aggregator=rechner)
    export.exportiere_monatliche_projektion("renten_verlauf.csv")

if __name__ == "__main__":
    main()
