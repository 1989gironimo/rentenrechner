from datetime import datetime
from domain.produkte.produkt_basis import VorsorgeProdukt
from domain.profil import NutzerProfil
from domain.steuer_rechner import SteuerRechner

class Unterstuetzungskasse(VorsorgeProdukt):
    def __init__(self,
                 start_datum: str,
                 staffel_beitraege: list,
                 beschaeftigungs_start_datum: str = None,
                 jahre_beschaeftigung_bisher: int = 0,
                 erwartete_rendite_prozent: float = 4.5,
                 kosten: dict = None,                      
                 kosten_renditeminderung_prozent: float = 0.0,
                 kosten_beitrag_prozent: float = 0.0,
                 fixe_verwaltungskosten_monat: float = 0.0,
                 psvag_promille: float = 0.0,
                 startkapital: float = 0.0,
                 abgaben_typ: str = "bav",
                 entnahme_dauer_monate: int = 300,
                 entnahmezins_p_a: float = 2.0):

        self.start_datum = start_datum
        self.staffel_beitraege = sorted(
            staffel_beitraege,
            key=lambda staffel: staffel.get("ab_jahr", 0),
        )
        self.erwartete_rendite_prozent = erwartete_rendite_prozent
        self.startkapital = startkapital
        self.abgaben_typ = abgaben_typ
        self.entnahme_dauer_monate = entnahme_dauer_monate
        self.entnahmezins_p_a = entnahmezins_p_a

        if kosten is not None:
            self.kosten_renditeminderung_prozent = kosten.get("renditeminderung_prozent", 0.0)
            self.kosten_beitrag_prozent = kosten.get("beitrag_prozent", 0.0)
            self.fixe_verwaltungskosten_monat = kosten.get("fix_monatlich", 0.0)
            self.psvag_promille_info = kosten.get("psvag_promille", 0.0)
        else:
            self.kosten_renditeminderung_prozent = kosten_renditeminderung_prozent
            self.kosten_beitrag_prozent = kosten_beitrag_prozent
            self.fixe_verwaltungskosten_monat = fixe_verwaltungskosten_monat
            self.psvag_promille_info = psvag_promille

        if beschaeftigungs_start_datum:
            self.jahre_beschaeftigung_bisher = self._berechne_initiale_jahre(start_datum, beschaeftigungs_start_datum)
        else:
            self.jahre_beschaeftigung_bisher = jahre_beschaeftigung_bisher

    def name(self) -> str:
        return "Unterstützungskasse (U-Kasse)"

    def _berechne_initiale_jahre(self, start_datum: str, beschaeftigungs_start_datum: str) -> int:
        monate = NutzerProfil.berechne_monate_zwischen(
            beschaeftigungs_start_datum,
            start_datum,
        )
        return monate // 12

    def _hole_beitraege_fuer_jahre(self, jahre: int) -> tuple:
        eigenbeitrag = 50.0
        ag_beitrag = 50.0

        for stufe in self.staffel_beitraege:
            if jahre >= stufe.get("ab_jahr", 0):
                eigenbeitrag = stufe.get("eigenbeitrag", eigenbeitrag)
                ag_beitrag = stufe.get("ag_beitrag", ag_beitrag)

        return eigenbeitrag, ag_beitrag

    def _hole_aktuelle_beitraege(self) -> tuple:
        return self._hole_beitraege_fuer_jahre(self.jahre_beschaeftigung_bisher)

    @property
    def gesamter_monatlicher_beitrag(self) -> float:
        eigen, ag = self._hole_aktuelle_beitraege()
        return eigen + ag

    def berechne_monatliche_netto_eigenleistung(
        self,
        profil: NutzerProfil,
        steuer_rechner: SteuerRechner,
        aktueller_monat: datetime | None = None,
    ) -> float:
        if aktueller_monat is None:
            jahre = self.jahre_beschaeftigung_bisher
        else:
            monate = profil.berechne_monate_zwischen(
                self.start_datum,
                aktueller_monat,
            )
            jahre_seit_start = max(0, monate // 12)
            jahre = self.jahre_beschaeftigung_bisher + jahre_seit_start

        eigenbeitrag, _ = self._hole_beitraege_fuer_jahre(jahre)
        return steuer_rechner.berechne_nettoaufwand_entgeltumwandlung(
            profil.aktuelles_brutto_monat,
            eigenbeitrag,
        )["nettoaufwand"]

    def berechne_monatliche_details(self, aktueller_monat: datetime, profil: NutzerProfil, steuer_rechner: SteuerRechner) -> tuple[float, float, float, float]:
        start_dt = datetime.fromisoformat(self.start_datum)
        if aktueller_monat < start_dt:
            return 0.0, 0.0, 0.0, 0.0

        monate = profil.berechne_monate_zwischen(start_dt, aktueller_monat)
        jahre_seit_start = max(0, monate // 12)

        jahre = self.jahre_beschaeftigung_bisher + jahre_seit_start
        eigenbeitrag, ag_beitrag = self._hole_beitraege_fuer_jahre(jahre)
        netto_eigenleistung = self.berechne_monatliche_netto_eigenleistung(profil, steuer_rechner, aktueller_monat)
        brutto_monats_beitrag = eigenbeitrag + ag_beitrag
        beitragskosten = brutto_monats_beitrag * (self.kosten_beitrag_prozent / 100.0)
        gesamt_sparbeitrag = max(
            0.0,
            brutto_monats_beitrag - beitragskosten - self.fixe_verwaltungskosten_monat,
        )
        return netto_eigenleistung, ag_beitrag, 0.0, gesamt_sparbeitrag

    def berechne_netto_staffel(self, profil: NutzerProfil, steuer_rechner: SteuerRechner) -> list:
        ergebnisse = []
        if not self.staffel_beitraege:
            netto = self.berechne_monatliche_netto_eigenleistung(profil, steuer_rechner)
            return [{"ab_jahr": 0, "netto": netto}]

        ersparnis_faktor = (steuer_rechner.persoenlicher_steuersatz + steuer_rechner.kv_pv_satz_voll) / 100
        erfolgs_faktor = 1 - min(ersparnis_faktor, 0.55)

        for stufe in self.staffel_beitraege:
            jahr = stufe.get("ab_jahr", 0)
            eigenbeitrag = stufe.get("eigenbeitrag", 50.0)
            netto_wert = max(eigenbeitrag * erfolgs_faktor, 0.0)
            ergebnisse.append({"ab_jahr": jahr, "netto": netto_wert})

        return ergebnisse

    def berechne_endkapital_nominal(self, profil: NutzerProfil) -> float:
        monate = profil.berechne_monate_fuer_zeitraum(self.start_datum)
        if monate <= 0:
            return self.startkapital

        netto_rendite_p_a = max(
            0.0,
            self.erwartete_rendite_prozent - self.kosten_renditeminderung_prozent,
        )
        monatlicher_zins = self._monatlicher_zins(netto_rendite_p_a)

        def monatliche_beitraege():
            for monat_index in range(int(monate)):
                jahre = self.jahre_beschaeftigung_bisher + monat_index // 12
                eigen, ag = self._hole_beitraege_fuer_jahre(jahre)
                brutto_beitrag = eigen + ag
                kosten = (
                    brutto_beitrag * (self.kosten_beitrag_prozent / 100.0)
                    + self.fixe_verwaltungskosten_monat
                )
                yield max(0.0, brutto_beitrag - kosten)

        kapital = self._kapitalisiere_monatliche_beitraege(
            self.startkapital,
            monatlicher_zins,
            monatliche_beitraege(),
        )
        return max(0.0, kapital)
