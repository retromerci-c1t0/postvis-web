import streamlit as st
import html as html_lib
from datetime import datetime
from db import (
    GRUPPO_1, GRUPPO_2, GRUPPO_3, now_it,
    check_login, get_tutti_postit, get_insegne_attive, get_negozi_attivi,
    genera_verbale_fine_turno
)
from dialogs import frm_postit_dialog, frm_azioni_dialog
from admin_panel import render_admin_panel

st.set_page_config(page_title="Post-Vis Web", page_icon="📌", layout="wide")

def get_colori_postit(cat, is_archiviato, is_scaduto):
    if is_archiviato:
        return "#e2e8f0", "#94a3b8", "#334155", "1.5px"
    c = (cat or "").upper()
    if "URGENTE" in c: bg, bd, tx = "#ffe0e0", "#ef4444", "#7f1d1d"
    elif "PORTIERATO" in c: bg, bd, tx = "#daecff", "#3b82f6", "#1e3a8a"
    elif "VIDEO RONDA" in c: bg, bd, tx = "#eadeff", "#8b5cf6", "#4c1d95"
    elif "INEFFICIENZA" in c: bg, bd, tx = "#ffebd2", "#f97316", "#7c2d12"
    elif "MANUTENZIONE" in c: bg, bd, tx = "#fff6cc", "#eab308", "#713f12"
    elif "PERMANENTE" in c: bg, bd, tx = "#d7f5e1", "#22c55e", "#14532d"
    else: bg, bd, tx = "#f1f5f9", "#94a3b8", "#1e293b"
    if is_scaduto:
        return bg, "#dc2626", tx, "3px"
    return bg, bd, tx, "1.5px"

def is_postit_scaduto(cat, data_fine, is_archiviato):
    if is_archiviato or cat == "PERMANENTE (Consegna)" or str(data_fine).upper() == "PERMANENTE":
        return False
    try:
        return datetime.strptime(str(data_fine), '%d/%m/%Y %H:%M') < now_it()
    except ValueError:
        return False

def disegna_card_postit(row, is_archiviato=False):
    if is_archiviato:
        pid, op_ap, op_ch, insegna, pv, cat, d_in, d_fine, nota_raw, d_ch, sottocat = (
            row[0], row[2], row[3], row[4], row[5], row[6], row[7], row[8], row[9], row[10], row[11]
        )
        str_scad = f"Chiuso: {d_ch}"
        scaduto = False
    else:
        pid, op_ap, insegna, pv, cat, d_in, d_fine, nota_raw, sottocat = (
            row[0], row[2], row[3], row[4], row[5], row[6], row[7], row[8], row[9]
        )
        scaduto = is_postit_scaduto(cat, d_fine, False)
        if cat == "PERMANENTE (Consegna)" or str(d_fine).upper() == "PERMANENTE":
            str_scad = "PERMANENTE"
        else:
            str_scad = f"{'🚨 SCADUTO ' if scaduto else 'Scad: '}{d_fine}"

    bg, border, text, weight = get_colori_postit(cat, is_archiviato, scaduto)
    nota = (nota_raw[:130] + "... [Leggi tutto]") if nota_raw and len(nota_raw) > 150 else (nota_raw or "")
    nota_safe = html_lib.escape(nota).replace("\n", " ")
    titolo_sito = html_lib.escape(f"{'[ARCHIVIATO] ' if is_archiviato else ''}{insegna.upper()} - {pv.upper()}")
    badge = html_lib.escape(cat.upper() + (f" • [{sottocat.upper()}]" if sottocat else ""))
    footer_col = "#dc2626" if scaduto else "#475569"

    key_pfx = f"st_{pid}" if is_archiviato else f"at_{pid}"
    st.markdown(f"""
    <style>
    div[data-testid="stVerticalBlock"]:has(> div.element-container #anchor-{key_pfx}) {{
        position: relative; border-radius: 10px; margin-bottom: 14px; transition: transform 0.12s ease;
    }}
    div[data-testid="stVerticalBlock"]:has(> div.element-container #anchor-{key_pfx}):hover {{
        transform: translateY(-2px);
    }}
    div[data-testid="stVerticalBlock"]:has(> div.element-container #anchor-{key_pfx}) div.stButton {{
        position: absolute; inset: 0; z-index: 10; margin: 0 !important;
    }}
    div[data-testid="stVerticalBlock"]:has(> div.element-container #anchor-{key_pfx}) div.stButton button {{
        width: 100% !important; height: 100% !important; opacity: 0 !important; cursor: pointer !important;
    }}
    </style>
    """, unsafe_allow_html=True)

    with st.container():
        st.markdown(f'<div id="anchor-{key_pfx}" style="display:none;"></div>', unsafe_allow_html=True)
        st.markdown(f"""
        <div style="background:{bg}; border:{weight} solid {border}; border-radius:10px; padding:12px 14px;
                    box-shadow:0 3px 8px rgba(0,0,0,0.14); font-family:'Segoe UI',sans-serif; min-height:168px;
                    display:flex; flex-direction:column; justify-content:space-between;">
            <div>
                <div style="display:flex; justify-content:space-between; align-items:center;">
                    <span style="color:{text}; font-size:14px; font-weight:800;">{titolo_sito}</span>
                    <span style="color:{text}; font-size:11px; font-weight:700; opacity:0.75;">#{pid}</span>
                </div>
                <p style="color:{text}; font-size:10.5px; font-weight:700; margin:3px 0 5px 0;">{badge}</p>
                <hr style="border:0; border-top:1px solid {border}; margin:5px 0;">
                <p style="color:#0f172a; font-size:13px; margin:6px 0; line-height:1.35;">{nota_safe}</p>
            </div>
            <p style="color:{footer_col}; font-size:11px; font-weight:{'700' if scaduto else '500'}; margin:8px 0 0 0; text-align:right;">
                Op: {op_ap} &nbsp;|&nbsp; {str_scad}
            </p>
        </div>
        """, unsafe_allow_html=True)
        if st.button("Apri", key=f"click_{key_pfx}"):
            st.session_state.dialog_azioni_id = pid
            st.session_state.dialog_azioni_arch = is_archiviato
            st.session_state.pop("sub_azione_ticket", None)
            st.rerun()
