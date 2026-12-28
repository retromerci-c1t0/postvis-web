import streamlit as st
import psycopg2
import html as html_lib
from datetime import datetime, timedelta

# ==============================================================================
# 1. CONFIGURAZIONE E CONNESSIONE SUPABASE
# ==============================================================================
st.set_page_config(page_title="Post-Vis Web", page_icon="📌", layout="wide")
CATEGORIE = [
    "URGENTE (Nota Turno)", "Portierato", "Video Ronda",
    "Inefficienza", "Manutenzione", "PERMANENTE (Consegna)", "Varie"
]

def get_conn():
    try:
        return psycopg2.connect(st.secrets["DATABASE_URL"].strip())
    except Exception as e:
        st.error(f"Errore connessione Database: {type(e).__name__} - {e}")
        st.stop()

# ==============================================================================
# 2. FUNZIONI LOGICHE (CRUD)
# ==============================================================================
def check_login(nome):
    conn = get_conn()
    c = conn.cursor()
    c.execute("SELECT nome, ruolo FROM operatori WHERE LOWER(nome) = %s AND stato = 'ATTIVO'", (nome.lower(),))
    row = c.fetchone()
    conn.close()
    return (row[0], row[1]) if row else (None, None)

def get_postits(tabella, filtro_cat, ricerca):
    if tabella not in ["postit_attivi", "postit_storico"]:
        return []
    conn = get_conn()
    c = conn.cursor()
    query = f"SELECT * FROM {tabella} WHERE 1=1"
    params = []
    if filtro_cat:
        query += f" AND categoria IN ({','.join(['%s']*len(filtro_cat))})"
        params.extend(filtro_cat)
    if ricerca:
        query += " AND (insegna ILIKE %s OR punto_vendita ILIKE %s OR note ILIKE %s)"
        params.extend([f"%{ricerca}%"] * 3)
    c.execute(query + " ORDER BY id DESC", params)
    rows = c.fetchall()
    conn.close()
    return rows

def salva_nuovo_postit(insegna, pv, categoria, data_inizio, data_fine, note, operatore):
    conn = get_conn()
    c = conn.cursor()
    c.execute("SELECT COALESCE(MAX(id), 0) + 1 FROM (SELECT id FROM postit_attivi UNION ALL SELECT id FROM postit_storico) AS t")
    new_id = c.fetchone()[0]
    c.execute("INSERT INTO postit_attivi VALUES (%s, 'Aperto', %s, %s, %s, %s, %s, %s, %s)",
              (new_id, operatore, insegna, pv, categoria, data_inizio, data_fine, note))
    c.execute("INSERT INTO cronologia (id_postit, data_ora, azione, dettaglio, operatore) VALUES (%s, %s, 'APERTURA', %s, %s)",
              (new_id, datetime.now().strftime('%d/%m/%Y %H:%M'), note, operatore))
    conn.commit()
    conn.close()
    return new_id

def modifica_postit(postit_id, insegna, pv, categoria, data_fine, note, operatore):
    conn = get_conn()
    c = conn.cursor()
    c.execute("UPDATE postit_attivi SET insegna=%s, punto_vendita=%s, categoria=%s, data_fine=%s, note=%s WHERE id=%s",
              (insegna, pv, categoria, data_fine, note, postit_id))
    c.execute("INSERT INTO cronologia (id_postit, data_ora, azione, dettaglio, operatore) VALUES (%s, %s, 'MODIFICA', %s, %s)",
              (postit_id, datetime.now().strftime('%d/%m/%Y %H:%M'), f"Note: {note[:50]}", operatore))
    conn.commit()
    conn.close()

