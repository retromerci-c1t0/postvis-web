import streamlit as st
from datetime import datetime, timedelta
from db import (
    CATEGORIE, GRUPPO_2, now_it, get_conn,
    get_insegne_attive, get_negozi_attivi, get_tipologie_guasti_attive,
    get_storico_by_pv, salva_postit, proroga_postit, archivia_postit,
    riapri_da_storico, leggi_cronologia_postit
)

def _reset_dialogs():
    st.session_state.pop("dialog_postit_id", None)
    st.session_state.pop("dialog_azioni_id", None)
    st.session_state.pop("dialog_azioni_arch", None)
    st.session_state.pop("ripesca_dati", None)

def _box_gestione_pv_rapida():
    with st.expander("🏪 Aggiungi o Modifica Famiglia / Punto Vendita"):
        modo = st.radio("Operazione PV:", ["➕ Nuovo Punto Vendita", "✏️ Modifica PV esistente"], horizontal=True)
        conn = get_conn()
        c = conn.cursor()
        c.execute("SELECT id, insegna, punto_vendita FROM anagrafica_pv WHERE UPPER(stato)='ATTIVO' ORDER BY insegna, punto_vendita")
        pvs = c.fetchall()
        conn.close()
        famiglie = sorted(list({p[1] for p in pvs}))

        if modo == "➕ Nuovo Punto Vendita":
            c1, c2 = st.columns(2)
            scelta_fam = c1.selectbox("Famiglia / Insegna:", ["+ Nuova Famiglia..."] + famiglie, key="rap_fam_sel")
            fam_val = c1.text_input("Nome nuova Famiglia:", key="rap_fam_new") if scelta_fam == "+ Nuova Famiglia..." else scelta_fam
            pv_val = c2.text_input("Nome Punto Vendita *:", key="rap_pv_new")
            if st.button("💾 Salva Nuovo PV", key="btn_rap_add", use_container_width=True):
                if fam_val.strip() and pv_val.strip():
                    try:
                        conn = get_conn()
                        c = conn.cursor()
                        c.execute("INSERT INTO anagrafica_pv (insegna, punto_vendita, stato) VALUES (%s, %s, 'ATTIVO')",
                                  (fam_val.strip(), pv_val.strip()))
                        conn.commit()
                        conn.close()
                        st.toast(f"✅ Aggiunto {fam_val.strip()} - {pv_val.strip()}")
                        st.rerun()
                    except Exception:
                        st.error("Punto Vendita già presente in anagrafica.")
                else:
                    st.warning("Compila Famiglia e Punto Vendita.")
        elif pvs:
            pv_map = {f"{p[1]} - {p[2]}": p for p in pvs}
            sel = pv_map[st.selectbox("Seleziona PV da correggere:", list(pv_map.keys()), key="rap_pv_edit_sel")]
            m1, m2 = st.columns(2)
            idx_f = famiglie.index(sel[1]) if sel[1] in famiglie else 0
            fam_mod = m1.selectbox("Famiglia / Insegna:", ["+ Nuova Famiglia..."] + famiglie, index=idx_f + 1, key="rap_fam_mod_s")
            fam_fin = m1.text_input("Nuovo nome Famiglia:", key="rap_fam_mod_t") if fam_mod == "+ Nuova Famiglia..." else fam_mod
            pv_fin = m2.text_input("Nome Punto Vendita:", value=sel[2], key="rap_pv_mod_t")
            if st.button("💾 Aggiorna PV", key="btn_rap_upd", use_container_width=True):
                if fam_fin.strip() and pv_fin.strip():
                    conn = get_conn()
                    c = conn.cursor()
                    c.execute("UPDATE anagrafica_pv SET insegna=%s, punto_vendita=%s WHERE id=%s",
                              (fam_fin.strip(), pv_fin.strip(), sel[0]))
                    conn.commit()
                    conn.close()
                    st.toast("✅ Punto Vendita aggiornato!")
                    st.rerun()

