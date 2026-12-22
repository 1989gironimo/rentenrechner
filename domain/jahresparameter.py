from dataclasses import dataclass


"""
Pflegehinweis fuer neue Jahresparameter
=====================================

Ein neues Jahr wird hier nicht durch pauschales Fortschreiben versteckt:
1. Offizielle Werte fuer das Jahr pruefen und die Quelle/Verkuendigung
   (Bundesregierung, Sozialversicherungsrechengroessen-Verordnung,
   Bundesgesetzblatt oder Bundeskabinett-/Gesetzesentwurf) dokumentieren.
2. Den passenden bestehenden PARAMETER_20xx-Block als Vorlage kopieren.
3. Einen neuen PARAMETER_20xx-Block hinzufuegen und alle fuer dieses Jahr
   bekannten Werte ersetzen:
   - kuenftige oder noch nicht verkuendete Werte niemals als bereits
     gesetzlich feststehend kennzeichnen
   - grundfreibetrag / est_* fuer die Einkommensteuer
   - kv_bbg_monat / rv_bbg_monat / alv_bbg_monat
   - KV-, Pflege-, Renten- und Arbeitslosenbeitraege
   - bav_kv_freibetrag_monat und etf_basiszinssatz_prozent
   - fuer gesetzlich geaenderte Foerderwerte auch av_* / entsprechende
     Klassenwerte aktualisieren
4. In jahresparameter() eine genaue if jahr == 20xx: ...-Rueckgabe
   hinzufuegen. Nicht den vorherigen Block allgemein fortschreiben:
   Folgejahre sollen nur explizit als Modellannahme gekennzeichnet werden.
5. Falls sich die Einkommensteuertarifstruktur ändert, berechne_
   einkommensteuer() in domain/steuer_rechner.py erweitern. Die neuen Grenzwerte
   gehoeren in est_zone2_grenze bis est_zone6_intercept; eine neue Tarifstufe
   braucht einen neuen Koeffizienten bzw. Abfangwert und einen Test.
6. tests/test_report.py um konkrete Grenzwerte und mindestens einen Steuer-
   Grenzwerttest ergaenzen. tests/test_config.py prueft nur Produktflags.
7. README.md und gegebenenfalls config.example.json aktualisieren.

Statuskennzeichnung:
- PARAMETER_2026: amtlich feststehendes Referenzjahr.
- PARAMETER_2027: Sozialversicherungswerte amtlich feststehend; die
  Einkommensteuerwerte folgen dem Entwurf zum Einkommensteuerreformgesetz
  2027 und sind deshalb ueber est_tarif_entwurf_2027 gekennzeichnet.
- PARAMETER fuer Jahre > 2027 darf nur solange eine Modellannahme sein,
  bis fuer das Jahr ein eigener Block mit einem expliziten Status hinzukommt.
"""


@dataclass(frozen=True)
class Jahresparameter:
    """Jahresscharfe gesetzliche Werte und Modellannahmen fuer die Berechnung."""

    jahr: int
    grundfreibetrag: float
    kv_bbg_monat: float
    rv_bbg_monat: float
    alv_bbg_monat: float
    kv_allgemein_prozent: float
    kv_zusatzbeitrag_prozent: float
    pv_prozent: float
    pv_kinderlosenzuschlag_prozent: float
    rv_prozent: float
    alv_prozent: float
    bav_kv_freibetrag_monat: float
    etf_basiszinssatz_prozent: float

    # Altersvorsorgedepot (ab 2027)
    av_min_jahresbeitrag: float = 120.0
    av_grundzulage_max: float = 540.0
    av_kinderzulage_max: float = 300.0
    av_first_grant_limit: float = 360.0
    av_first_grant_rate: float = 50.0
    av_second_grant_rate: float = 25.0
    av_subsidized_cap: float = 1800.0
    av_berufseinsteiger_bonus: float = 200.0

    # Einkommensteuer (Veranlagungsjahr)
    est_grundfreibetrag: float = 12348.0
    est_zone2_grenze: float = 17799.0
    est_zone3_grenze: float = 69878.0
    est_zone4_grenze: float = 277825.0
    est_zone5_grenze: float = 277825.0
    est_zone2_a: float = 914.51
    est_zone2_b: float = 1400.0
    est_zone3_a: float = 173.10
    est_zone3_b: float = 2397.0
    est_zone3_c: float = 1034.87
    est_zone4_intercept: float = 11135.63
    est_zone5_intercept: float = 19470.38
    est_zone6_intercept: float = 19470.38
    est_tarif_entwurf_2027: bool = False