def archivia_postit(postit_id, operatore):
    conn = get_conn()
    c = conn.cursor()
    c.execute("SELECT * FROM postit_attivi WHERE id = %s", (postit_id,))
    row = c.fetchone()
    if row:
        ora = datetime.now().strftime('%d/%m/%Y %H:%M')
        c.execute("INSERT INTO postit_storico VALUES (%s, 'Chiuso', %s, %s, %s, %s, %s, %s, %s, %s, %s)",
                  (row[0], row[2], operatore, row[3], row[4], row[5], row[6], row[7], row[8], ora))
        c.execute("INSERT INTO cronologia (id_postit, data_ora, azione, dettaglio, operatore) VALUES (%s, %s, 'CHIUSURA', 'Archiviato', %s)",
                  (postit_id, ora, operatore))
        c.execute("DELETE FROM postit_attivi WHERE id = %s", (postit_id,))
    conn.commit()
    conn.close()

def elimina_postit(postit_id):
    conn = get_conn()
    c = conn.cursor()
    c.execute("DELETE FROM postit_attivi WHERE id = %s", (postit_id,))
    c.execute("DELETE FROM cronologia WHERE id_postit = %s", (postit_id,))
    conn.commit()
    conn.close()
# ==============================================================================
# 3. COLORI, CARD E DIALOG MODALE
# ==============================================================================
def get_colori_categoria(categoria):
    cat = (categoria or "").upper()
    if "URGENTE" in cat: return "#ffe0e0", "#ef4444", "#7f1d1d"
    if "PORTIERATO" in cat: return "#dae4ff", "#3b82f6", "#1e3a8a"
    if "VIDEO RONDA" in cat: return "#eadeff", "#8b5cf6", "#4c1d95"
    if "INEFFICIENZA" in cat: return "#ffebd2", "#f97316", "#7c2d12"
    if "MANUTENZIONE" in cat: return "#fff6cc", "#eab308", "#713f12"
    if "PERMANENTE" in cat: return "#d7f5e1", "#22c55e", "#14532d"
    return "#f1f5f9", "#94a3b8", "#1e293b"

def disegna_blocco_postit(row, tabella):
    if tabella == "postit_attivi":
        pid, op_ap, insegna, pv, cat, d_in, d_fine, nota_raw = (
            row[0], row[2], row[3], row[4], row[5], row[6], row[7], row[8]
        )
        footer = f"Op: {op_ap} • Scad: {d_fine}"
    else:
        pid, op_ap, op_ch, insegna, pv, cat, d_in, d_fine, nota_raw, d_ch = (
            row[0], row[2], row[3], row[4], row[5], row[6], row[7], row[8], row[9], row[10]
        )
        footer = f"Chiuso da: {op_ch} ({d_ch})"

    bg, border, text = get_colori_categoria(cat)
    nota = (nota_raw[:140] + "...") if nota_raw and len(nota_raw) > 150 else (nota_raw or "")
    nota_safe = html_lib.escape(nota).replace("\n", "<br>")
    insegna_safe = html_lib.escape(insegna.upper())
    pv_safe = html_lib.escape(pv.upper())

    # Contenitore unico: bavero laterale sinistro + corpo post-it
    st.markdown(f"""
    <div style="display:flex; border-radius:10px; overflow:hidden; box-shadow:0 3px 8px rgba(0,0,0,0.12); font-family:'Segoe UI',sans-serif; min-height:175px; border:1px solid {border}40;">
        <div style="width:14px; background-color:{border}; flex-shrink:0;"></div>
        <div style="flex:1; background-color:{bg}; padding:12px 14px; display:flex; flex-direction:column; justify-content:space-between;">
            <div>
                <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:4px;">
                    <span style="background:{border}; color:white; font-size:10px; font-weight:700; padding:2px 7px; border-radius:4px; letter-spacing:0.4px;">{cat.upper()}</span>
                    <span style="color:{text}; font-size:11px; font-weight:700; opacity:0.8;">#{pid}</span>
                </div>
                <p style="color:{text}; font-size:15px; font-weight:800; margin:4px 0 6px 0; line-height:1.2;">{insegna_safe} - {pv_safe}</p>
                <hr style="border:0; border-top:1px solid {border}50; margin:6px 0;">
                <p style="color:#1e293b; font-size:13px; margin:6px 0; line-height:1.4;">{nota_safe}</p>
            </div>
            <p style="color:#475569; font-size:11px; margin:8px 0 0 0; text-align:right; font-weight:500;">{footer}</p>
        </div>
    </div>
    """, unsafe_allow_html=True)

    # Pulsante nativo compatto agganciato subito sotto al post-it
    if tabella == "postit_attivi":
        if st.button(f"⚙️ Gestisci #{pid}", key=f"btn_gest_{pid}", use_container_width=True):
            st.session_state.postit_da_gestire = pid
            st.rerun()
    st.markdown("<div style='margin-bottom:10px;'></div>", unsafe_allow_html=True)