@st.dialog("📌 Scheda Operativa Post-It", width="large", on_dismiss=_reset_dialogs)
def frm_postit_dialog(row=None):
    is_edit = row is not None
    pid = row[0] if is_edit else 0
    st.subheader(f"MODIFICA POST-IT ID #{pid}" if is_edit else "INSERIMENTO NUOVO POST-IT VIRTUALE")

    _box_gestione_pv_rapida()

    insegne = get_insegne_attive()
    if not insegne:
        st.error("⚠️ Nessuna Famiglia/Punto Vendita attiva in anagrafica. Usare il box sopra per inserirne almeno uno.")
        return

    c1, c2 = st.columns(2)
    val_ins_orig = str(row[3]).strip() if is_edit and row[3] else ""
    idx_ins = next((i for i, x in enumerate(insegne) if x.strip().lower() == val_ins_orig.lower()), 0)
    insegna = c1.selectbox("Famiglia / Insegna *", insegne, index=idx_ins, key=f"sel_ins_{pid}")

    negozi = get_negozi_attivi(insegna)
    if not negozi:
        c2.warning("Nessun PV attivo per questa Famiglia. Aggiungilo dal box sopra.")
        return
    val_pv_orig = str(row[4]).strip() if is_edit and row[4] else ""
    idx_pv = next((i for i, x in enumerate(negozi) if x.strip().lower() == val_pv_orig.lower()), 0)
    pv = c2.selectbox("Punto Vendita / Sito *", negozi, index=idx_pv, key=f"sel_pv_{pid}_{insegna}")
    # Ripescaggio da storico per stesso Punto Vendita (solo in inserimento nuovo)
    if not is_edit:
        storico_pv = get_storico_by_pv(insegna, pv)
        if storico_pv:
            with st.expander(f"♻️ Ripesca da interventi passati su questo PV ({len(storico_pv)} trovati)"):
                opzioni_st = {
                    f"#{s[0]} [{s[1]}{f' - {s[2]}' if s[2] else ''}] ({s[4]}): {(s[3] or '')[:45]}...": s
                    for s in storico_pv
                }
                scelta_st = st.selectbox("Seleziona intervento precedente:", list(opzioni_st.keys()), key=f"sel_rip_{insegna}_{pv}")
                if st.button("📋 Copia dati nel modulo", key=f"btn_rip_{insegna}_{pv}", use_container_width=True):
                    rec = opzioni_st[scelta_st]
                    st.session_state.ripesca_dati = {
                        "cat": rec[1],
                        "sottocat": rec[2],
                        "note": rec[3] or "",
                        "uid": rec[0]
                    }
                    st.rerun()

    rip = st.session_state.get("ripesca_dati") if not is_edit else None
    cat_sorg = rip["cat"] if rip else (row[5] if is_edit else "")
    sotto_sorg = rip["sottocat"] if rip else (row[9] if is_edit and len(row) > 9 else "")
    note_sorg = rip["note"] if rip else (row[8] if is_edit else "")
    rip_uid = rip["uid"] if rip else 0

    c3, c4 = st.columns(2)
    idx_cat = CATEGORIE.index(cat_sorg) if cat_sorg in CATEGORIE else 0
    categoria = c3.selectbox("Categoria Intervento *", CATEGORIE, index=idx_cat, key=f"sel_cat_{pid}_{rip_uid}")

    is_tecnico = categoria in GRUPPO_2
    sottocat = ""
    if is_tecnico:
        tipologie = get_tipologie_guasti_attive()
        idx_tip = tipologie.index(sotto_sorg) if sotto_sorg in tipologie else 0
        sottocat = c4.selectbox("Tipologia Guasto Tecnico *", tipologie, index=idx_tip, key=f"sel_tip_{pid}_{rip_uid}") if tipologie else ""
    else:
        c4.text_input("Tipologia Guasto Tecnico:", value="Non prevista per questa categoria", disabled=True, key=f"dis_tip_{pid}_{rip_uid}")

    ore_list = [f"{h:02d}" for h in range(24)]
    min_list = ["00", "30"]
    now_dt = now_it()

    try:
        dt_in_def = datetime.strptime(row[6], '%d/%m/%Y %H:%M') if is_edit else now_dt
    except ValueError:
        dt_in_def = now_dt

    st.markdown("**Inizio (Data - Ora : Min)**")
    ci1, ci2, ci3 = st.columns([2, 1, 1])
    d_in = ci1.date_input("Data Inizio", value=dt_in_def.date(), format="DD/MM/YYYY", label_visibility="collapsed", key=f"din_{pid}")
    h_in = ci2.selectbox("Ora Inizio", ore_list, index=dt_in_def.hour, label_visibility="collapsed", key=f"hin_{pid}")
    m_in = ci3.selectbox("Min Inizio", min_list, index=0 if dt_in_def.minute < 30 else 1, label_visibility="collapsed", key=f"min_{pid}")

    senza_scadenza = (categoria == "PERMANENTE (Consegna)" or is_tecnico)
    st.markdown("**Scadenza (Data - Ora : Min)**")
    if senza_scadenza:
        etichetta_scad = "PERMANENTE" if categoria == "PERMANENTE (Consegna)" else "SENZA SCADENZA"
        st.text_input("Scadenza", value=etichetta_scad, disabled=True, label_visibility="collapsed", key=f"perm_{pid}_{categoria}")
        str_fine = etichetta_scad
    else:
        try:
            dt_fi_def = datetime.strptime(row[7], '%d/%m/%Y %H:%M') if is_edit and str(row[7]).upper() not in ("PERMANENTE", "SENZA SCADENZA") else (now_dt + timedelta(days=1))
        except ValueError:
            dt_fi_def = now_dt + timedelta(days=1)
        cf1, cf2, cf3 = st.columns([2, 1, 1])
        d_fi = cf1.date_input("Data Fine", value=dt_fi_def.date(), format="DD/MM/YYYY", label_visibility="collapsed", key=f"dfi_{pid}")
        h_fi = cf2.selectbox("Ora Fine", ore_list, index=dt_fi_def.hour, label_visibility="collapsed", key=f"hfi_{pid}")
        m_fi = cf3.selectbox("Min Fine", min_list, index=0 if dt_fi_def.minute < 30 else 1, label_visibility="collapsed", key=f"mfi_{pid}")
        str_fine = f"{d_fi.strftime('%d/%m/%Y')} {h_fi}:{m_fi}"

    note = st.text_area("Descrizione / Note Operative *", value=note_sorg, height=100, key=f"note_{pid}_{rip_uid}")
    lung = len(note)
    st.caption(f"Visibili in bacheca: {lung} / 150 caratteri" if lung <= 150 else f"⚠️ {lung} caratteri (in bacheca solo i primi 150)")

    motivo_mod = st.text_input("Cosa hai modificato / aggiornato? (per cronologia)", placeholder="Es. Aggiornamento nota", key=f"mot_{pid}") if is_edit else ""

    b1, b2 = st.columns(2)
    if b1.button("💾 SALVA POST-IT", type="primary", use_container_width=True, key=f"save_{pid}"):
        if not note.strip():
            st.error("Inserisci la Descrizione / Note Operative.")
            return
        if is_tecnico and not sottocat.strip():
            st.error("Seleziona la Tipologia Guasto Tecnico!")
            return
        str_inizio = f"{d_in.strftime('%d/%m/%Y')} {h_in}:{m_in}"
        if not senza_scadenza and datetime.strptime(str_fine, '%d/%m/%Y %H:%M') <= datetime.strptime(str_inizio, '%d/%m/%Y %H:%M'):
            st.error("La Data/Ora Fine deve essere successiva all'Inizio!")
            return
        salva_postit(pid, insegna, pv, categoria, sottocat, str_inizio, str_fine, note.strip(), st.session_state.operatore, motivo_mod)
        st.session_state.toast_msg = "✅ Operazione completata e registrata in cronologia!"
        _reset_dialogs()
        st.rerun()
    if b2.button("ANNULLA", use_container_width=True, key=f"canc_{pid}"):
        _reset_dialogs()
        st.rerun()
