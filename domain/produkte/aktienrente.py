from datetime import datetime

from domain.profil import NutzerProfil
from domain.steuer_rechner import SteuerRechner
from domain.produkte.produkt_basis import VorsorgeProdukt

class StaatsfondsAktienrente(VorsorgeProdukt):
    def __init__(self, 
                 start_datum: str = "2028-01-01",
                 stufenplan: list = None,
                 erwartete_rendite_prozent: float = 7.0,
                 kostenquote_prozent: float = 0.1,
                 startkapital: float = 0.0,
                 abgaben_typ: str = "gesetzlich",
                 entnahme_rate_prozent: float = 4.0,
                 rentenfaktor: float = None,
                 entnahme_dauer_monate: int = 300,
                 entnahmezins_p_a: float = 2.0):
        self.start_datum = start_datum
        self.erwartete_rendite_prozent = erwartete_rendite_prozent
        self.kosten_renditeminderung_prozent = kostenquote_prozent
        self.kostenquote_prozent = kostenquote_prozent
        self.startkapital = startkapital
        self.abgaben_typ = abgaben_typ
        self.entnahme_rate_prozent = entnahme_rate_prozent
        self.rentenfaktor = rentenfaktor
        self.entnahme_dauer_monate = entnahme_dauer_monate
        self.entnahmezins_p_a = entnahmezins_p_a

        if stufenplan is not None:
            self.stufenplan = stufenplan
        else:
            self.stufenplan = [
                {"jahr": 2027, "an_prozent": 0.25, "ag_prozent": 0.25},
                {"jahr": 2028, "an_prozent": 0.50, "ag_prozent": 0.50},
                {"jahr": 2029, "an_prozent": 0.75, "ag_prozent": 0.75},
                {"jahr": 2030, "an_prozent": 1.00, "ag_prozent": 1.00}
            ]

    def name(self) -> str:
        return "Aktienrente / Staatsfonds (Schweden-Modell)"

    def _parse_start_datum(self) -> datetime:
        return datetime.fromisoformat(self.start_datum)

    def _hole_prozentsaetze_fuer_jahr(self, kalenderjahr: int) -> tuple[float, float]:
        an_p, ag_p = 0.25, 0.25
        for stufe in sorted(self.stufenplan, key=lambda x: x["jahr"]):
            if kalenderjahr >= stufe["jahr"]:
                an_p = stufe.get("an_prozent", an_p)
                ag_p = stufe.get("ag_prozent", ag_p)
        return an_p, ag_p

    def _hole_brutto_fuer_jahr(self, kalenderjahr: int, profil) -> float:
        """Liest aktuelles Brutto und Gehaltssteigerung direkt aus dem NutzerProfil."""
        start_jahr = self._parse_start_datum().year
        jahre_diff = max(0, kalenderjahr - start_jahr)

        aktuelles_brutto = profil.aktuelles_brutto_monat if profil else 4000.0
        gehaltssteigerung = profil.gehaltssteigerung_prozent if profil else 2.0

        return aktuelles_brutto * ((1 + gehaltssteigerung / 100.0) ** jahre_diff)

    def berechne_monatliche_netto_eigenleistung(
        self,
        profil: NutzerProfil,
        steuer_rechner: SteuerRechner,
        aktueller_monat: datetime | None = None,
    ) -> float:
        if aktueller_monat is None:
            aktueller_monat = self._parse_start_datum()

        brutto_aktuell = self._hole_brutto_fuer_jahr(aktueller_monat.year, profil)
        an_p, _ = self._hole_prozentsaetze_fuer_jahr(aktueller_monat.year)
        brutto_beitrag_an = brutto_aktuell * (an_p / 100.0)
        return steuer_rechner.berechne_nettoaufwand_entgeltumwandlung(
            profil.aktuelles_brutto_monat,
            brutto_beitrag_an,
            jahr=aktueller_monat.year,
        )["nettoaufwand"]

    def berechne_monatliche_details(self, aktueller_monat: datetime, profil: NutzerProfil, steuer_rechner: SteuerRechner) -> tuple[float, float, float, float]:
        start_dt = self._parse_start_datum()
        if aktueller_monat < start_dt:
            return 0.0, 0.0, 0.0, 0.0

        brutto_aktuell = self._hole_brutto_fuer_jahr(aktueller_monat.year, profil)
        an_p, ag_p = self._hole_prozentsaetze_fuer_jahr(aktueller_monat.year)
        netto_eigenleistung = self.berechne_monatliche_netto_eigenleistung(profil, steuer_rechner, aktueller_monat)
        ag_beitrag = brutto_aktuell * (ag_p / 100.0)
        brutto_beitrag_an = brutto_aktuell * (an_p / 100.0)
        gesamt_sparbeitrag = brutto_beitrag_an + ag_beitrag
        return netto_eigenleistung, ag_beitrag, 0.0, gesamt_sparbeitrag

    def berechne_endkapital_nominal(self, profil) -> float:
        renten_dt = datetime.strptime(profil.renteneintrittsdatum, "%Y-%m-%d") if isinstance(profil.renteneintrittsdatum, str) else profil.renteneintrittsdatum
        start_dt = self._parse_start_datum()

        if start_dt >= renten_dt:
            return float(self.startkapital)

        effektive_rendite_p_a = self.erwartete_rendite_prozent - self.kostenquote_prozent
        monats_zins = self._monatlicher_zins(effektive_rendite_p_a)

        def monatliche_beitraege():
            aktueller_monat = datetime(start_dt.year, start_dt.month, 1)
            renten_monat = datetime(renten_dt.year, renten_dt.month, 1)
            while aktueller_monat < renten_monat:
                brutto_aktuell = self._hole_brutto_fuer_jahr(
                    aktueller_monat.year,
                    profil,
                )
                an_p, ag_p = self._hole_prozentsaetze_fuer_jahr(
                    aktueller_monat.year,
                )
                yield brutto_aktuell * ((an_p + ag_p) / 100.0)

                if aktueller_monat.month == 12:
                    aktueller_monat = aktueller_monat.replace(
                        year=aktueller_monat.year + 1,
                        month=1,
                    )
                else:
                    aktueller_monat = aktueller_monat.replace(
                        month=aktueller_monat.month + 1,
                    )

        kapital = self._kapitalisiere_monatliche_beitraege(
            float(self.startkapital),
            monats_zins,
            monatliche_beitraege(),
        )
        return round(kapital, 2)

    def _berechne_realwert_zum_rentenbeginn(
        self,
        nominal: float,
        profil,
        inflationsrate_prozent: float = None,
    ) -> float:
        if inflationsrate_prozent is None:
            inflationsrate_prozent = profil.inflation_prozent if profil else 2.0
        rentenjahr = (
            datetime.strptime(profil.renteneintrittsdatum, "%Y-%m-%d").year
            if isinstance(profil.renteneintrittsdatum, str)
            else profil.renteneintrittsdatum.year
        )
        jahre = max(0, rentenjahr - self._parse_start_datum().year)
        return round(
            nominal / ((1 + inflationsrate_prozent / 100.0) ** jahre),
            2,
        )

    def berechne_endkapital_real(self, profil, inflationsrate_prozent: float = None) -> float:
        nominal = self.berechne_endkapital_nominal(profil)
        return self._berechne_realwert_zum_rentenbeginn(
            nominal,
            profil,
            inflationsrate_prozent,
        )

    def berechne_brutto_nominal(self, profil, endkapital: float = None) -> float:
        if endkapital is None:
            endkapital = self.berechne_endkapital_nominal(profil)
        if getattr(self, "rentenfaktor", None) is not None and self.rentenfaktor > 0:
            return round((endkapital / 10000.0) * self.rentenfaktor, 2)

        entnahme_p_a = getattr(self, "entnahme_rate_prozent", 4.0)
        monatliche_rente = (endkapital * (entnahme_p_a / 100.0)) / 12.0
        return round(monatliche_rente, 2)

    def berechne_brutto_real(self, profil, inflationsrate_prozent: float = None) -> float:
        brutto_nom = self.berechne_brutto_nominal(profil)
        return self._berechne_realwert_zum_rentenbeginn(
            brutto_nom,
            profil,
            inflationsrate_prozent,
        )

    def berechne_netto_nominal(self, profil, steuer_rechner=None, endkapital: float = None) -> float:
        if steuer_rechner is None:
            brutto_nom = self.berechne_brutto_nominal(profil, endkapital)
            return round(brutto_nom * 0.80, 2)
        return super().berechne_netto_nominal(
            profil,
            steuer_rechner,
            endkapital,
        )

    def berechne_netto_real(self, profil, steuer_rechner=None, inflationsrate_prozent: float = None) -> float:
        netto_nom = self.berechne_netto_nominal(profil, steuer_rechner)
        return self._berechne_realwert_zum_rentenbeginn(
            netto_nom,
            profil,
            inflationsrate_prozent,
        )
