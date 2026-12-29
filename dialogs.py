import streamlit as st
from datetime import datetime, timedelta
from db import (
    CATEGORIE, GRUPPO_2, now_it,
    get_insegne_attive, get_negozi_attivi, get_tipologie_guasti_attive,
    salva_postit, proroga_postit, archivia_postit, riapri_da_storico,
    leggi_cronologia_postit
)

def _reset_dialogs():
    st.session_state.pop("dialog_postit_id", None)
    st.session_state.pop("dialog_azioni_id", None)
    st.session_state.pop("dialog_azioni_arch", None)

@st.dialog("📌 Scheda Operativa Post-It", width="large", on_dismiss=_reset_dialogs)
def frm_postit_dialog(row=None):
    is_edit = row is not None
    pid = row[0] if is_edit else 0
    st.subheader(f"MODIFICA POST-IT ID #{pid}" if is_edit else "INSERIMENTO NUOVO POST-IT VIRTUALE")

    insegne = get_insegne_attive()
    c1, c2 = st.columns(2)
    if insegne:
        idx_ins = insegne.index(row[3]) if is_edit and row[3] in insegne else 0
        insegna = c1.selectbox("Insegna / Catena *", insegne, index=idx_ins)
        negozi = get_negozi_attivi(insegna)
        if negozi:
            idx_pv = negozi.index(row[4]) if is_edit and row[4] in negozi else 0
            pv = c2.selectbox("Punto Vendita / Sito *", negozi, index=idx_pv)
        else:
            pv = c2.text_input("Punto Vendita / Sito *", value=row[4] if is_edit else "")
    else:
        st.caption("⚠️ Anagrafica PV ancora vuota: compila manualmente o caricala da Manutenzione.")
        insegna = c1.text_input("Insegna / Catena *", value=row[3] if is_edit else "")
        pv = c2.text_input("Punto Vendita / Sito *", value=row[4] if is_edit else "")

    c3, c4 = st.columns(2)
    idx_cat = CATEGORIE.index(row[5]) if is_edit and row[5] in CATEGORIE else 0
    categoria = c3.selectbox("Categoria Intervento *", CATEGORIE, index=idx_cat)

    is_tecnico = categoria in GRUPPO_2
    sottocat = ""
    if is_tecnico:
        tipologie = get_tipologie_guasti_attive()
        idx_tip = tipologie.index(row[9]) if is_edit and len(row) > 9 and row[9] in tipologie else 0
        sottocat = c4.selectbox("Tipologia Guasto Tecnico *", tipologie, index=idx_tip) if tipologie else c4.text_input("Tipologia Guasto *")
    else:
        c4.text_input("Tipologia Guasto Tecnico:", value="Non prevista per questa categoria", disabled=True)

    ore_list = [f"{h:02d}" for h in range(24)]
    min_list = ["00", "30"]
    now_dt = now_it()
    min_def = "00" if now_dt.minute < 30 else "30"

    try:
        dt_in_def = datetime.strptime(row[6], '%d/%m/%Y %H:%M') if is_edit else now_dt
    except ValueError:
        dt_in_def = now_dt

    st.markdown("**Inizio (Data - Ora : Min)**")
    ci1, ci2, ci3 = st.columns([2, 1, 1])
    d_in = ci1.date_input("Data Inizio", value=dt_in_def.date(), label_visibility="collapsed")
    h_in = ci2.selectbox("Ora Inizio", ore_list, index=dt_in_def.hour, label_visibility="collapsed")
    m_in = ci3.selectbox("Min Inizio", min_list, index=0 if dt_in_def.minute < 30 else 1, label_visibility="collapsed")

    is_perm = (categoria == "PERMANENTE (Consegna)")
    st.markdown("**Scadenza (Data - Ora : Min)**")
    if is_perm:
        st.text_input("Scadenza", value="PERMANENTE", disabled=True, label_visibility="collapsed")
        str_fine = "PERMANENTE"
    else:
        try:
            dt_fi_def = datetime.strptime(row[7], '%d/%m/%Y %H:%M') if is_edit and str(row[7]).upper() != "PERMANENTE" else (now_dt + timedelta(days=1))
        except ValueError:
            dt_fi_def = now_dt + timedelta(days=1)
        cf1, cf2, cf3 = st.columns([2, 1, 1])
        d_fi = cf1.date_input("Data Fine", value=dt_fi_def.date(), label_visibility="collapsed")
        h_fi = cf2.selectbox("Ora Fine", ore_list, index=dt_fi_def.hour, label_visibility="collapsed")
        m_fi = cf3.selectbox("Min Fine", min_list, index=0 if dt_fi_def.minute < 30 else 1, label_visibility="collapsed")
        str_fine = f"{d_fi.strftime('%d/%m/%Y')} {h_fi}:{m_fi}"

    note = st.text_area("Descrizione / Note Operative *", value=row[8] if is_edit else "", height=110)
    lung = len(note)
    if lung <= 150:
        st.caption(f"Visibili in bacheca: {lung} / 150 caratteri")
    else:
        st.warning(f"Attenzione: {lung} caratteri (in bacheca solo i primi 150, completo al clic)")

    motivo_mod = st.text_input("Cosa hai modificato / aggiornato? (per cronologia)", placeholder="Es. Aggiornamento nota") if is_edit else ""

    b1, b2 = st.columns(2)
    if b1.button("💾 SALVA POST-IT", type="primary", use_container_width=True):
        if not insegna.strip() or not pv.strip() or not note.strip():
            st.error("Compila Insegna, Punto Vendita e Note Operative.")
            return
        if is_tecnico and not sottocat.strip():
            st.error("Seleziona la Tipologia Guasto Tecnico!")
            return
        str_inizio = f"{d_in.strftime('%d/%m/%Y')} {h_in}:{m_in}"
        if not is_perm:
            if datetime.strptime(str_fine, '%d/%m/%Y %H:%M') <= datetime.strptime(str_inizio, '%d/%m/%Y %H:%M'):
                st.error("La Data/Ora Fine deve essere successiva all'Inizio!")
                return
        salva_postit(pid, insegna.strip(), pv.strip(), categoria, sottocat, str_inizio, str_fine, note.strip(), st.session_state.operatore, motivo_mod)
        st.session_state.toast_msg = "✅ Operazione completata e registrata in cronologia!"
        _reset_dialogs()
        st.rerun()
    if b2.button("ANNULLA", use_container_width=True):
        _reset_dialogs()
        st.rerun()
