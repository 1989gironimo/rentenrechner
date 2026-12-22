"""Berechnung und Ergebnisanzeige."""

import streamlit as st
from io import StringIO
from contextlib import redirect_stdout

from application.modellaufbau import erstelle_rechner
from presentation.csv_export import CsvExport
from presentation.kapitalverlauf import KapitalVerlauf
from presentation.renten_report import generiere_renten_report


def _generate_csv(projektion):
    """Erzeugt die monatliche Projektion als CSV-String im Speicher."""
    return CsvExport(projektion).erstelle_csv_string()


def render_ergebnis(profil_values, produkte_config):
    st.divider()

    if not st.button("🚀 Berechnung starten", type="primary", width="stretch"):
        return

    with st.spinner("Berechnung läuft... Das kann einen Moment dauern."):
        try:
            profil_daten = {
                "geburtsdatum": profil_values["geburtsdatum"],
                "renteneintritt": profil_values["renteneintritt"],
                "wunschrente": profil_values["wunschrente"],
                "brutto": profil_values["brutto"],
                "inflation": profil_values["inflation"],
                "gehaltssteigerung": profil_values["gehaltssteigerung"],
                "anzahl_kinder": int(profil_values.get("anzahl_kinder", 0)),
                "kindergeburtsjahre": profil_values.get("kindergeburtsjahre", []),
            }
            steuer_daten = {
                "kv_pv_voll": profil_values["kv_pv_voll"],
                "kv_pv_erm": profil_values["kv_pv_erm"],
                "steuersatz": profil_values["steuersatz"],
                "abgeltung": profil_values["abgeltung"],
                "soli": profil_values["soli"],
                "kirchen": profil_values["kirchen"],
                "teilfrei": profil_values["teilfrei"],
            }
            rechner = erstelle_rechner(
                profil_daten,
                steuer_daten,
                produkte_config,
            )
            report_buffer = StringIO()
            with redirect_stdout(report_buffer):
                generiere_renten_report(rechner)
            report_text = report_buffer.getvalue()

            csv_data = _generate_csv(rechner)

            st.success("Berechnung abgeschlossen!")

            gesamt_kapital = rechner.berechne_gesamt_endkapital_nominal()

            st.subheader("📊 Ergebnisübersicht")
            st.metric("Gesamtes Vermögen zum Renteneintritt", f"{gesamt_kapital:,.2f} €")

            st.subheader("📈 Kapitalverlauf")
            verlauf = KapitalVerlauf(rechner)
            fig = verlauf.plot_streamlit()
            if fig:
                st.plotly_chart(fig, width="stretch")
            else:
                st.info("Keine kapitalbildenden Produkte zur Visualisierung vorhanden.")

            st.subheader("📝 Detaillierter Report")
            st.text(report_text)

            st.subheader("📥 Export")
            if csv_data:
                st.download_button(
                    label="CSV herunterladen (renten_verlauf.csv)",
                    data=csv_data,
                    file_name="renten_verlauf.csv",
                    mime="text/csv",
                )
            else:
                st.info("Keine gültigen Produkte für den CSV-Export gefunden.")

        except Exception as e:
            st.error(f"Fehler bei der Berechnung: {e}")
            st.exception(e)