# Referenzjahr 2026: gesetzlich/amtlich feststehende Werte.
# Quellen: Sozialversicherungsrechengroessen-Verordnung 2026 sowie § 32a EStG
# in der fuer 2026 geltenden Fassung.
PARAMETER_2026 = Jahresparameter(
    jahr=2026,
    grundfreibetrag=12348.0,
    kv_bbg_monat=5812.50,
    rv_bbg_monat=8450.00,
    alv_bbg_monat=8450.00,
    kv_allgemein_prozent=14.6,
    kv_zusatzbeitrag_prozent=2.9,
    pv_prozent=3.6,
    pv_kinderlosenzuschlag_prozent=0.6,
    rv_prozent=18.6,
    alv_prozent=2.6,
    bav_kv_freibetrag_monat=197.75,
    etf_basiszinssatz_prozent=2.53,
)

# Jahr 2027:
# - KV-/RV-/ALV-Rechengrossen sind ueber die Sozialversicherungsrechengroessen-
#   Verordnung 2027 festgelegt.
# - Die ESt-Werte sind Entwurfswerte des Einkommensteuerreformgesetzes 2027.
#   est_tarif_entwurf_2027 kennzeichnet diese Tarifvariante fuer Pruefungen.
# Offizielle Quellen:
# https://www.bundesregierung.de/breg-de/aktuelles/beitragsbemessungsgrenzen-2027-2454638
# https://www.bundesfinanzministerium.de/Content/DE/Gesetzestexte/Gesetze_Gesetzesvorhaben/Abteilungen/Abteilung_IV/21_Legislaturperiode/2026-08-18-EStReformG-2027/0-Gesetz.html
PARAMETER_2027 = Jahresparameter(
    jahr=2027,
    grundfreibetrag=12564.0,
    kv_bbg_monat=6375.00,
    rv_bbg_monat=8850.00,
    alv_bbg_monat=8850.00,
    kv_allgemein_prozent=14.6,
    kv_zusatzbeitrag_prozent=2.9,
    pv_prozent=3.6,
    pv_kinderlosenzuschlag_prozent=0.6,
    rv_prozent=18.6,
    alv_prozent=2.6,
    bav_kv_freibetrag_monat=212.50,
    etf_basiszinssatz_prozent=2.53,
    est_grundfreibetrag=12564.0,
    est_zone2_grenze=17799.0,
    est_zone3_grenze=70600.0,
    est_zone4_grenze=249999.0,
    est_zone5_grenze=279999.0,
    est_zone2_a=952.24,
    est_zone2_b=1400.0,
    est_zone3_a=170.74,
    est_zone3_b=2397.0,
    est_zone3_c=993.86,
    est_zone4_intercept=11241.73,
    est_zone5_intercept=18741.70,
    est_zone6_intercept=24341.68,
    est_tarif_entwurf_2027=True,
)


def jahresparameter(jahr: int) -> Jahresparameter:
    # Rueckgaben fuer konkrete Jahre immer vor der allgemeinen
    # Fortschreibung pruefen. Beim Hinzufuegen eines Jahres den passenden
    # PARAMETER_20xx-Block nach der Pflegeanleitung oben ergaenzen.
    if jahr <= 2026:
        return PARAMETER_2026
    if jahr == 2027:
        return PARAMETER_2027

    # Ab 2028: 2027er Werte werden transparent als Modellannahme fortgeschrieben.
    return Jahresparameter(**{
        **PARAMETER_2027.__dict__,
        "jahr": jahr,
        "est_tarif_entwurf_2027": True,
    })
