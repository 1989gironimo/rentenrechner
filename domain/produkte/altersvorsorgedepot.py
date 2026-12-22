from datetime import datetime
import warnings
from typing import List, Optional

from domain.produkte.produkt_basis import VorsorgeProdukt
from domain.profil import NutzerProfil
from domain.steuer_rechner import SteuerRechner


AV_SUBSIDIZED_CAP = 1800.0
AV_MIN_ANNUAL_CONTRIBUTION = 120.0
AV_FIRST_GRANT_LIMIT = 360.0
AV_FIRST_GRANT_RATE = 0.50
AV_SECOND_GRANT_RATE = 0.25
AV_CHILD_GRANT_RATE = 1.0
AV_CHILD_GRANT_MAX_PER_CHILD = 300.0
BERUFSEINSTEIGER_BONUS = 200.0


class AltersvorsorgeDepot(VorsorgeProdukt):
    def __init__(
        self,
        start_datum: str,
        monatlicher_eigenbeitrag: float,
        erwartete_rendite_prozent: float = 6.0,
        kostenquote_prozent: float = 0.5,
        staatliche_foerderung_prozent: float = 0.0,
        abgaben_typ: str = "altersvorsorgedepot",
        entnahme_dauer_monate: int = 300,
        entnahmezins_p_a: float = 2.0,
        **kwargs,
    ):
        self.start_datum = start_datum
        self.monatlicher_eigenbeitrag = monatlicher_eigenbeitrag
        self.erwartete_rendite_prozent = erwartete_rendite_prozent
        self.kostenquote_prozent = kostenquote_prozent

        if staatliche_foerderung_prozent:
            warnings.warn(
                "staatliche_foerderung_prozent wird ignoriert; "
                "es gilt die gesetzliche Zulagenstaffel.",
                UserWarning,
                stacklevel=2,
            )

        self.staatliche_foerderung_prozent = 0.0
        self.abgaben_typ = abgaben_typ
        self.entnahme_dauer_monate = entnahme_dauer_monate
        self.entnahmezins_p_a = entnahmezins_p_a

    def name(self) -> str:
        return "Altersvorsorgedepot"

    def _parse_start_datum(self) -> datetime:
        return datetime.fromisoformat(self.start_datum)

    def _alter_zum_start(self, profil: NutzerProfil) -> int:
        start = self._parse_start_datum().date()
        geburt = profil._geburtsdatum_obj
        return start.year - geburt.year - (
            (start.month, start.day) < (geburt.month, geburt.day)
        )

    def _berechne_grundzulage(
        self,
        jahres_beitrag: float,
        jahr_index: int,
        profil: NutzerProfil,
    ) -> float:
        if jahres_beitrag < AV_MIN_ANNUAL_CONTRIBUTION:
            return 0.0

        gefoerderter_beitrag = min(jahres_beitrag, AV_SUBSIDIZED_CAP)

        grundzulage = min(
            gefoerderter_beitrag,
            AV_FIRST_GRANT_LIMIT,
        ) * AV_FIRST_GRANT_RATE

        if gefoerderter_beitrag > AV_FIRST_GRANT_LIMIT:
            grundzulage += (
                gefoerderter_beitrag - AV_FIRST_GRANT_LIMIT
            ) * AV_SECOND_GRANT_RATE

        if jahr_index == 0 and self._alter_zum_start(profil) < 25:
            grundzulage += BERUFSEINSTEIGER_BONUS

        return grundzulage

    def _berechne_kinderzulage(
        self,
        jahres_beitrag: float,
        kalenderjahr: int,
        profil: NutzerProfil,
    ) -> float:
        if jahres_beitrag < AV_MIN_ANNUAL_CONTRIBUTION:
            return 0.0

        zulage_pro_kind = min(
            jahres_beitrag,
            AV_CHILD_GRANT_MAX_PER_CHILD,
        ) * AV_CHILD_GRANT_RATE

        if profil.kindergeburtsjahre:
            return sum(
                zulage_pro_kind
                for geburt in profil.kindergeburtsjahre
                if 0 <= kalenderjahr - geburt < 18
            )

        return profil.anzahl_kinder * zulage_pro_kind

    def _berechne_jahrliche_zulage(
        self,
        profil: NutzerProfil,
        jahr_index: int = 0,
    ) -> float:
        jahres_beitrag = self.monatlicher_eigenbeitrag * 12

        # Optionaler Parameter wird ignoriert, da die gesetzliche
        # Zulagenstaffel verwendet werden soll.
        if self.staatliche_foerderung_prozent > 0.0:
            return (
                jahres_beitrag
                * self.staatliche_foerderung_prozent
                / 100.0
            )

        kalenderjahr = self._parse_start_datum().year + jahr_index

        grundzulage = self._berechne_grundzulage(
            jahres_beitrag,
            jahr_index,
            profil,
        )

        kinderzulage = self._berechne_kinderzulage(
            jahres_beitrag,
            kalenderjahr,
            profil,
        )

        return grundzulage + kinderzulage

    def berechne_monatliche_foerderung(self, *args) -> float:
        if len(args) == 1:
            arg = args[0]

            if isinstance(arg, NutzerProfil):
                return self._berechne_jahrliche_zulage(
                    arg,
                    0,
                ) / 12.0

        raise ValueError(
            "Für die Berechnung der monatlichen Förderung "
            "wird ein NutzerProfil benötigt."
        )

    def berechne_monatliche_details(
        self,
        aktueller_monat: datetime,
        profil: NutzerProfil,
        steuer_rechner: SteuerRechner,
    ) -> tuple[float, float, float, float]:
        start_dt = self._parse_start_datum()

        if aktueller_monat < start_dt:
            return 0.0, 0.0, 0.0, 0.0

        jahr_index = aktueller_monat.year - start_dt.year

        foerderung = (
            self._berechne_jahrliche_zulage(
                profil,
                jahr_index,
            )
            / 12.0
        )

        beitrag = self.monatlicher_eigenbeitrag

        return (
            beitrag,
            0.0,
            foerderung,
            beitrag + foerderung,
        )

    def berechne_monatliche_steuerersparnis(
        self,
        profil: NutzerProfil,
        steuer_rechner: SteuerRechner,
    ) -> float:
        zulage = (
            self._berechne_jahrliche_zulage(
                profil,
                0,
            )
            / 12.0
        )

        return steuer_rechner.berechne_altersvorsorge_steuerentlastung(
            profil.aktuelles_brutto_monat,
            self.monatlicher_eigenbeitrag,
            zulage,
        )

    def berechne_monatliche_netto_eigenleistung(
        self,
        profil: NutzerProfil,
        steuer_rechner: SteuerRechner,
        aktueller_monat: datetime | None = None,
    ) -> float:
        return max(
            0.0,
            self.monatlicher_eigenbeitrag,
        )

    def berechne_endkapital_nominal(
        self,
        profil: NutzerProfil,
    ) -> float:
        monate = profil.berechne_monate_fuer_zeitraum(
            self.start_datum
        )

        if monate <= 0:
            return 0.0

        netto_rendite_p_a = (
            self.erwartete_rendite_prozent
            - self.kostenquote_prozent
        )
        monatlicher_zins = self._monatlicher_zins(netto_rendite_p_a)

        annualer_beitrag = self.monatlicher_eigenbeitrag * 12

        def subsidized_beitraege():
            for monat_index in range(monate):
                jahr = monat_index // 12
                zulage = self._berechne_jahrliche_zulage(profil, jahr)
                yield min(annualer_beitrag, AV_SUBSIDIZED_CAP) / 12.0 + zulage / 12.0

        def ueberzahlung_beitraege():
            monatlicher_ueberhang = max(
                0.0,
                annualer_beitrag - AV_SUBSIDIZED_CAP,
            ) / 12.0
            return (monatlicher_ueberhang for _ in range(monate))

        subsidized_capital = self._kapitalisiere_monatliche_beitraege(
            0.0,
            monatlicher_zins,
            subsidized_beitraege(),
        )
        ueberzahlung_capital = self._kapitalisiere_monatliche_beitraege(
            0.0,
            monatlicher_zins,
            ueberzahlung_beitraege(),
        )
        return subsidized_capital + ueberzahlung_capital
