from domain.produkte.produkt_basis import VorsorgeProdukt
from domain.profil import NutzerProfil
from domain.steuer_rechner import SteuerRechner
from datetime import datetime

class BetriebsrentebAV(VorsorgeProdukt):
    def __init__(self,
                 start_datum: str,
                 monatlicher_beitrag_mitarbeiter: float = 0.0,
                 arbeitgeber_zuschuss_prozent: float = 0.0,
                 erwartete_rendite_prozent: float = 0.0,
                 kostenquote_prozent: float = 0.0,
                 staffel_beitraege: list = None,
                 startkapital: float = 0.0,
                 startkapital_datum: str = None,
                 dynamik_prozent: float = 0.0,
                 abgaben_typ: str = "bav",
                 entnahme_dauer_monate: int = 300,
                 entnahmezins_p_a: float = 2.0):

        self.start_datum = start_datum
        self.monatlicher_beitrag_mitarbeiter = monatlicher_beitrag_mitarbeiter
        self.arbeitgeber_zuschuss_prozent = arbeitgeber_zuschuss_prozent
        self.erwartete_rendite_prozent = erwartete_rendite_prozent
        self.kostenquote_prozent = kostenquote_prozent
        self.staffel_beitraege = sorted(
            staffel_beitraege or [],
            key=lambda staffel: staffel.get("ab_jahr", 0),
        )
        self.startkapital = startkapital
        self.startkapital_datum = startkapital_datum
        self.dynamik_prozent = dynamik_prozent
        self.abgaben_typ = abgaben_typ
        self.entnahme_dauer_monate = entnahme_dauer_monate
        self.entnahmezins_p_a = entnahmezins_p_a

    def name(self) -> str:
        return "Betriebliche Altersvorsorge (bAV)"

    def _parse_start_datum(self) -> datetime:
        return datetime.fromisoformat(self.start_datum)

    def _hole_beitrag_fuer_monat(self, jahre_seit_start: int) -> float:
        """Ermittelt den Mitarbeiter-Beitrag basierend auf Staffelbeiträgen (ab Jahr X) 
           oder greift auf den Standardbeitrag zurück."""
        if not self.staffel_beitraege:
            return self.monatlicher_beitrag_mitarbeiter

        aktiver_beitrag = self.monatlicher_beitrag_mitarbeiter
        for staffel in self.staffel_beitraege:
            if jahre_seit_start >= staffel.get("ab_jahr", 0):
                aktiver_beitrag = staffel.get("eigenbeitrag", staffel.get("monatlicher_beitrag", aktiver_beitrag))

        return aktiver_beitrag

    @property
    def gesamter_monatlicher_beitrag(self) -> float:
        beitrag = self._hole_beitrag_fuer_monat(0)
        zuschuss = beitrag * (self.arbeitgeber_zuschuss_prozent / 100)
        return beitrag + zuschuss

    def berechne_monatliche_netto_eigenleistung(
        self,
        profil: NutzerProfil,
        steuer_rechner: SteuerRechner,
        aktueller_monat: datetime | None = None,
    ) -> float:
        if aktueller_monat is None:
            jahre_seit_start = 0
        else:
            monate = profil.berechne_monate_zwischen(
                self._parse_start_datum(),
                aktueller_monat,
            )
            jahre_seit_start = max(0, monate // 12)

        brutto_beitrag = self._hole_beitrag_fuer_monat(jahre_seit_start)
        if self.dynamik_prozent > 0 and jahre_seit_start > 0:
            brutto_beitrag = brutto_beitrag * (1 + self.dynamik_prozent / 100) ** jahre_seit_start

        return steuer_rechner.berechne_nettoaufwand_entgeltumwandlung(
            profil.aktuelles_brutto_monat,
            brutto_beitrag,
        )["nettoaufwand"]

    def berechne_monatliche_details(self, aktueller_monat: datetime, profil: NutzerProfil, steuer_rechner: SteuerRechner) -> tuple[float, float, float, float]:
        start_dt = self._parse_start_datum()
        if aktueller_monat < start_dt:
            return 0.0, 0.0, 0.0, 0.0

        monate = profil.berechne_monate_zwischen(start_dt, aktueller_monat)
        jahre_seit_start = max(0, monate // 12)

        brutto_beitrag = self._hole_beitrag_fuer_monat(jahre_seit_start)
        if self.dynamik_prozent > 0 and jahre_seit_start > 0:
            brutto_beitrag = brutto_beitrag * (1 + self.dynamik_prozent / 100) ** jahre_seit_start

        ag_beitrag = brutto_beitrag * (self.arbeitgeber_zuschuss_prozent / 100)
        netto_eigenleistung = self.berechne_monatliche_netto_eigenleistung(profil, steuer_rechner, aktueller_monat)
        gesamt_sparbeitrag = brutto_beitrag + ag_beitrag
        return netto_eigenleistung, ag_beitrag, 0.0, gesamt_sparbeitrag

    def berechne_netto_staffel(self, profil: NutzerProfil, steuer_rechner: SteuerRechner) -> list:
        """Gibt eine Liste von Dicts zurück mit (ab_jahr, netto_eigenleistung) für jede Staffel."""
        ergebnisse = []
        if not self.staffel_beitraege:
            netto = self.berechne_monatliche_netto_eigenleistung(profil, steuer_rechner)
            return [{"ab_jahr": 0, "netto": netto}]

        ersparnis_faktor = (steuer_rechner.persoenlicher_steuersatz + steuer_rechner.kv_pv_satz_voll) / 100
        erfolgs_faktor = 1 - min(ersparnis_faktor, 0.55)

        for s in self.staffel_beitraege:
            jahr = s.get("ab_jahr", 0)
            brutto_beitrag = s.get("eigenbeitrag", s.get("monatlicher_beitrag", 0.0))
            netto_wert = max(brutto_beitrag * erfolgs_faktor, 0.0)
            ergebnisse.append({"ab_jahr": jahr, "netto": netto_wert})

        return ergebnisse

    def berechne_endkapital_nominal(self, profil: NutzerProfil) -> float:
        netto_rendite_p_a = self.erwartete_rendite_prozent - self.kostenquote_prozent
        monatlicher_zins = self._monatlicher_zins(netto_rendite_p_a)

        monate_sparen = profil.berechne_monate_fuer_zeitraum(self.start_datum)
        def monatliche_beitraege():
            for monat_index in range(monate_sparen):
                jahr = monat_index // 12
                basis_beitrag = self._hole_beitrag_fuer_monat(jahr)
                if self.dynamik_prozent > 0.0 and jahr > 0:
                    basis_beitrag *= (1 + self.dynamik_prozent / 100) ** jahr
                yield basis_beitrag * (
                    1 + self.arbeitgeber_zuschuss_prozent / 100
                )

        endkapital_sparen = self._kapitalisiere_monatliche_beitraege(
            0.0,
            monatlicher_zins,
            monatliche_beitraege(),
        )

        endkapital_start = 0.0
        if self.startkapital > 0:
            startkapital_start = self.startkapital_datum or self.start_datum
            startkapital_start_datum = datetime.fromisoformat(startkapital_start).date()
            renteneintritt = profil._renteneintrittsdatum_obj
            if startkapital_start_datum <= renteneintritt:
                monate_startkapital = profil.berechne_monate_zwischen(
                    startkapital_start_datum,
                    renteneintritt,
                )
                endkapital_start = self._kapitalisiere_monatliche_beitraege(
                    self.startkapital,
                    monatlicher_zins,
                    (0.0 for _ in range(monate_startkapital)),
                )

        return endkapital_start + endkapital_sparen
