import streamlit as st
import pandas as pd
from db import get_conn, GRUPPO_2, now_it

def render_admin_panel():
    st.title("🛠️ Pannello Manutenzione & Admin — Post-Vis")
    if st.session_state.get("ruolo") != "ADMIN":
        st.error("Accesso riservato al profilo ADMIN.")
        return

    tab1, tab2, tab3, tab4 = st.tabs([
        "👥 Turnisti & Ruoli",
        "🏪 Punti Vendita (PV)",
        "🔧 Tipologie Guasti",
        "📊 Report Centrale & Verbali"
    ])

    # --- TAB 1: TURNISTI E RUOLI ---
    with tab1:
        conn = get_conn()
        c = conn.cursor()
        c.execute("SELECT id, nome, ruolo, stato FROM operatori ORDER BY nome ASC")
        ops = c.fetchall()
        conn.close()

        admin_attivi = sum(1 for o in ops if str(o[2]).upper() == "ADMIN" and str(o[3]).upper() == "ATTIVO")

        c_left, c_right = st.columns([1.2, 1])
        with c_left:
            st.subheader("Elenco Turnisti")
            df_op = pd.DataFrame(ops, columns=["ID", "Nome", "Ruolo", "Stato"])
            st.dataframe(df_op, use_container_width=True, hide_index=True)

        with c_right:
            st.subheader("Aggiungi / Modifica Turnista")
            with st.form("form_nuovo_op", clear_on_submit=True):
                nuovo_nome = st.text_input("Nome e Cognome Turnista *")
                nuovo_ruolo = st.selectbox("Ruolo", ["OPERATORE", "ADMIN"])
                if st.form_submit_button("➕ Aggiungi Turnista", type="primary", use_container_width=True):
                    if nuovo_nome.strip():
                        try:
                            conn = get_conn()
                            c = conn.cursor()
                            c.execute("INSERT INTO operatori (nome, ruolo, stato) VALUES (%s, %s, 'ATTIVO')",
                                      (nuovo_nome.strip(), nuovo_ruolo))
                            conn.commit()
                            conn.close()
                            st.toast(f"✅ Turnista {nuovo_nome.strip()} aggiunto!")
                            st.rerun()
                        except Exception:
                            st.error("Turnista già presente in elenco.")

            if ops:
                st.divider()
                op_map = {f"[{o[3]} - {o[2]}] {o[1]}": o for o in ops}
                scelta_op = st.selectbox("Seleziona Turnista da gestire:", list(op_map.keys()))
                sel = op_map[scelta_op]
                b1, b2 = st.columns(2)
                if b1.button("🔄 Attiva / Cessa", use_container_width=True):
                    nuovo_stato = "CESSATO" if str(sel[3]).upper() == "ATTIVO" else "ATTIVO"
                    if nuovo_stato == "CESSATO" and str(sel[2]).upper() == "ADMIN" and admin_attivi <= 1:
                        st.error("Bloccato: deve restare almeno un profilo ADMIN attivo!")
                    else:
                        conn = get_conn()
                        c = conn.cursor()
                        c.execute("UPDATE operatori SET stato = %s WHERE id = %s", (nuovo_stato, sel[0]))
                        conn.commit()
                        conn.close()
                        st.rerun()
                if b2.button("🛡️ Cambia Ruolo", use_container_width=True):
                    nuovo_r = "OPERATORE" if str(sel[2]).upper() == "ADMIN" else "ADMIN"
                    if nuovo_r == "OPERATORE" and admin_attivi <= 1:
                        st.error("Bloccato: deve restare almeno un profilo ADMIN attivo!")
                    else:
                        conn = get_conn()
                        c = conn.cursor()
                        c.execute("UPDATE operatori SET ruolo = %s WHERE id = %s", (nuovo_r, sel[0]))
                        conn.commit()
                        conn.close()
                        st.rerun()

    # --- TAB 2: PUNTI VENDITA ---
    with tab2:
        conn = get_conn()
        c = conn.cursor()
        c.execute("SELECT id, insegna, punto_vendita, stato FROM anagrafica_pv ORDER BY insegna ASC, punto_vendita ASC")
        pvs = c.fetchall()
        conn.close()

        c_pv1, c_pv2 = st.columns([1.3, 1])
        with c_pv1:
            st.subheader("Anagrafica Insegne e Punti Vendita")
            if pvs:
                st.dataframe(pd.DataFrame(pvs, columns=["ID", "Insegna", "Punto Vendita", "Stato"]), use_container_width=True, hide_index=True)
            else:
                st.info("Nessun Punto Vendita in anagrafica. Aggiungili qui a destra.")
        with c_pv2:
            st.subheader("Aggiungi / Gestisci PV")
            with st.form("form_nuovo_pv", clear_on_submit=True):
                ins_in = st.text_input("Insegna / Catena *")
                pv_in = st.text_input("Ubicazione / Punto Vendita *")
                if st.form_submit_button("➕ Salva Punto Vendita", type="primary", use_container_width=True):
                    if ins_in.strip() and pv_in.strip():
                        try:
                            conn = get_conn()
                            c = conn.cursor()
                            c.execute("INSERT INTO anagrafica_pv (insegna, punto_vendita, stato) VALUES (%s, %s, 'ATTIVO')",
                                      (ins_in.strip(), pv_in.strip()))
                            conn.commit()
                            conn.close()
                            st.toast("✅ Punto Vendita salvato!")
                            st.rerun()
                        except Exception:
                            st.error("Punto Vendita già presente in anagrafica.")
            if pvs:
                st.divider()
                pv_map = {f"[{p[3]}] {p[1]} - {p[2]}": p for p in pvs}
                scelta_pv = st.selectbox("Attiva / Cessa Punto Vendita:", list(pv_map.keys()))
                sel_pv = pv_map[scelta_pv]
                if st.button("🔄 Attiva / Cessa PV", use_container_width=True):
                    nuovo_st = "CESSATO" if str(sel_pv[3]).upper() == "ATTIVO" else "ATTIVO"
                    conn = get_conn()
                    c = conn.cursor()
                    c.execute("UPDATE anagrafica_pv SET stato = %s WHERE id = %s", (nuovo_st, sel_pv[0]))
                    conn.commit()
                    conn.close()
                    st.rerun()

    # --- TAB 3: TIPOLOGIE GUASTI TECNICI ---
    with tab3:
        conn = get_conn()
        c = conn.cursor()
        c.execute("SELECT id, tipologia, stato FROM tipologie_guasti ORDER BY id ASC")
        tips = c.fetchall()
        conn.close()

        t1, t2 = st.columns([1.3, 1])
        with t1:
            st.subheader("Tipologie Guasti Tecnici")
            st.dataframe(pd.DataFrame(tips, columns=["ID", "Tipologia", "Stato"]), use_container_width=True, hide_index=True)
        with t2:
            with st.form("form_tipologia", clear_on_submit=True):
                nuova_tip = st.text_input("Nuova Tipologia Guasto *")
                if st.form_submit_button("➕ Aggiungi Tipologia", type="primary", use_container_width=True):
                    if nuova_tip.strip():
                        try:
                            conn = get_conn()
                            c = conn.cursor()
                            c.execute("INSERT INTO tipologie_guasti (tipologia, stato) VALUES (%s, 'ATTIVO')", (nuova_tip.strip(),))
                            conn.commit()
                            conn.close()
                            st.rerun()
                        except Exception:
                            st.error("Tipologia già presente.")
            if tips:
                tip_map = {f"[{t[2]}] {t[1]}": t for t in tips}
                sel_tip = tip_map[st.selectbox("Attiva / Cessa Tipologia:", list(tip_map.keys()))]
                if st.button("🔄 Attiva / Cessa Tipologia", use_container_width=True):
                    ns = "CESSATO" if str(sel_tip[2]).upper() == "ATTIVO" else "ATTIVO"
                    conn = get_conn()
                    c = conn.cursor()
                    c.execute("UPDATE tipologie_guasti SET stato = %s WHERE id = %s", (ns, sel_tip[0]))
                    conn.commit()
                    conn.close()
                    st.rerun()

    # --- TAB 4: REPORT CENTRALE & VERBALI TURNO ---
    with tab4:
        st.subheader("📤 Report Inefficienze Tecniche Aperte (Centrale Operativa)")
        conn = get_conn()
        c = conn.cursor()
        c.execute("""SELECT id, insegna, punto_vendita, categoria, COALESCE(sottocategoria, 'Non specificata'),
                            data_inizio, operatore_apertura, note
                     FROM postit_attivi WHERE stato = 'Aperto' AND categoria IN ('Inefficienza', 'Manutenzione')
                     ORDER BY id DESC""")
        rep_rows = c.fetchall()
        c.execute("SELECT id, operatore, inizio_turno, fine_turno, aperti, modificati, chiusi, attivi_lasciati, scaduti_lasciati, dettaglio_consegna FROM verbali_turno ORDER BY id DESC LIMIT 30")
        verb_rows = c.fetchall()
        conn.close()

        if rep_rows:
            df_rep = pd.DataFrame(rep_rows, columns=["ID Ticket", "Insegna", "Punto Vendita", "Categoria", "Tipologia Guasto", "Data Apertura", "Operatore", "Descrizione Anomalia"])
            st.dataframe(df_rep, use_container_width=True, hide_index=True)
            csv_data = df_rep.to_csv(index=False, sep=";").encode("utf-8-sig")
            st.download_button("📥 Scarica Report Inefficienze (.CSV per Excel)", csv_data,
                               file_name=f"Report_Inefficienze_{now_it().strftime('%Y-%m-%d_%H-%M')}.csv",
                               mime="text/csv", type="primary")
        else:
            st.info("Nessuna inefficienza tecnica aperta da segnalare alla Centrale.")

        st.divider()
        st.subheader("📋 Ultimi Verbali di Fine Turno")
        if verb_rows:
            df_v = pd.DataFrame(verb_rows, columns=["ID", "Operatore", "Inizio", "Fine", "Aperti", "Mod/Pror", "Chiusi", "Attivi", "Scaduti", "Dettaglio"])
            st.dataframe(df_v.drop(columns=["Dettaglio"]), use_container_width=True, hide_index=True)
            sel_v = st.selectbox("Leggi dettaglio verbale ID:", [f"#{v[0]} - {v[1]} ({v[3]})" for v in verb_rows])
            vid = int(sel_v.split(" ")[0].replace("#", ""))
            testo_v = next((v[9] for v in verb_rows if v[0] == vid), "")
            st.text_area("Contenuto Verbale:", value=testo_v, height=200)
        else:
            st.info("Nessun verbale registrato finora.")