def _reset_gestione():
    st.session_state.pop("postit_da_gestire", None)

@st.dialog("⚙️ Gestisci Post-it", on_dismiss=_reset_gestione)
def gestisci_postit(postit_id):
    conn = get_conn()
    c = conn.cursor()
    c.execute("SELECT * FROM postit_attivi WHERE id = %s", (postit_id,))
    row = c.fetchone()
    conn.close()
    if not row:
        _reset_gestione()
        return

    st.write(f"**ID #{row[0]}** | {row[5]} — **{row[3]}** ({row[4]})")
    azione = st.radio("Azione:", ["✏️ Modifica", "🗂️ Archivia", "🗑️ Elimina"], horizontal=True)

    if azione == "✏️ Modifica":
        try:
            default_date = datetime.strptime(str(row[7])[:10], '%Y-%m-%d').date()
        except (ValueError, TypeError):
            default_date = (datetime.now() + timedelta(days=1)).date()
        with st.form("form_modifica"):
            insegna = st.text_input("Insegna *", value=row[3] or "")
            pv = st.text_input("Punto Vendita *", value=row[4] or "")
            idx_cat = CATEGORIE.index(row[5]) if row[5] in CATEGORIE else 0
            categoria = st.selectbox("Categoria", CATEGORIE, index=idx_cat)
            data_fine = st.date_input("Scadenza", value=default_date)
            note = st.text_area("Note operative", value=row[8] or "", height=90)
            c1, c2 = st.columns(2)
            if c1.form_submit_button("💾 Salva", type="primary", use_container_width=True) and insegna.strip() and pv.strip():
                modifica_postit(postit_id, insegna.strip(), pv.strip(), categoria, data_fine.strftime('%Y-%m-%d'), note, st.session_state.operatore)
                st.session_state.toast_msg = "✅ Modifiche salvate!"
                _reset_gestione()
                st.rerun()
            if c2.form_submit_button("Annulla", use_container_width=True):
                _reset_gestione()
                st.rerun()
    elif azione == "🗂️ Archivia":
        st.warning(f"Spostare #{row[0]} nello Storico?")
        c1, c2 = st.columns(2)
        if c1.button("✅ Conferma", type="primary", use_container_width=True):
            archivia_postit(postit_id, st.session_state.operatore)
            st.session_state.toast_msg = f"🗂️ Post-it #{row[0]} archiviato!"
            _reset_gestione()
            st.rerun()
        if c2.button("Annulla", key="ann_a", use_container_width=True):
            _reset_gestione()
            st.rerun()
    elif azione == "🗑️ Elimina":
        st.error(f"Eliminare DEFINITIVAMENTE #{row[0]}?")
        c1, c2 = st.columns(2)
        if c1.button("🗑️ Elimina", type="primary", use_container_width=True):
            elimina_postit(postit_id)
            st.session_state.toast_msg = f"🗑️ Post-it #{row[0]} eliminato."
            _reset_gestione()
            st.rerun()
        if c2.button("Annulla", key="ann_e", use_container_width=True):
            _reset_gestione()
            st.rerun()
