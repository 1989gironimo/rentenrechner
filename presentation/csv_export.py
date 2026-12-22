import csv
import io
from application.renten_projektion import RentenProjektion


class CsvExport:
    def __init__(self, projektion: RentenProjektion):
        self.projektion = projektion

    def erstelle_csv_string(self) -> str | None:
        """Erzeugt denselben CSV-Inhalt fuer CLI und Web-UI."""
        df = self.projektion.berechne_monatliche_projektion()
        if df.empty:
            return None

        produkte = [p for p in df["produkt"].unique() if p != "Gesamt"]
        header = [
            "Jahr",
            "Monat",
            "Gesamtnettoaufwand",
            "Gesamtförderung Arbeitgeber",
            "Gesamtförderung Staat",
        ]
        for produkt_name in produkte:
            header.extend([
                f"{produkt_name} - Netto Eigenleistung",
                f"{produkt_name} - AG-Beitrag",
                f"{produkt_name} - Kapitalstand",
                f"{produkt_name} - Staatliche Förderung",
            ])

        buffer = io.StringIO()
        writer = csv.writer(buffer, delimiter=";", lineterminator="\n")
        writer.writerow(header)

        for (jahr, monat), gruppe in df.groupby(["jahr", "monat"]):
            gesamt_netto = gruppe["netto_eigenleistung"].sum()
            gesamt_ag = gruppe["ag_beitrag"].sum()
            gesamt_staat = gruppe["staatliche_foerderung"].sum()

            zeile = [
                jahr,
                monat,
                f"{gesamt_netto:.2f}".replace(".", ","),
                f"{gesamt_ag:.2f}".replace(".", ","),
                f"{gesamt_staat:.2f}".replace(".", ","),
            ]

            for produkt_name in produkte:
                produkt_df = gruppe[gruppe["produkt"] == produkt_name]
                if not produkt_df.empty:
                    row = produkt_df.iloc[0]
                    zeile.extend([
                        f"{row['netto_eigenleistung']:.2f}".replace(".", ","),
                        f"{row['ag_beitrag']:.2f}".replace(".", ","),
                        f"{row['kapital']:.2f}".replace(".", ","),
                        f"{row['staatliche_foerderung']:.2f}".replace(".", ","),
                    ])
                else:
                    zeile.extend(["0,00", "0,00", "0,00", "0,00"])

            writer.writerow(zeile)
        return buffer.getvalue()

    def exportiere_monatliche_projektion(self, dateiname: str = "renten_verlauf.csv"):
        csv_text = self.erstelle_csv_string()
        if csv_text is None:
            print("⚠️ Keine gültigen Produkte für den Export gefunden.")
            return
        with open(dateiname, mode="w", newline="", encoding="utf-8") as f:
            f.write(csv_text)

        print(f"✅ CSV-Export erfolgreich unter '{dateiname}' gespeichert!")