@st.dialog("🎫 Dettaglio e Azioni Ticket", width="large", on_dismiss=_reset_dialogs)
def frm_azioni_dialog(row, is_archiviato=False):
    pid = row[0]
    if is_archiviato:
        insegna, pv, cat, op_ap, op_ch, scad_str, nota, sottocat = (
            row[4], row[5], row[6], row[2], row[3], f"Chiuso il: {row[10]}", row[9], row[11]
        )
        op_info = f"Aperto da: **{op_ap}** | Chiuso da: **{op_ch}**"
    else:
        insegna, pv, cat, op_ap, scad_str, nota, sottocat = (
            row[3], row[4], row[5], row[2], f"Scadenza: {row[7]}", row[8], row[9]
        )
        op_info = f"Aperto da: **{op_ap}** | Inizio: {row[6]}"

    st.subheader(f"{'🗄️ STORICO' if is_archiviato else '📌 TICKET'} #{pid} — {insegna.upper()} - {pv.upper()}")
    st.markdown(f"**{cat}{f' [{sottocat}]' if sottocat else ''}** &nbsp;|&nbsp; `{scad_str}`")
    st.caption(op_info)
    st.divider()
    st.info(nota or "Nessuna nota inserita.")

    crono = leggi_cronologia_postit(pid)
    if crono:
        with st.expander("📜 STORIA CRONOLOGICA COMPLETA", expanded=True):
            for d_ora, az, dett, op in crono:
                st.markdown(f"- `{d_ora}` **[{az} - {op}]**: {dett}")

    st.divider()
    if is_archiviato:
        c1, c2 = st.columns([2, 1])
        if c1.button("🔄 RIAPRI TICKET IN BACHECA", type="primary", use_container_width=True):
            nuovo_id = riapri_da_storico(pid, st.session_state.operatore)
            st.session_state.toast_msg = f"🔄 Post-it riaperto con ID #{nuovo_id}!"
            _reset_dialogs()
            st.rerun()
        if c2.button("CHIUDI", use_container_width=True):
            _reset_dialogs()
            st.rerun()
    else:
        azione_sub = st.session_state.get("sub_azione_ticket", "menu")
        if azione_sub == "menu":
            c1, c2, c3, c4 = st.columns(4)
            if c1.button("✏️ MODIFICA", type="primary", use_container_width=True):
                st.session_state.dialog_postit_id = pid
                st.session_state.pop("dialog_azioni_id", None)
                st.rerun()
            if c2.button("⏳ PROROGA", use_container_width=True):
                if cat == "PERMANENTE (Consegna)" or cat in GRUPPO_2 or str(row[7]).upper() in ("PERMANENTE", "SENZA SCADENZA"):
                    st.warning("Ticket senza scadenza: non necessita di proroga (si archivia a fine intervento).")
                else:
                    st.session_state.sub_azione_ticket = "proroga"
                    st.rerun()
            if c3.button("🗂️ ARCHIVIA", use_container_width=True):
                st.session_state.sub_azione_ticket = "archivia"
                st.rerun()
            if c4.button("ESCI", use_container_width=True):
                _reset_dialogs()
                st.rerun()
        elif azione_sub == "proroga":
            now_dt = now_it()
            try:
                dt_att = datetime.strptime(str(row[7]), '%d/%m/%Y %H:%M')
                dt_def = (dt_att if dt_att > now_dt else now_dt) + timedelta(days=1)
            except ValueError:
                dt_def = now_dt + timedelta(days=1)

            ore_list = [f"{h:02d}" for h in range(24)]
            min_list = ["00", "30"]

            st.markdown("**Nuova Scadenza (Data - Ora : Min)**")
            pr1, pr2, pr3 = st.columns([2, 1, 1])
            d_pr = pr1.date_input("Nuova Data", value=dt_def.date(), format="DD/MM/YYYY", label_visibility="collapsed", key=f"dpr_{pid}")
            h_pr = pr2.selectbox("Nuova Ora", ore_list, index=dt_def.hour, label_visibility="collapsed", key=f"hpr_{pid}")
            m_pr = pr3.selectbox("Nuovi Min", min_list, index=0 if dt_def.minute < 30 else 1, label_visibility="collapsed", key=f"mpr_{pid}")

            nuova_scad_str = f"{d_pr.strftime('%d/%m/%Y')} {h_pr}:{m_pr}"
            motivo_pr = st.text_input("Motivo breve della proroga:", key=f"mot_pr_{pid}")

            p1, p2 = st.columns(2)
            if p1.button("✅ CONFERMA PROROGA", type="primary", use_container_width=True):
                if datetime.strptime(nuova_scad_str, '%d/%m/%Y %H:%M') <= now_dt:
                    st.error("La nuova scadenza deve essere successiva all'orario attuale!")
                    return
                proroga_postit(pid, nuova_scad_str, motivo_pr, st.session_state.operatore)
                st.session_state.pop("sub_azione_ticket", None)
                st.session_state.toast_msg = f"⏳ Prorogato al {nuova_scad_str}!"
                _reset_dialogs()
                st.rerun()
            if p2.button("Indietro", use_container_width=True):
                st.session_state.pop("sub_azione_ticket", None)
                st.rerun()
        elif azione_sub == "archivia":
            st.warning(f"Confermi l'archiviazione del Ticket #{pid}?")
            a1, a2 = st.columns(2)
            if a1.button("✅ CONFERMA ARCHIVIAZIONE", type="primary", use_container_width=True):
                chiuso_ok = archivia_postit(pid, st.session_state.operatore)
                st.session_state.pop("sub_azione_ticket", None)
                if chiuso_ok:
                    st.session_state.toast_msg = "🗂️ Ticket archiviato!"
                else:
                    st.session_state.toast_msg = "⚠️ Ticket già chiuso da un altro operatore."
                _reset_dialogs()
                st.rerun()
            if a2.button("Indietro", key="ind_arch", use_container_width=True):
                st.session_state.pop("sub_azione_ticket", None)
                st.rerun()
