import pytest
from dataclasses import replace
from datetime import datetime
from domain.profil import NutzerProfil
from domain.steuer_rechner import SteuerRechner
from application.renten_projektion import RentenProjektion
from domain.produkte.gesetzliche_rente import GesetzlicheRente
from domain.produkte.betriebliche_altersvorsorge import BetriebsrentebAV
from domain.produkte.altersvorsorgedepot import AltersvorsorgeDepot
from domain.produkte.etf_sparplan import ETFSparplan
from domain.jahresparameter import jahresparameter
from presentation.renten_report import generiere_renten_report


@pytest.fixture
def profil():
    return NutzerProfil(
        geburtsdatum="1995-01-01",
        renteneintrittsdatum="2062-01-01",
        wunschrente_heutige_kaufkraft=3000.0,
        aktuelles_brutto_monat=4500.0,
        inflation_prozent=2.0,
        gehaltssteigerung_prozent=1.5,
        anzahl_kinder=1,
        kindergeburtsjahre=[2025],
    )


@pytest.fixture
def steuer_rechner():
    return SteuerRechner(
        kv_pv_satz_voll=18.5,
        kv_pv_satz_ermässigt=11.3,
        persoenlicher_steuersatz=20.0,
        abgeltungsteuersatz_prozent=25.0,
        solidaritaetszuschlag_prozent=5.5,
        kirchensteuer_prozent=0.0,
        teilfreistellung_prozent=70.0,
    )


@pytest.fixture
def projektion(profil, steuer_rechner):
    return RentenProjektion(profil=profil, steuer_rechner=steuer_rechner)


@pytest.fixture
def gesetzliche_rente():
    return GesetzlicheRente(
        aktuelle_rentenansprueche=1000.0,
        rentenanpassung_prozent=1.5,
        abgaben_typ="gesetzlich",
        aktueller_rentenwert=42.52,
        durchschnittsentgelt=51944.0,
        rv_bbg_jahr=101400.0,
    )


@pytest.fixture
def bav():
    return BetriebsrentebAV(
        start_datum="2025-01-01",
        monatlicher_beitrag_mitarbeiter=100.0,
        arbeitgeber_zuschuss_prozent=15.0,
        erwartete_rendite_prozent=4.0,
        kostenquote_prozent=1.03,
        startkapital=0.0,
        startkapital_datum="2025-01-01",
        dynamik_prozent=0.0,
        abgaben_typ="bav",
    )


@pytest.fixture
def av_depot():
    return AltersvorsorgeDepot(
        start_datum="2025-01-01",
        monatlicher_eigenbeitrag=150.0,
        erwartete_rendite_prozent=6.0,
        kostenquote_prozent=0.2,
        abgaben_typ="altersvorsorgedepot",
    )


@pytest.fixture
def etf_sparplan():
    return ETFSparplan(
        start_datum="2025-01-01",
        monatlicher_sparplan=200.0,
        erwartete_rendite_prozent=6.0,
        kostenquote_prozent=0.2,
        startkapital=0.0,
        abgaben_typ="etf",
    )


def test_gesetzliche_rente_endkapital(gesetzliche_rente, profil):
    kapital = gesetzliche_rente.berechne_endkapital_nominal(profil)
    assert kapital == 0.0


def test_gesetzliche_rente_brutto(gesetzliche_rente, profil):
    brutto = gesetzliche_rente.berechne_brutto_nominal(profil)
    assert brutto > 1000.0


def test_bav_endkapital(bav, profil):
    kapital = bav.berechne_endkapital_nominal(profil)
    assert kapital > 0.0


def test_bav_startkapital_datum_verschiebt_nicht_den_beitragsbeginn(profil):
    parameter = {
        "start_datum": "2025-12-01",
        "monatlicher_beitrag_mitarbeiter": 200.0,
        "arbeitgeber_zuschuss_prozent": 15.0,
        "erwartete_rendite_prozent": 5.0,
        "kostenquote_prozent": 1.03,
        "abgaben_typ": "bav",
    }
    ohne_startkapital = BetriebsrentebAV(**parameter)
    mit_startkapital = BetriebsrentebAV(
        **parameter,
        startkapital=18_000.0,
        startkapital_datum="2026-09-01",
    )

    monatlicher_zins = (1 + (5.0 - 1.03) / 100) ** (1 / 12) - 1
    monate_startkapital = profil.berechne_monate_fuer_zeitraum("2026-09-01")
    erwartetes_startkapital = 18_000.0 * (1 + monatlicher_zins) ** monate_startkapital

    assert mit_startkapital.berechne_endkapital_nominal(profil) == pytest.approx(
        ohne_startkapital.berechne_endkapital_nominal(profil)
        + erwartetes_startkapital
    )


def test_bav_projektion_zeigt_beitraege_vor_startkapital_datum(
    profil,
    steuer_rechner,
):
    profil = replace(profil, renteneintrittsdatum="2027-06-01")
    bav = BetriebsrentebAV(
        start_datum="2025-12-01",
        monatlicher_beitrag_mitarbeiter=200.0,
        arbeitgeber_zuschuss_prozent=15.0,
        erwartete_rendite_prozent=5.0,
        kostenquote_prozent=1.03,
        startkapital=18_000.0,
        startkapital_datum="2026-09-01",
    )
    renten_projektion = RentenProjektion(profil, steuer_rechner)
    renten_projektion.produkt_hinzufuegen(bav)
    projektion = renten_projektion.berechne_monatliche_projektion()

    kapital_vor_startkapital = projektion.loc[
        projektion["datum"] == datetime(2026, 5, 1),
        "kapital",
    ].iloc[0]
    kapital_am_startkapital_datum = projektion.loc[
        projektion["datum"] == datetime(2026, 9, 1),
        "kapital",
    ].iloc[0]

    assert 0 < kapital_vor_startkapital < bav.startkapital
    assert kapital_am_startkapital_datum > bav.startkapital


