import json
import os
from application.modellaufbau import erstelle_rechner_aus_config
from presentation.csv_export import CsvExport
from presentation.renten_report import generiere_renten_report


def main():
    config_pfad = "config.json"

    if not os.path.exists(config_pfad):
        print(f"Fehler: Die Datei '{config_pfad}' konnte nicht gefunden werden.")
        return

    with open(config_pfad, "r", encoding="utf-8") as datei:
        daten = json.load(datei)

    rechner = erstelle_rechner_aus_config(daten)

    # 5. Report ausgeben
    generiere_renten_report(rechner)

    # 6. Monatliche Projektion als CSV exportieren
    export = CsvExport(projektion=rechner)
    export.exportiere_monatliche_projektion("renten_verlauf.csv")

if __name__ == "__main__":
    main()
