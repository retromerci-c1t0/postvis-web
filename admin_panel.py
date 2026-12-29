import streamlit as st
import pandas as pd
import io
import zipfile
from db import get_conn, now_it

def render_admin_panel():
    is_admin = (st.session_state.get("ruolo") == "ADMIN")
    st.title("🛠️ Gestione Anagrafiche, Storico PV & Report")

    tabs_nomi = ["🏪 Famiglie & Punti Vendita", "🔍 Storico per Punto Vendita", "📊 Report Centrale & Verbali"]
    if is_admin:
        tabs_nomi.extend(["👥 Turnisti & PIN (Admin)", "🔧 Tipologie Guasti (Admin)"])

    tabs = st.tabs(tabs_nomi)

    # --- TAB 1: FAMIGLIE, PUNTI VENDITA E IMPORT CSV ---
    with tabs[0]:
        conn = get_conn(); c = conn.cursor()
        c.execute("SELECT id, insegna, punto_vendita, stato FROM anagrafica_pv ORDER BY insegna ASC, punto_vendita ASC")
        pvs = c.fetchall(); conn.close()
        famiglie = sorted(list({p[1] for p in pvs}))
        c_pv1, c_pv2 = st.columns([1.3, 1])

        with c_pv1:
            st.subheader("Elenco Famiglie e Punti Vendita")
            filtro_f = st.selectbox("Filtra tabella per Famiglia:", ["Tutte"] + famiglie)
            pvs_vis = [p for p in pvs if filtro_f == "Tutte" or p[1] == filtro_f]
            if pvs_vis:
                st.dataframe(pd.DataFrame(pvs_vis, columns=["ID", "Famiglia / Insegna", "Punto Vendita", "Stato"]), use_container_width=True, hide_index=True)
            else:
                st.info("Nessun Punto Vendita trovato.")

            with st.expander("📤 Importazione Massiva PV da CSV / Excel"):
                st.caption("Carica un file .CSV con due colonne: `insegna` e `punto_vendita` (separatore `;` o `,`).")
                up_csv = st.file_uploader("Seleziona file CSV", type=["csv"], key="up_pv_csv")
                if up_csv and st.button("🚀 Avvia Importazione PV", type="primary"):
                    raw_txt = up_csv.getvalue().decode("utf-8-sig", errors="replace")
                    sep = ";" if ";" in raw_txt.splitlines()[0] else ","
                    df_up = pd.read_csv(io.StringIO(raw_txt), sep=sep)
                    cols_l = [col.strip().lower() for col in df_up.columns]
                    df_up.columns = cols_l
                    if "insegna" in cols_l and "punto_vendita" in cols_l:
                        conn = get_conn(); c = conn.cursor(); ins_ok = 0
                        for _, r_csv in df_up.iterrows():
                            f_v, p_v = str(r_csv["insegna"]).strip(), str(r_csv["punto_vendita"]).strip()
                            if f_v and p_v and f_v != "nan" and p_v != "nan":
                                c.execute("INSERT INTO anagrafica_pv (insegna, punto_vendita, stato) VALUES (%s, %s, 'ATTIVO') ON CONFLICT DO NOTHING", (f_v, p_v))
                                ins_ok += c.rowcount
                        conn.commit(); conn.close()
                        st.toast(f"✅ Importati {ins_ok} nuovi Punti Vendita!")
                        st.rerun()
                    else:
                        st.error("Il CSV deve avere le intestazioni `insegna` e `punto_vendita`.")

        with c_pv2:
            st.subheader("➕ Nuovo Punto Vendita")
            with st.form("form_nuovo_pv", clear_on_submit=True):
                scelta_fam = st.selectbox("Famiglia / Insegna:", ["+ Nuova Famiglia..."] + famiglie)
                nuova_fam_txt = st.text_input("Se nuova, scrivi il nome Famiglia:")
                pv_in = st.text_input("Nome Punto Vendita *")
                if st.form_submit_button("💾 Salva Nuovo PV", type="primary", use_container_width=True):
                    fam_fin = nuova_fam_txt.strip() if scelta_fam == "+ Nuova Famiglia..." else scelta_fam
                    if fam_fin and pv_in.strip():
                        try:
                            conn = get_conn(); c = conn.cursor()
                            c.execute("INSERT INTO anagrafica_pv (insegna, punto_vendita, stato) VALUES (%s, %s, 'ATTIVO')", (fam_fin, pv_in.strip()))
                            conn.commit(); conn.close()
                            st.toast(f"✅ Aggiunto {fam_fin} - {pv_in.strip()}")
                            st.rerun()
                        except Exception:
                            st.error("Punto Vendita già presente in anagrafica.")
                    else:
                        st.warning("Compila sia Famiglia sia Punto Vendita.")

            if pvs:
                st.divider()
                st.subheader("✏️ Modifica o Attiva/Cessa PV")
                pv_map = {f"[{p[3]}] {p[1]} - {p[2]}": p for p in pvs}
                sel_pv = pv_map[st.selectbox("Seleziona Punto Vendita:", list(pv_map.keys()))]
                with st.form("form_mod_pv"):
                    idx_f = famiglie.index(sel_pv[1]) if sel_pv[1] in famiglie else 0
                    fam_m_sel = st.selectbox("Famiglia / Insegna:", ["+ Nuova Famiglia..."] + famiglie, index=idx_f + 1)
                    fam_m_txt = st.text_input("Se nuova, scrivi nome Famiglia:")
                    pv_m_txt = st.text_input("Nome Punto Vendita:", value=sel_pv[2])
                    b_m1, b_m2 = st.columns(2)
                    if b_m1.form_submit_button("💾 Aggiorna", type="primary", use_container_width=True):
                        f_ok = fam_m_txt.strip() if fam_m_sel == "+ Nuova Famiglia..." else fam_m_sel
                        if f_ok and pv_m_txt.strip():
                            conn = get_conn(); c = conn.cursor()
                            c.execute("UPDATE anagrafica_pv SET insegna=%s, punto_vendita=%s WHERE id=%s", (f_ok, pv_m_txt.strip(), sel_pv[0]))
                            conn.commit(); conn.close()
                            st.toast("✅ Punto Vendita aggiornato!")
                            st.rerun()
                    if b_m2.form_submit_button("🔄 Attiva/Cessa", use_container_width=True):
                        nuovo_st = "CESSATO" if str(sel_pv[3]).upper() == "ATTIVO" else "ATTIVO"
                        conn = get_conn(); c = conn.cursor()
                        c.execute("UPDATE anagrafica_pv SET stato = %s WHERE id = %s", (nuovo_st, sel_pv[0]))
                        conn.commit(); conn.close(); st.rerun()
    # --- TAB 2: STORICO CLINICO PER SINGOLO PUNTO VENDITA ---
    with tabs[1]:
        st.subheader("🔍 Scheda Clinica & Storico Interventi per Punto Vendita")
        s1, s2 = st.columns(2)
        sel_f_st = s1.selectbox("Seleziona Famiglia:", famiglie, key="st_pv_fam") if famiglie else ""
        negozi_st = sorted(list({p[2] for p in pvs if p[1] == sel_f_st})) if sel_f_st else []
        sel_n_st = s2.selectbox("Seleziona Punto Vendita:", negozi_st, key="st_pv_neg") if negozi_st else ""

        if sel_f_st and sel_n_st:
            conn = get_conn(); c = conn.cursor()
            c.execute("""SELECT id, 'APERTO' AS stato, categoria, COALESCE(sottocategoria, ''), data_inizio, data_fine, operatore_apertura, note
                         FROM postit_attivi WHERE insegna = %s AND punto_vendita = %s
                         UNION ALL
                         SELECT id, 'ARCHIVIATO' AS stato, categoria, COALESCE(sottocategoria, ''), data_inizio, data_chiusura, operatore_apertura, note
                         FROM postit_storico WHERE insegna = %s AND punto_vendita = %s
                         ORDER BY id DESC""", (sel_f_st, sel_n_st, sel_f_st, sel_n_st))
            st_rows = c.fetchall(); conn.close()
            if st_rows:
                df_st_pv = pd.DataFrame(st_rows, columns=["ID", "Stato", "Categoria", "Tipologia", "Apertura", "Scad/Chiusura", "Operatore", "Note"])
                st.dataframe(df_st_pv, use_container_width=True, hide_index=True)
                csv_pv = df_st_pv.to_csv(index=False, sep=";").encode("utf-8-sig")
                st.download_button(f"📥 Esporta Storico {sel_f_st} - {sel_n_st} (.CSV)", csv_pv,
                                   file_name=f"Storico_{sel_f_st}_{sel_n_st}.csv", mime="text/csv")
            else:
                st.info("Nessun intervento registrato per questo Punto Vendita.")

    # --- TAB 3: REPORT CENTRALE & VERBALI TURNO ---
    with tabs[2]:
        st.subheader("📤 Report Inefficienze Tecniche Aperte (Centrale Operativa)")
        conn = get_conn(); c = conn.cursor()
        c.execute("""SELECT id, insegna, punto_vendita, categoria, COALESCE(sottocategoria, 'Non specificata'),
                            data_inizio, operatore_apertura, note
                     FROM postit_attivi WHERE stato = 'Aperto' AND categoria IN ('Inefficienza', 'Manutenzione')
                     ORDER BY id DESC""")
        rep_rows = c.fetchall()
        c.execute("""SELECT id, operatore, inizio_turno, fine_turno, aperti, modificati, chiusi,
                            attivi_lasciati, scaduti_lasciati, dettaglio_consegna
                     FROM verbali_turno ORDER BY id DESC LIMIT 30""")
        verb_rows = c.fetchall(); conn.close()

        if rep_rows:
            df_rep = pd.DataFrame(rep_rows, columns=["ID Ticket", "Famiglia", "Punto Vendita", "Categoria", "Tipologia Guasto", "Data Apertura", "Operatore", "Descrizione Anomalia"])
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
            st.text_area("Contenuto Verbale:", value=next((v[9] for v in verb_rows if v[0] == vid), ""), height=180)

    # --- TAB 4 E 5: SOLO ADMIN ---
    if is_admin:
        with tabs[3]:
            conn = get_conn(); c = conn.cursor()
            c.execute("SELECT id, nome, ruolo, stato, COALESCE(pin, '0000') FROM operatori ORDER BY nome ASC")
            ops = c.fetchall(); conn.close()
            admin_attivi = sum(1 for o in ops if str(o[2]).upper() == "ADMIN" and str(o[3]).upper() == "ATTIVO")
            c_left, c_right = st.columns([1.2, 1])
            with c_left:
                st.subheader("Elenco Turnisti e PIN")
                st.dataframe(pd.DataFrame(ops, columns=["ID", "Nome", "Ruolo", "Stato", "PIN"]), use_container_width=True, hide_index=True)
            with c_right:
                with st.form("form_nuovo_op", clear_on_submit=True):
                    nuovo_nome = st.text_input("Nome e Cognome Turnista *")
                    nuovo_ruolo = st.selectbox("Ruolo", ["OPERATORE", "ADMIN"])
                    nuovo_pin_op = st.text_input("PIN iniziale (4 cifre)", value="0000", max_chars=4)
                    if st.form_submit_button("➕ Aggiungi Turnista", type="primary", use_container_width=True) and nuovo_nome.strip():
                        conn = get_conn(); c = conn.cursor()
                        c.execute("INSERT INTO operatori (nome, ruolo, stato, pin) VALUES (%s, %s, 'ATTIVO', %s) ON CONFLICT DO NOTHING",
                                  (nuovo_nome.strip(), nuovo_ruolo, nuovo_pin_op.strip() or "0000"))
                        conn.commit(); conn.close(); st.rerun()
                if ops:
                    op_map = {f"[{o[3]} - {o[2]}] {o[1]}": o for o in ops}
                    sel = op_map[st.selectbox("Gestisci Turnista:", list(op_map.keys()))]
                    b1, b2 = st.columns(2)
                    if b1.button("🔄 Attiva / Cessa", use_container_width=True):
                        ns = "CESSATO" if str(sel[3]).upper() == "ATTIVO" else "ATTIVO"
                        if ns == "CESSATO" and str(sel[2]).upper() == "ADMIN" and admin_attivi <= 1:
                            st.error("Deve restare almeno un ADMIN attivo!")
                        else:
                            conn = get_conn(); c = conn.cursor()
                            c.execute("UPDATE operatori SET stato = %s WHERE id = %s", (ns, sel[0]))
                            conn.commit(); conn.close(); st.rerun()
                    if b2.button("🛡️ Cambia Ruolo", use_container_width=True):
                        nr = "OPERATORE" if str(sel[2]).upper() == "ADMIN" else "ADMIN"
                        if nr == "OPERATORE" and admin_attivi <= 1:
                            st.error("Deve restare almeno un ADMIN attivo!")
                        else:
                            conn = get_conn(); c = conn.cursor()
                            c.execute("UPDATE operatori SET ruolo = %s WHERE id = %s", (nr, sel[0]))
                            conn.commit(); conn.close(); st.rerun()

        with tabs[4]:
            conn = get_conn(); c = conn.cursor()
            c.execute("SELECT id, tipologia, stato FROM tipologie_guasti ORDER BY id ASC")
            tips = c.fetchall(); conn.close()
            t1, t2 = st.columns([1.3, 1])
            t1.dataframe(pd.DataFrame(tips, columns=["ID", "Tipologia", "Stato"]), use_container_width=True, hide_index=True)
            with t2:
                with st.form("form_tip", clear_on_submit=True):
                    nt = st.text_input("Nuova Tipologia Guasto *")
                    if st.form_submit_button("➕ Aggiungi", type="primary", use_container_width=True) and nt.strip():
                        conn = get_conn(); c = conn.cursor()
                        c.execute("INSERT INTO tipologie_guasti (tipologia, stato) VALUES (%s, 'ATTIVO') ON CONFLICT DO NOTHING", (nt.strip(),))
                        conn.commit(); conn.close(); st.rerun()
                if tips:
                    t_map = {f"[{t[2]}] {t[1]}": t for t in tips}
                    st_sel = t_map[st.selectbox("Attiva / Cessa:", list(t_map.keys()))]
                    if st.button("🔄 Cambia Stato Tipologia", use_container_width=True):
                        ns = "CESSATO" if str(st_sel[2]).upper() == "ATTIVO" else "ATTIVO"
                        conn = get_conn(); c = conn.cursor()
                        c.execute("UPDATE tipologie_guasti SET stato = %s WHERE id = %s", (ns, st_sel[0]))
                        conn.commit(); conn.close(); st.rerun()

        st.divider()
        st.subheader("💾 Backup Completo Database (Tutte le Tabelle)")
        if st.button("📦 Prepara Archivio Backup (.ZIP)", use_container_width=True):
            tabelle = ["postit_attivi", "postit_storico", "cronologia", "verbali_turno", "anagrafica_pv", "operatori", "tipologie_guasti"]
            buf = io.BytesIO(); conn = get_conn()
            with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
                for tab in tabelle:
                    df_t = pd.read_sql_query(f"SELECT * FROM {tab}", conn)
                    zf.writestr(f"{tab}.csv", df_t.to_csv(index=False, sep=";").encode("utf-8-sig"))
            conn.close()
            st.session_state.backup_zip = buf.getvalue()
        if "backup_zip" in st.session_state:
            st.download_button("📥 Scarica Backup Completo (.ZIP di Excel/CSV)", st.session_state.backup_zip,
                               file_name=f"Backup_PostVis_{now_it().strftime('%Y-%m-%d_%H-%M')}.zip",
                               mime="application/zip", type="primary", use_container_width=True)