@st.dialog("🎫 Dettaglio e Azioni Ticket", width="large", on_dismiss=_reset_dialogs)
def frm_azioni_dialog(row, is_archiviato=False):
    pid = row[0]
    if is_archiviato:
        # row storico: id, stato, op_ap, op_ch, insegna, pv, cat, d_in, d_fine, note, d_ch, sottocat
        insegna, pv, cat, op_ap, op_ch, scad_str, nota, sottocat = (
            row[4], row[5], row[6], row[2], row[3], f"Chiuso il: {row[10]}", row[9], row[11]
        )
        op_info = f"Aperto da: **{op_ap}** | Chiuso da: **{op_ch}**"
    else:
        # row attivo: id, stato, op_ap, insegna, pv, cat, d_in, d_fine, note, sottocat
        insegna, pv, cat, op_ap, scad_str, nota, sottocat = (
            row[3], row[4], row[5], row[2], f"Scadenza: {row[7]}", row[8], row[9]
        )
        op_info = f"Aperto da: **{op_ap}** | Inizio: {row[6]}"

    st.subheader(f"{'🗄️ STORICO' if is_archiviato else '📌 TICKET'} #{pid} — {insegna.upper()} - {pv.upper()}")
    badge_sotto = f" [{sottocat}]" if sottocat else ""
    st.markdown(f"**{cat}{badge_sotto}** &nbsp;|&nbsp; `{scad_str}`")
    st.caption(op_info)
    st.divider()

    st.markdown("**DESCRIZIONE COMPLETA:**")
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
            st.session_state.toast_msg = f"🔄 Post-it riaperto in bacheca con nuovo ID #{nuovo_id}!"
            _reset_dialogs()
            st.rerun()
        if c2.button("CHIUDI FINESTRA", use_container_width=True):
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
                if cat == "PERMANENTE (Consegna)" or str(row[7]).upper() == "PERMANENTE":
                    st.warning("Questo post-it è PERMANENTE e non ha una scadenza da prorogare.")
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
            st.markdown("#### ⏳ Proroga Rapida Scadenza")
            ore_scelta = st.radio("Estendi scadenza di:", [4, 24, 48], format_func=lambda x: f"+{x} ORE da adesso", horizontal=True)
            motivo_pr = st.text_input("Motivo breve della proroga:", placeholder="Es. Tecnico rimandato a domani")
            p1, p2 = st.columns(2)
            if p1.button("✅ CONFERMA PROROGA", type="primary", use_container_width=True):
                nuova_s = proroga_postit(pid, ore_scelta, motivo_pr, st.session_state.operatore)
                st.session_state.pop("sub_azione_ticket", None)
                st.session_state.toast_msg = f"⏳ Scadenza prorogata al {nuova_s}!"
                _reset_dialogs()
                st.rerun()
            if p2.button("Indietro", use_container_width=True):
                st.session_state.pop("sub_azione_ticket", None)
                st.rerun()

        elif azione_sub == "archivia":
            if cat == "PERMANENTE (Consegna)":
                st.error("⚠️ ATTENZIONE: Confermi la rimozione definitiva di questo servizio PERMANENTE?")
            else:
                st.warning(f"Confermi di voler chiudere e archiviare il Ticket #{pid}?")
            a1, a2 = st.columns(2)
            if a1.button("✅ CONFERMA ARCHIVIAZIONE", type="primary", use_container_width=True):
                archivia_postit(pid, st.session_state.operatore)
                st.session_state.pop("sub_azione_ticket", None)
                st.session_state.toast_msg = "🗂️ Servizio archiviato e registrato in cronologia!"
                _reset_dialogs()
                st.rerun()
            if a2.button("Indietro", key="ind_arch", use_container_width=True):
                st.session_state.pop("sub_azione_ticket", None)
                st.rerun()

