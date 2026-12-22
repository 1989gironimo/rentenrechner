from datetime import datetime
from dataclasses import replace
from typing import Iterable
from domain.profil import NutzerProfil
from domain.steuer_rechner import SteuerRechner
from domain.produkte.produkt_basis import VorsorgeProdukt

class RentenProjektion:
    def __init__(self, profil: NutzerProfil, steuer_rechner: SteuerRechner):
        self.profil = profil
        self.steuer_rechner = steuer_rechner
        self.produkte: list[VorsorgeProdukt] = []

    def produkt_hinzufuegen(self, produkt: VorsorgeProdukt):
        self.produkte.append(produkt)

    def berechne_gesamt_endkapital_nominal(
        self,
        endkapital_werte: Iterable[float] | None = None,
    ) -> float:
        if endkapital_werte is None:
            endkapital_werte = (
                produkt.berechne_endkapital_nominal(self.profil)
                for produkt in self.produkte
            )
        return sum(endkapital_werte)

    def berechne_monatliche_projektion(self):
        """
        Berechnet eine vollstaendige monatliche Projektion aller kapitalbildenden
        Produkte bis zum Renteneintritt. Die Kapitalstände verwenden dieselben
        Endkapitalfunktionen wie der Bericht.

        Returns:
            pd.DataFrame mit Spalten:
            datum, jahr, monat, produkt, kapital,
            netto_eigenleistung, ag_beitrag, staatliche_foerderung, gesamt_sparbeitrag
        """
        import pandas as pd

        # Nur kapitalbildende Produkte (GRV ausschliessen)
        produkte = [
            p for p in self.produkte
            if not p.is_gesetzlich
        ]

        cols = [
            "datum", "jahr", "monat", "produkt", "kapital",
            "netto_eigenleistung", "ag_beitrag", "staatliche_foerderung",
            "gesamt_sparbeitrag",
        ]

        if not produkte:
            return pd.DataFrame(columns=cols)

        # Globales Startdatum (fruehestes Produktstart)
        start_daten = []
        for p in produkte:
            produkt_start = getattr(p, "start_datum", None)
            startkapital_start = (
                getattr(p, "startkapital_datum", None)
                if getattr(p, "startkapital", 0.0) > 0
                else None
            )
            for sd in (produkt_start, startkapital_start):
                if not sd:
                    continue
                try:
                    start_daten.append(datetime.fromisoformat(sd))
                except (ValueError, TypeError):
                    pass

        if not start_daten:
            return pd.DataFrame(columns=cols)

        global_start = min(start_daten)
        rente = datetime.strptime(self.profil.renteneintrittsdatum, "%Y-%m-%d")
        gesamt_monate = NutzerProfil.berechne_monate_zwischen(
            global_start,
            rente,
        )

        produkt_daten = []
        for p in produkte:
            sd = getattr(p, "start_datum", None)
            try:
                p_start = datetime.fromisoformat(sd) if sd else global_start
            except (ValueError, TypeError):
                p_start = global_start

            sk_str = getattr(p, "startkapital_datum", None)
            if sk_str:
                try:
                    sk_dt = datetime.fromisoformat(sk_str)
                except (ValueError, TypeError):
                    sk_dt = p_start
            else:
                sk_dt = p_start

            produkt_daten.append({
                "objekt": p,
                "name": p.name(),
                "start": p_start,
                "startkapital_datum": sk_dt,
            })

        zeilen = []
        aktueller_monat = global_start

        for _ in range(gesamt_monate + 1):
            profil_zum_monat = replace(
                self.profil,
                renteneintrittsdatum=aktueller_monat.strftime("%Y-%m-%d"),
            )

            for p_dict in produkt_daten:
                # Monatliche Details vom Produkt holen
                netto = 0.0
                ag = 0.0
                foerderung = 0.0
                gesamt_spar = 0.0

                if aktueller_monat >= p_dict["start"]:
                    netto, ag, foerderung, gesamt_spar = (
                        p_dict["objekt"].berechne_monatliche_details(
                            aktueller_monat,
                            self.profil,
                            self.steuer_rechner,
                        )
                    )

                if (
                    aktueller_monat >= p_dict["start"]
                    or aktueller_monat >= p_dict["startkapital_datum"]
                ):
                    kapital = p_dict["objekt"].berechne_endkapital_nominal(
                        profil_zum_monat,
                    )
                else:
                    kapital = 0.0

                zeilen.append({
                    "datum": aktueller_monat,
                    "jahr": aktueller_monat.year,
                    "monat": aktueller_monat.month,
                    "produkt": p_dict["name"],
                    "kapital": round(kapital, 2),
                    "netto_eigenleistung": netto,
                    "ag_beitrag": ag,
                    "staatliche_foerderung": foerderung,
                    "gesamt_sparbeitrag": gesamt_spar,
                })

            # Naechster Monat
            if aktueller_monat.month == 12:
                aktueller_monat = aktueller_monat.replace(
                    year=aktueller_monat.year + 1, month=1,
                )
            else:
                aktueller_monat = aktueller_monat.replace(
                    month=aktueller_monat.month + 1,
                )

        return pd.DataFrame(zeilen)
