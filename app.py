import os
import streamlit as st
import html as html_lib
from datetime import datetime
from db import (
    GRUPPO_1, GRUPPO_2, GRUPPO_3, now_it,
    check_login, cambia_pin_operatore, get_tutti_postit,
    get_insegne_attive, get_negozi_attivi, genera_verbale_fine_turno
)
from dialogs import frm_postit_dialog, frm_azioni_dialog
from admin_panel import render_admin_panel

st.set_page_config(page_title="Post-Vis Web", page_icon="📌", layout="wide")

# CSS globale unico per velocizzare il rendering su mobile
st.markdown("""
<style>
div[data-testid="stColumn"] > div > div[data-testid="stVerticalBlock"] { gap: 0.75rem !important; }
div[class*="st-key-click_at_"], div[class*="st-key-click_st_"] { margin-top: -12px !important; margin-bottom: 0px !important; }
div[class*="st-key-click_at_"] button, div[class*="st-key-click_st_"] button {
    border-top: 1px dashed #64748b !important;
    border-radius: 0 0 10px 10px !important;
    font-weight: 800 !important;
    font-size: 13px !important;
    padding: 6px 12px !important;
    min-height: 36px !important;
}
</style>
""", unsafe_allow_html=True)

def get_stato_scadenza(cat, data_fine, is_archiviato):
    """Ritorna: ('archiviato'|'permanente'|'scaduto'|'in_scadenza'|'regolare', min_mancanti)"""
    if is_archiviato:
        return "archiviato", 0
    if cat == "PERMANENTE (Consegna)" or str(data_fine).upper() == "PERMANENTE":
        return "permanente", 0
    try:
        dt_fine = datetime.strptime(str(data_fine), '%d/%m/%Y %H:%M')
        diff_min = int((dt_fine - now_it()).total_seconds() // 60)
        if diff_min < 0:
            return "scaduto", diff_min
        if diff_min <= 120:
            return "in_scadenza", diff_min
        return "regolare", diff_min
    except ValueError:
        return "regolare", 0

def get_colori_postit(cat, stato_scad):
    if stato_scad == "archiviato":
        return "#cbd5e1", "#64748b", "#1e293b", "1.5px"
    c = (cat or "").upper()
    if "URGENTE" in c: bg, bd, tx = "#fda4af", "#e11d48", "#881337"
    elif "PORTIERATO" in c: bg, bd, tx = "#7dd3fc", "#0284c7", "#0c4a6e"
    elif "VIDEO RONDA" in c: bg, bd, tx = "#d8b4fe", "#9333ea", "#4c1d95"
    elif "INEFFICIENZA" in c: bg, bd, tx = "#fdba74", "#ea580c", "#7c2d12"
    elif "MANUTENZIONE" in c: bg, bd, tx = "#fef08a", "#ca8a04", "#713f12"
    elif "PERMANENTE" in c: bg, bd, tx = "#86efac", "#16a34a", "#14532d"
    else: bg, bd, tx = "#f1f5f9", "#64748b", "#1e293b"

    if stato_scad == "scaduto":
        return bg, "#dc2626", tx, "3.5px"
    if stato_scad == "in_scadenza":
        return bg, "#ea580c", tx, "3px"
    return bg, bd, tx, "1.5px"

def disegna_card_postit(row, is_archiviato=False):
    if is_archiviato:
        pid, op_ap, op_ch, insegna, pv, cat, d_in, d_fine, nota_raw, d_ch, sottocat = (
            row[0], row[2], row[3], row[4], row[5], row[6], row[7], row[8], row[9], row[10], row[11]
        )
        stato_scad, min_manc = "archiviato", 0
        str_scad = f"Chiuso: {d_ch}"
    else:
        pid, op_ap, insegna, pv, cat, d_in, d_fine, nota_raw, sottocat = (
            row[0], row[2], row[3], row[4], row[5], row[6], row[7], row[8], row[9]
        )
        stato_scad, min_manc = get_stato_scadenza(cat, d_fine, False)
        if stato_scad == "permanente":
            str_scad = "PERMANENTE"
        elif stato_scad == "scaduto":
            str_scad = f"🚨 SCADUTO {d_fine}"
        elif stato_scad == "in_scadenza":
            str_scad = f"⏰ SCADE TRA {min_manc} MIN ({d_fine[11:]})"
        else:
            str_scad = f"Scad: {d_fine}"

    bg, border, text, weight = get_colori_postit(cat, stato_scad)
    nota = (nota_raw[:130] + "... [Leggi tutto]") if nota_raw and len(nota_raw) > 150 else (nota_raw or "")
    nota_safe = html_lib.escape(nota).replace("\n", " ")
    titolo_sito = html_lib.escape(f"{'[ARCHIVIATO] ' if is_archiviato else ''}{insegna.upper()} - {pv.upper()}")
    badge = html_lib.escape(cat.upper() + (f" • [{sottocat.upper()}]" if sottocat else ""))
    footer_col = "#dc2626" if stato_scad == "scaduto" else ("#c2410c" if stato_scad == "in_scadenza" else "#1e293b")
    key_pfx = f"st_{pid}" if is_archiviato else f"at_{pid}"

    st.markdown(f"""
    <style>
    div[data-testid="stColumn"] > div > div[data-testid="stVerticalBlock"] {{ gap: 0.75rem !important; }}
    .st-key-click_{key_pfx} {{ margin-top: -12px !important; margin-bottom: 0px !important; }}
    .st-key-click_{key_pfx} button {{
        background-color: {bg} !important; color: {text} !important;
        border: {weight} solid {border} !important; border-top: 1px dashed {border} !important;
        border-radius: 0 0 10px 10px !important; font-weight: 800 !important;
        font-size: 13px !important; padding: 6px 12px !important; min-height: 36px !important;
    }}
    .st-key-click_{key_pfx} button:hover {{ filter: brightness(0.93) !important; color: {text} !important; }}
    </style>
    """, unsafe_allow_html=True)

    st.markdown(f"""
    <div style="background:{bg}; border:{weight} solid {border}; border-bottom:none; border-radius:10px 10px 0 0;
                padding:14px 14px 12px 14px; font-family:'Segoe UI',sans-serif; min-height:175px;
                display:flex; flex-direction:column; justify-content:space-between;">
        <div>
            <div style="display:flex; justify-content:space-between; align-items:center;">
                <span style="color:{text}; font-size:14px; font-weight:800;">{titolo_sito}</span>
                <span style="color:{text}; font-size:11px; font-weight:700; opacity:0.8;">#{pid}</span>
            </div>
            <p style="color:{text}; font-size:10.5px; font-weight:700; margin:3px 0 6px 0;">{badge}</p>
            <hr style="border:0; border-top:1px solid {border}; margin:5px 0;">
            <p style="color:#0f172a; font-size:13px; margin:6px 0; line-height:1.4;">{nota_safe}</p>
        </div>
        <p style="color:{footer_col}; font-size:11px; font-weight:{'700' if stato_scad in ('scaduto','in_scadenza') else '600'}; margin:10px 0 0 0; text-align:right;">
            Op: {op_ap} &nbsp;|&nbsp; {str_scad}
        </p>
    </div>
    """, unsafe_allow_html=True)

    lbl_btn = f"🗄️ Dettaglio / Riapri Ticket #{pid}" if is_archiviato else f"📋 Apri / Gestisci Ticket #{pid}"
    if st.button(lbl_btn, key=f"click_{key_pfx}", use_container_width=True):
        st.session_state.dialog_azioni_id = pid
        st.session_state.dialog_azioni_arch = is_archiviato
        st.session_state.pop("sub_azione_ticket", None)
        st.rerun()

@st.fragment(run_every="5m")
def render_bacheca_h24():
    for k, default in [("g1", True), ("g2", False), ("g3", False), ("g4", False)]:
        if k not in st.session_state:
            st.session_state[k] = default

    attivi_all = get_tutti_postit("postit_attivi")
    storico_all = get_tutti_postit("postit_storico")
    scaduti_tot = sum(1 for r in attivi_all if get_stato_scadenza(r[5], r[7], False)[0] == "scaduto")
    in_scad_tot = sum(1 for r in attivi_all if get_stato_scadenza(r[5], r[7], False)[0] == "in_scadenza")

    if scaduti_tot > 0 or in_scad_tot > 0:
        msg_alert = []
        if scaduti_tot > 0: msg_alert.append(f"🚨 **{scaduti_tot} SCADUTI**")
        if in_scad_tot > 0: msg_alert.append(f"⏰ **{in_scad_tot} IN SCADENZA (< 2h)**")
        st.error(f"**CONTROLLO H24 ({now_it().strftime('%H:%M')}):** " + " • ".join(msg_alert))

    f1, f2, f3 = st.columns([1.5, 1.5, 2.5])
    insegne = ["Tutte le Famiglie"] + get_insegne_attive()
    sel_ins = f1.selectbox("Filtra Famiglia:", insegne)
    negozi = ["Tutti i PV"] + (get_negozi_attivi(sel_ins) if sel_ins != "Tutte le Famiglie" else [])
    sel_pv = f2.selectbox("Filtra Punto Vendita:", negozi)
    ricerca = f3.text_input("🔍 Cerca Testo (sito, nota, operatore)...")

    def match_filtro(r, is_st=False):
        ins_v, pv_v, cat_v, op_v, nota_v = (r[4], r[5], r[6], r[2], r[9]) if is_st else (r[3], r[4], r[5], r[2], r[8])
        if sel_ins != "Tutte le Famiglie" and ins_v != sel_ins: return False
        if sel_pv != "Tutti i PV" and pv_v != sel_pv: return False
        if ricerca.strip():
            blob = f"{ins_v} {pv_v} {cat_v} {op_v} {nota_v}".upper()
            if ricerca.strip().upper() not in blob: return False
        return True

    filtrati_attivi = [r for r in attivi_all if match_filtro(r, False)]
    filtrati_storico = [r for r in storico_all if match_filtro(r, True)]
    c1_cnt = sum(1 for r in filtrati_attivi if r[5] in GRUPPO_1)
    c2_cnt = sum(1 for r in filtrati_attivi if r[5] in GRUPPO_2)
    c3_cnt = sum(1 for r in filtrati_attivi if r[5] in GRUPPO_3)

    b1, b2, b3, b4 = st.columns(4)
    if b1.button(f"{'🟢' if st.session_state.g1 else '⚪'} OPERATIVI ({c1_cnt})", use_container_width=True):
        st.session_state.g1 = not st.session_state.g1; st.rerun()
    if b2.button(f"{'🟡' if st.session_state.g2 else '⚪'} TECNICI ({c2_cnt})", use_container_width=True):
        st.session_state.g2 = not st.session_state.g2; st.rerun()
    if b3.button(f"{'🔵' if st.session_state.g3 else '⚪'} CONSEGNE / VARIE ({c3_cnt})", use_container_width=True):
        st.session_state.g3 = not st.session_state.g3; st.rerun()
    if b4.button(f"{'🗄️' if st.session_state.g4 else '⚪'} ARCHIVIATI ({len(filtrati_storico)})", use_container_width=True):
        st.session_state.g4 = not st.session_state.g4; st.rerun()

    visibili = []
    for r in filtrati_attivi:
        g = 1 if r[5] in GRUPPO_1 else (2 if r[5] in GRUPPO_2 else 3)
        if (g == 1 and st.session_state.g1) or (g == 2 and st.session_state.g2) or (g == 3 and st.session_state.g3):
            visibili.append((r, False))
    if st.session_state.g4:
        for r in filtrati_storico:
            visibili.append((r, True))

    if not visibili:
        st.info("Nessun post-it da mostrare con i filtri selezionati.")
    else:
        cols = st.columns(3)
        for idx, (row, is_st) in enumerate(visibili):
            with cols[idx % 3]:
                disegna_card_postit(row, is_st)


    def match_filtro(r, is_st=False):
        ins_v, pv_v, cat_v, op_v, nota_v = (r[4], r[5], r[6], r[2], r[9]) if is_st else (r[3], r[4], r[5], r[2], r[8])
        if sel_ins != "Tutte le Famiglie" and ins_v != sel_ins: return False
        if sel_pv != "Tutti i PV" and pv_v != sel_pv: return False
        if ricerca.strip():
            blob = f"{ins_v} {pv_v} {cat_v} {op_v} {nota_v}".upper()
            if ricerca.strip().upper() not in blob: return False
        return True

    filtrati_attivi = [r for r in attivi_all if match_filtro(r, False)]
    filtrati_storico = [r for r in storico_all if match_filtro(r, True)]

    # Ordinamento automatico per urgenza: Scaduti (0) -> In scadenza (1) -> Regolari (2) -> Permanenti (3)
    def priorita_urgenza(r):
        stato, diff = get_stato_scadenza(r[5], r[7], False)
        mappa = {"scaduto": 0, "in_scadenza": 1, "regolare": 2, "permanente": 3}
        return (mappa.get(stato, 2), diff)

    filtrati_attivi.sort(key=priorita_urgenza)

    c1_cnt = sum(1 for r in filtrati_attivi if r[5] in GRUPPO_1)
    c2_cnt = sum(1 for r in filtrati_attivi if r[5] in GRUPPO_2)
    c3_cnt = sum(1 for r in filtrati_attivi if r[5] in GRUPPO_3)

    b1, b2, b3, b4 = st.columns(4)
    if b1.button(f"{'🟢' if st.session_state.g1 else '⚪'} OPERATIVI ({c1_cnt})", use_container_width=True):
        st.session_state.g1 = not st.session_state.g1; st.rerun()
    if b2.button(f"{'🟡' if st.session_state.g2 else '⚪'} TECNICI ({c2_cnt})", use_container_width=True):
        st.session_state.g2 = not st.session_state.g2; st.rerun()
    if b3.button(f"{'🔵' if st.session_state.g3 else '⚪'} CONSEGNE / VARIE ({c3_cnt})", use_container_width=True):
        st.session_state.g3 = not st.session_state.g3; st.rerun()
    if b4.button(f"{'🗄️' if st.session_state.g4 else '⚪'} ARCHIVIATI ({len(filtrati_storico)})", use_container_width=True):
        st.session_state.g4 = not st.session_state.g4; st.rerun()

    visibili = []
    for r in filtrati_attivi:
        g = 1 if r[5] in GRUPPO_1 else (2 if r[5] in GRUPPO_2 else 3)
        if (g == 1 and st.session_state.g1) or (g == 2 and st.session_state.g2) or (g == 3 and st.session_state.g3):
            visibili.append((r, False))
    if st.session_state.g4:
        for r in filtrati_storico:
            visibili.append((r, True))

    if not visibili:
        st.info("Nessun post-it da mostrare con i filtri selezionati.")
    else:
        cols = st.columns(3)
        for idx, (row, is_st) in enumerate(visibili):
            with cols[idx % 3]:
                disegna_card_postit(row, is_st)

def main():
    if "toast_msg" in st.session_state:
        st.toast(st.session_state.pop("toast_msg"))

    if "operatore" not in st.session_state:
        c_log1, c_log2 = st.columns([4, 1])
        c_log1.title("📌 Post-Vis Web — Centrale Operativa")
        if os.path.exists("logo.png"):
            c_log2.image("logo.png", width=130)
        with st.form("login_form"):
            l1, l2 = st.columns([2, 1])
            nome_in = l1.text_input("Nome Operatore:")
            pin_in = l2.text_input("PIN (4 cifre):", type="password", max_chars=4, placeholder="0000")
            if st.form_submit_button("Conferma Login", type="primary"):
                op_uff, ruolo = check_login(nome_in, pin_in)
                if op_uff:
                    st.session_state.operatore, st.session_state.ruolo = op_uff, ruolo
                    st.session_state.inizio_turno = now_it()
                    st.session_state.g1, st.session_state.g2, st.session_state.g3, st.session_state.g4 = True, False, False, False
                    st.session_state.vista_corrente = "bacheca"
                    st.rerun()
                else:
                    st.error("❌ Operatore non attivo o PIN errato.")
        return

    h1, h2, h3, h4, h5, h6, h7 = st.columns([2, 1.2, 1.3, 0.8, 1.2, 1.1, 0.7])
    h1.markdown(f"### 👤 {st.session_state.operatore} `({st.session_state.ruolo})`")
    if h2.button("➕ NUOVO POST-IT", type="primary", use_container_width=True):
        st.session_state.dialog_postit_id = 0; st.rerun()
    lbl_man = "📋 BACHECA" if st.session_state.get("vista_corrente") == "admin" else "🛠️ ANAGRAFICHE"
    if h3.button(lbl_man, use_container_width=True):
        st.session_state.vista_corrente = "bacheca" if st.session_state.get("vista_corrente") == "admin" else "admin"; st.rerun()
    if h4.button("🔑 PIN", use_container_width=True, help="Cambia il tuo PIN personale"):
        st.session_state.cambia_pin_box = not st.session_state.get("cambia_pin_box", False); st.rerun()
    if h5.button("🔄 CAMBIO TURNO", use_container_width=True):
        st.session_state.clear(); st.rerun()
    if h6.button("🚪 FINE TURNO", use_container_width=True):
        st.session_state.conferma_uscita = True; st.rerun()
    if os.path.exists("logo.png"):
        h7.image("logo.png", use_container_width=True)

    if st.session_state.get("cambia_pin_box"):
        with st.container(border=True):
            p1, p2, p3 = st.columns([2, 1, 1])
            nuovo_p = p1.text_input("Nuovo PIN personale (esattamente 4 cifre):", max_chars=4, type="password")
            if p2.button("💾 Salva PIN", type="primary", use_container_width=True):
                if len(nuovo_p.strip()) == 4 and nuovo_p.strip().isdigit():
                    cambia_pin_operatore(st.session_state.operatore, nuovo_p.strip())
                    st.session_state.cambia_pin_box = False
                    st.session_state.toast_msg = "🔑 PIN aggiornato con successo!"; st.rerun()
                else:
                    st.error("Il PIN deve essere composto da 4 numeri.")
            if p3.button("Chiudi", use_container_width=True):
                st.session_state.cambia_pin_box = False; st.rerun()

    if st.session_state.get("conferma_uscita"):
        with st.container(border=True):
            st.warning(f"Confermi l'uscita di **{st.session_state.operatore}** e la generazione del Verbale di Fine Turno?")
            u1, u2 = st.columns(2)
            if u1.button("✅ Conferma e Genera Verbale", type="primary", use_container_width=True):
                st.session_state.verbale_pronto = genera_verbale_fine_turno(st.session_state.operatore, st.session_state.inizio_turno)
                st.session_state.conferma_uscita = False; st.rerun()
            if u2.button("Annulla", use_container_width=True):
                st.session_state.conferma_uscita = False; st.rerun()

    if "verbale_pronto" in st.session_state:
        st.success("✅ Verbale di Fine Turno registrato!")
        st.text_area("Riepilogo Consegna:", value=st.session_state.verbale_pronto, height=220)
        d1, d2 = st.columns(2)
        d1.download_button("📥 Scarica Verbale (.TXT)", st.session_state.verbale_pronto,
                           file_name=f"Verbale_{now_it().strftime('%Y-%m-%d_%H-%M')}_{st.session_state.operatore}.txt",
                           type="primary", use_container_width=True)
        if d2.button("Chiudi Sessione", use_container_width=True):
            st.session_state.clear(); st.rerun()
        return

    st.divider()
    if st.session_state.get("vista_corrente") == "admin":
        render_admin_panel()
    else:
        render_bacheca_h24()

    if "dialog_postit_id" in st.session_state:
        pid = st.session_state.dialog_postit_id
        attivi_now = get_tutti_postit("postit_attivi")
        row_edit = next((r for r in attivi_now if r[0] == pid), None) if pid > 0 else None
        frm_postit_dialog(row_edit)
    elif "dialog_azioni_id" in st.session_state:
        pid = st.session_state.dialog_azioni_id
        is_st = st.session_state.get("dialog_azioni_arch", False)
        sorg = get_tutti_postit("postit_storico") if is_st else get_tutti_postit("postit_attivi")
        row_az = next((r for r in sorg if r[0] == pid), None)
        if row_az:
            frm_azioni_dialog(row_az, is_st)

if __name__ == "__main__":
    main()