def main():
    if "toast_msg" in st.session_state:
        st.toast(st.session_state.pop("toast_msg"))

    if "operatore" not in st.session_state:
        st.title("📌 Post-Vis Web — Centrale Operativa")
        with st.form("login_form"):
            nome_in = st.text_input("Inserisci il tuo nome operatore:")
            if st.form_submit_button("Conferma Login", type="primary"):
                op_uff, ruolo = check_login(nome_in)
                if op_uff:
                    st.session_state.operatore = op_uff
                    st.session_state.ruolo = ruolo
                    st.session_state.inizio_turno = now_it()
                    st.session_state.g1, st.session_state.g2, st.session_state.g3 = True, False, False
                    st.session_state.vista_corrente = "bacheca"
                    st.rerun()
                else:
                    st.error("❌ Operatore non trovato o cessato.")
        return

    attivi_all = get_tutti_postit("postit_attivi")
    scaduti_tot = sum(1 for r in attivi_all if is_postit_scaduto(r[5], r[7], False))

    # --- PLANCIA SUPERIORE ---
    h1, h2, h3, h4, h5 = st.columns([2.2, 1.3, 1.3, 1.3, 1.2])
    h1.markdown(f"### 👤 {st.session_state.operatore} `({st.session_state.ruolo})`")
    if scaduti_tot > 0:
        h1.error(f"🚨 **{scaduti_tot} POST-IT SCADUTI** da verificare in bacheca!")
    if h2.button("➕ NUOVO POST-IT", type="primary", use_container_width=True):
        st.session_state.dialog_postit_id = 0
        st.rerun()
    if h3.button("🛠️ MANUTENZIONE", use_container_width=True):
        if st.session_state.ruolo == "ADMIN":
            st.session_state.vista_corrente = "admin" if st.session_state.get("vista_corrente") == "bacheca" else "bacheca"
            st.rerun()
        else:
            st.warning("Accesso riservato al profilo ADMIN.")
    if h4.button("🔄 CAMBIO TURNO", use_container_width=True):
        st.session_state.clear()
        st.rerun()
    if h5.button("🚪 FINE TURNO", use_container_width=True):
        st.session_state.conferma_uscita = True
        st.rerun()

    # Conferma Fine Turno + Verbale .txt
    if st.session_state.get("conferma_uscita"):
        with st.container(border=True):
            st.warning(f"Confermi l'uscita di **{st.session_state.operatore}** e la generazione del Verbale di Fine Turno?")
            u1, u2 = st.columns(2)
            if u1.button("✅ Conferma e Genera Verbale", type="primary", use_container_width=True):
                verbale = genera_verbale_fine_turno(st.session_state.operatore, st.session_state.inizio_turno)
                st.session_state.verbale_pronto = verbale
                st.session_state.conferma_uscita = False
                st.rerun()
            if u2.button("Annulla", use_container_width=True):
                st.session_state.conferma_uscita = False
                st.rerun()

    if "verbale_pronto" in st.session_state:
        st.success("✅ Verbale di Fine Turno registrato!")
        st.text_area("Riepilogo Consegna:", value=st.session_state.verbale_pronto, height=220)
        d1, d2 = st.columns(2)
        d1.download_button("📥 Scarica Verbale (.TXT)", st.session_state.verbale_pronto,
                           file_name=f"Verbale_{now_it().strftime('%Y-%m-%d_%H-%M')}_{st.session_state.operatore}.txt",
                           type="primary", use_container_width=True)
        if d2.button("Chiudi Sessione", use_container_width=True):
            st.session_state.clear()
            st.rerun()
        return

    st.divider()
    if st.session_state.get("vista_corrente") == "admin":
        render_admin_panel()
        return

    # --- FILTRI RICERCA (PV E TESTO) ---
    f1, f2, f3, f4 = st.columns([1.5, 1.5, 2, 1])
    insegne = ["Tutte le Insegne"] + get_insegne_attive()
    sel_ins = f1.selectbox("Filtra Insegna:", insegne)
    negozi = ["Tutti i PV"] + (get_negozi_attivi(sel_ins) if sel_ins != "Tutte le Insegne" else [])
    sel_pv = f2.selectbox("Filtra Punto Vendita:", negozi)
    ricerca = f3.text_input("🔍 Cerca Testo (sito, nota, operatore)...")
    ha_filtro = (sel_ins != "Tutte le Insegne" or sel_pv != "Tutti i PV" or bool(ricerca.strip()))
    includi_storico = f4.checkbox("Includi Archiviati", value=False, disabled=not ha_filtro)

    def match_filtro(r, is_st=False):
        ins_v, pv_v, cat_v, op_v, nota_v = (r[4], r[5], r[6], r[2], r[9]) if is_st else (r[3], r[4], r[5], r[2], r[8])
        if sel_ins != "Tutte le Insegne" and ins_v != sel_ins: return False
        if sel_pv != "Tutti i PV" and pv_v != sel_pv: return False
        if ricerca.strip():
            blob = f"{ins_v} {pv_v} {cat_v} {op_v} {nota_v}".upper()
            if ricerca.strip().upper() not in blob: return False
        return True

    filtrati_attivi = [r for r in attivi_all if match_filtro(r, False)]
    c1_cnt = sum(1 for r in filtrati_attivi if r[5] in GRUPPO_1)
    c2_cnt = sum(1 for r in filtrati_attivi if r[5] in GRUPPO_2)
    c3_cnt = sum(1 for r in filtrati_attivi if r[5] in GRUPPO_3)

    # --- 3 TASTI GRUPPO OPERATIVO ---
    b1, b2, b3 = st.columns(3)
    if b1.button(f"{'🟢' if st.session_state.g1 else '⚪'} OPERATIVI ({c1_cnt})", use_container_width=True):
        st.session_state.g1 = not st.session_state.g1; st.rerun()
    if b2.button(f"{'🟡' if st.session_state.g2 else '⚪'} TECNICI ({c2_cnt})", use_container_width=True):
        st.session_state.g2 = not st.session_state.g2; st.rerun()
    if b3.button(f"{'🔵' if st.session_state.g3 else '⚪'} CONSEGNE / VARIE ({c3_cnt})", use_container_width=True):
        st.session_state.g3 = not st.session_state.g3; st.rerun()

    visibili = []
    for r in filtrati_attivi:
        g = 1 if r[5] in GRUPPO_1 else (2 if r[5] in GRUPPO_2 else 3)
        if (g == 1 and st.session_state.g1) or (g == 2 and st.session_state.g2) or (g == 3 and st.session_state.g3):
            visibili.append((r, False))

    if ha_filtro and includi_storico:
        for r in get_tutti_postit("postit_storico"):
            if match_filtro(r, True):
                visibili.append((r, True))

    if not visibili:
        st.info("Nessun post-it da mostrare con i filtri selezionati.")
    else:
        cols = st.columns(3)
        for idx, (row, is_st) in enumerate(visibili):
            with cols[idx % 3]:
                disegna_card_postit(row, is_st)

    # --- APERTURA DIALOG MODALI ---
    if "dialog_postit_id" in st.session_state:
        pid = st.session_state.dialog_postit_id
        row_edit = next((r for r in attivi_all if r[0] == pid), None) if pid > 0 else None
        frm_postit_dialog(row_edit)
    elif "dialog_azioni_id" in st.session_state:
        pid = st.session_state.dialog_azioni_id
        is_st = st.session_state.get("dialog_azioni_arch", False)
        sorg = get_tutti_postit("postit_storico") if is_st else attivi_all
        row_az = next((r for r in sorg if r[0] == pid), None)
        if row_az:
            frm_azioni_dialog(row_az, is_st)

if __name__ == "__main__":
    main()