# ==============================================================================
# 4. INTERFACCIA PRINCIPALE
# ==============================================================================
def main():
    if "toast_msg" in st.session_state:
        st.toast(st.session_state.pop("toast_msg"))

    if 'operatore' not in st.session_state:
        st.title("📌 Post-Vis Web - Login Turno")
        with st.form("login_form"):
            nome_input = st.text_input("Inserisci il tuo nome operatore:")
            if st.form_submit_button("Conferma Login", type="primary"):
                if not nome_input.strip():
                    st.error("⚠️ Il nome operatore non può essere vuoto.")
                else:
                    nome_uff, ruolo = check_login(nome_input.strip())
                    if nome_uff:
                        st.session_state.operatore = nome_uff
                        st.session_state.ruolo = ruolo
                        st.session_state.inizio_turno = datetime.now()
                        st.rerun()
                    else:
                        st.error("❌ Operatore non trovato. Prova con 'mario' o 'admin'.")
        return

    col_h1, col_h2, col_h3 = st.columns([2, 2, 1])
    col_h1.subheader(f"👤 {st.session_state.operatore}")
    col_h2.caption(f"{st.session_state.ruolo} | Inizio: {st.session_state.inizio_turno.strftime('%d/%m %H:%M')}")
    if col_h3.button("🚪 Esci", use_container_width=True):
        st.session_state.clear()
        st.rerun()
    st.markdown("---")

    st.sidebar.title("🔍 Navigazione e Filtri")
    vista = st.sidebar.radio("Cosa vuoi vedere?", ["📋 Post-it Attivi", "🗄️ Storico Archiviato"])
    filtro_cat = st.sidebar.multiselect("Filtra per Categoria", CATEGORIE)
    ricerca = st.sidebar.text_input("Cerca Insegna, PV o Note...")

    if vista == "📋 Post-it Attivi":
        st.title("📋 Bacheca Post-It Attivi")
        if not st.session_state.get('mostra_form', False):
            if st.button("➕ Nuovo Post-It", use_container_width=True, type="primary"):
                st.session_state.mostra_form = True
                st.rerun()

        if st.session_state.get('mostra_form', False):
            st.info("Inserimento Nuovo Post-It")
            with st.form("form_nuovo"):
                c1, c2 = st.columns(2)
                insegna = c1.text_input("Insegna / Catena *")
                pv = c2.text_input("Punto Vendita *")
                cat = c1.selectbox("Categoria *", CATEGORIE)
                scadenza = c2.date_input("Scadenza *", value=datetime.now() + timedelta(days=1))
                note = st.text_area("Note operative")
                b1, b2 = st.columns(2)
                if b1.form_submit_button("💾 Salva Post-It", type="primary", use_container_width=True):
                    if insegna.strip() and pv.strip() and cat:
                        salva_nuovo_postit(
                            insegna.strip(), pv.strip(), cat,
                            datetime.now().strftime('%Y-%m-%d %H:%M'),
                            scadenza.strftime('%Y-%m-%d'), note, st.session_state.operatore
                        )
                        st.session_state.mostra_form = False
                        st.session_state.toast_msg = "📌 Nuovo Post-it creato!"
                        st.rerun()
                    else:
                        st.error("Compila i campi obbligatori (*)")
                if b2.form_submit_button("❌ Annulla", use_container_width=True):
                    st.session_state.mostra_form = False
                    st.rerun()
        else:
            rows = get_postits("postit_attivi", filtro_cat, ricerca)
            if not rows:
                st.info("🚧 Nessun post-it attivo con questi filtri.")
            else:
                cols = st.columns(3)
                for index, row in enumerate(rows):
                    with cols[index % 3]:
                        disegna_blocco_postit(row, "postit_attivi")
    else:
        st.title("🗄️ Storico Post-It Archiviati")
        rows = get_postits("postit_storico", filtro_cat, ricerca)
        if not rows:
            st.info("🗄️ Nessun post-it archiviato con questi filtri.")
        else:
            cols = st.columns(3)
            for index, row in enumerate(rows):
                with cols[index % 3]:
                    disegna_blocco_postit(row, "postit_storico")

    if 'postit_da_gestire' in st.session_state:
        gestisci_postit(st.session_state.postit_da_gestire)

if __name__ == "__main__":
    main()

