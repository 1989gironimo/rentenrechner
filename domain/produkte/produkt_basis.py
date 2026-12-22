from abc import ABC, abstractmethod
from datetime import datetime
from typing import Iterable, Tuple

from domain.profil import NutzerProfil
from domain.steuer_rechner import SteuerRechner


class VorsorgeProdukt(ABC):
    is_gesetzlich: bool = False

    @abstractmethod
    def name(self) -> str:
        pass

    def berechne_brutto_nominal(
        self,
        profil: NutzerProfil,
        endkapital: float | None = None,
    ) -> float:
        if endkapital is None:
            endkapital = self.berechne_endkapital_nominal(profil)
        if endkapital <= 0:
            return 0.0

        renten_monate = self.entnahme_dauer_monate
        renten_zins = (1 + self.entnahmezins_p_a / 100 / 12) - 1
        if renten_zins == 0:
            return endkapital / renten_monate
        return (
            endkapital
            * renten_zins
            * (1 + renten_zins) ** renten_monate
            / ((1 + renten_zins) ** renten_monate - 1)
        )

    def berechne_netto_nominal(
        self,
        profil: NutzerProfil,
        steuer_rechner: SteuerRechner,
        endkapital: float | None = None,
    ) -> float:
        brutto = self.berechne_brutto_nominal(profil, endkapital)
        return steuer_rechner.berechne_netto_aus_brutto(
            brutto,
            self.abgaben_typ,
        )

    @abstractmethod
    def berechne_endkapital_nominal(self, profil: NutzerProfil) -> float:
        pass

    @abstractmethod
    def berechne_monatliche_netto_eigenleistung(
        self,
        profil: NutzerProfil,
        steuer_rechner: SteuerRechner,
        aktueller_monat: datetime | None = None,
    ) -> float:
        pass

    @staticmethod
    def _monatlicher_zins(netto_rendite_p_a: float) -> float:
        return (1 + netto_rendite_p_a / 100) ** (1 / 12) - 1

    @staticmethod
    def _kapitalisiere_monatliche_beitraege(
        startkapital: float,
        monatlicher_zins: float,
        monatliche_beitraege: Iterable[float],
    ) -> float:
        kapital = startkapital
        for beitrag in monatliche_beitraege:
            kapital = kapital * (1 + monatlicher_zins) + beitrag
        return kapital

    @abstractmethod
    def berechne_monatliche_details(
        self,
        aktueller_monat: datetime,
        profil: NutzerProfil,
        steuer_rechner: SteuerRechner,
    ) -> Tuple[float, float, float, float]:
        """Return net own contribution, employer contribution, grant, and savings amount."""
        pass

    def berechne_monatliche_sparbelastung_am_ende(
        self,
        profil: NutzerProfil,
        steuer_rechner: SteuerRechner,
    ) -> float:
        """Berechnet die letzte Monatsbelastung vor Renteneintritt über die Produktdetails."""
        start_datum = getattr(self, "start_datum", None)
        if isinstance(start_datum, str):
            start_datum = datetime.fromisoformat(start_datum).date()
        elif isinstance(start_datum, datetime):
            start_datum = start_datum.date()
        renten_dt = profil._renteneintrittsdatum_obj
        if start_datum is not None and renten_dt <= start_datum:
            return 0.0

        if renten_dt.month == 1:
            letzter_beitragsmonat = datetime(renten_dt.year - 1, 12, 1)
        else:
            letzter_beitragsmonat = datetime(renten_dt.year, renten_dt.month - 1, 1)

        if start_datum is not None and letzter_beitragsmonat.date() < start_datum:
            return 0.0

        netto, *_ = self.berechne_monatliche_details(
            letzter_beitragsmonat,
            profil,
            steuer_rechner,
        )
        return netto