def test_av_depot_endkapital(av_depot, profil):
    kapital = av_depot.berechne_endkapital_nominal(profil)
    assert kapital > 0.0


def test_av_depot_foerderung_mit_kind(av_depot, profil):
    foerderung = av_depot.berechne_monatliche_foerderung(profil)
    assert foerderung > 0.0


@pytest.mark.parametrize(
    ("monatlicher_beitrag", "erwartete_grundzulage"),
    [
        (9.0, 0.0),
        (10.0, 5.0),
        (30.0, 15.0),
        (150.0, 45.0),
    ],
)
def test_av_depot_beitragsproportionale_grundzulage(
    monatlicher_beitrag,
    erwartete_grundzulage,
):
    profil = NutzerProfil(
        geburtsdatum="1990-01-01",
        renteneintrittsdatum="2057-01-01",
        wunschrente_heutige_kaufkraft=3000.0,
        aktuelles_brutto_monat=4500.0,
        anzahl_kinder=0,
    )
    depot = AltersvorsorgeDepot(
        start_datum="2027-01-01",
        monatlicher_eigenbeitrag=monatlicher_beitrag,
    )
    monatliche_foerderung = depot.berechne_monatliche_foerderung(profil)
    assert monatliche_foerderung == pytest.approx(erwartete_grundzulage)


def test_av_depot_kinderzulage_ist_beitragsproportional():
    profil = NutzerProfil(
        geburtsdatum="1990-01-01",
        renteneintrittsdatum="2057-01-01",
        wunschrente_heutige_kaufkraft=3000.0,
        aktuelles_brutto_monat=4500.0,
        anzahl_kinder=1,
        kindergeburtsjahre=[2025],
    )
    depot = AltersvorsorgeDepot(
        start_datum="2027-01-01",
        monatlicher_eigenbeitrag=10.0,
    )
    assert depot._berechne_kinderzulage(
        jahres_beitrag=120.0,
        kalenderjahr=2027,
        profil=profil,
    ) == 120.0


def test_av_depot_berufseinsteigerbonus_einmalig():
    profil = NutzerProfil(
        geburtsdatum="2003-01-01",
        renteneintrittsdatum="2068-01-01",
        wunschrente_heutige_kaufkraft=3000.0,
        aktuelles_brutto_monat=4500.0,
    )
    depot = AltersvorsorgeDepot(
        start_datum="2027-01-01",
        monatlicher_eigenbeitrag=10.0,
    )
    assert depot._berechne_grundzulage(
        jahres_beitrag=120.0,
        jahr_index=0,
        profil=profil,
    ) == 260.0
    assert depot._berechne_grundzulage(
        jahres_beitrag=120.0,
        jahr_index=1,
        profil=profil,
    ) == 60.0


def test_etf_endkapital(etf_sparplan, profil):
    kapital = etf_sparplan.berechne_endkapital_nominal(profil)
    assert kapital > 0.0


def test_etf_standard_entnahme_bei_nullzins(profil):
    etf = ETFSparplan(
        start_datum="2025-01-01",
        monatlicher_sparplan=100.0,
        entnahme_dauer_monate=120,
        entnahmezins_p_a=0.0,
    )

    assert etf.berechne_brutto_nominal(profil, 12_000.0) == 100.0


@pytest.mark.parametrize(
    ("start", "ende", "erwartete_monate"),
    [
        ("2025-01-31", "2025-02-28", 0),
        ("2025-01-31", "2025-03-01", 1),
        ("2025-06-01", "2026-06-01", 12),
    ],
)
def test_berechne_monate_zwischen(start, ende, erwartete_monate):
    assert NutzerProfil.berechne_monate_zwischen(start, ende) == erwartete_monate


def test_jahresparameter_2027():
    p = jahresparameter(2027)
    assert p.kv_bbg_monat == 6375.00
    assert p.rv_bbg_monat == 8850.00
    assert p.alv_bbg_monat == 8850.00
    assert p.est_grundfreibetrag == 12564.0
    assert p.est_zone3_grenze == 70600.0
    assert p.est_zone4_grenze == 249999.0
    assert p.est_zone5_grenze == 279999.0
    assert p.est_tarif_entwurf_2027 is True


def test_einkommensteuer_2027_tarif():
    steuer = SteuerRechner()
    assert steuer.berechne_einkommensteuer(12564, 2027) == 0.0
    assert steuer.berechne_einkommensteuer(300000, 2027) > (
        steuer.berechne_einkommensteuer(279999, 2027)
    )


def test_renten_report(projektion, gesetzliche_rente, bav, av_depot, etf_sparplan):
    projektion.produkt_hinzufuegen(gesetzliche_rente)
    projektion.produkt_hinzufuegen(bav)
    projektion.produkt_hinzufuegen(av_depot)
    projektion.produkt_hinzufuegen(etf_sparplan)
    generiere_renten_report(projektion)


def test_csv_export(projektion, gesetzliche_rente, bav, av_depot, etf_sparplan):
    from presentation.csv_export import CsvExport
    projektion.produkt_hinzufuegen(gesetzliche_rente)
    projektion.produkt_hinzufuegen(bav)
    projektion.produkt_hinzufuegen(av_depot)
    projektion.produkt_hinzufuegen(etf_sparplan)
    export = CsvExport(projektion=projektion)
    export.exportiere_monatliche_projektion("test_renten_verlauf.csv")
