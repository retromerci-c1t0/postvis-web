import streamlit as st
import sqlite3
import html as html_lib
from datetime import datetime, timedelta

# ==============================================================================
# 1. CONFIGURAZIONE E DATABASE
# ==============================================================================
st.set_page_config(page_title="Post-Vis Web", page_icon="📌", layout="wide")
DB_NAME = "/tmp/postvis.db"
CATEGORIE = [
    "URGENTE (Nota Turno)", "Portierato", "Video Ronda",
    "Inefficienza", "Manutenzione", "PERMANENTE (Consegna)", "Varie"
]

def init_db():
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS operatori (
        id INTEGER PRIMARY KEY AUTOINCREMENT, nome TEXT UNIQUE NOT NULL,
        ruolo TEXT DEFAULT 'OPERATORE', stato TEXT DEFAULT 'ATTIVO')''')
    c.execute('''CREATE TABLE IF NOT EXISTS postit_attivi (
        id INTEGER PRIMARY KEY, stato TEXT DEFAULT 'Aperto',
        operatore_apertura TEXT, insegna TEXT, punto_vendita TEXT,
        categoria TEXT, data_inizio TEXT, data_fine TEXT, note TEXT)''')
    c.execute('''CREATE TABLE IF NOT EXISTS postit_storico (
        id INTEGER PRIMARY KEY, stato TEXT DEFAULT 'Chiuso',
        operatore_apertura TEXT, operatore_chiusura TEXT, insegna TEXT,
        punto_vendita TEXT, categoria TEXT, data_inizio TEXT,
        data_fine TEXT, note TEXT, data_chiusura TEXT)''')
    c.execute('''CREATE TABLE IF NOT EXISTS cronologia (
        id INTEGER PRIMARY KEY AUTOINCREMENT, id_postit INTEGER,
        data_ora TEXT, azione TEXT, dettaglio TEXT, operatore TEXT)''')
    c.execute("SELECT COUNT(*) FROM operatori")
    if c.fetchone()[0] == 0:
        c.execute("INSERT INTO operatori (nome, ruolo, stato) VALUES ('admin', 'ADMIN', 'ATTIVO')")
        c.execute("INSERT INTO operatori (nome, ruolo, stato) VALUES ('mario', 'OPERATORE', 'ATTIVO')")
    conn.commit()
    conn.close()

init_db()

# ==============================================================================
# 2. FUNZIONI LOGICHE (CRUD)
# ==============================================================================
def check_login(nome):
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute("SELECT nome, ruolo FROM operatori WHERE LOWER(nome) = ? AND stato = 'ATTIVO'", (nome.lower(),))
    row = c.fetchone()
    conn.close()
    return (row[0], row[1]) if row else (None, None)

def get_postits(tabella, filtro_cat, ricerca):
    if tabella not in ["postit_attivi", "postit_storico"]:
        return []
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    query = f"SELECT * FROM {tabella} WHERE 1=1"
    params = []
    if filtro_cat:
        query += f" AND categoria IN ({','.join(['?']*len(filtro_cat))})"
        params.extend(filtro_cat)
    if ricerca:
        query += " AND (insegna LIKE ? OR punto_vendita LIKE ? OR note LIKE ?)"
        params.extend([f"%{ricerca}%"] * 3)
    c.execute(query + " ORDER BY id DESC", params)
    rows = c.fetchall()
    conn.close()
    return rows

def salva_nuovo_postit(insegna, pv, categoria, data_inizio, data_fine, note, operatore):
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute("SELECT COALESCE(MAX(id), 0) + 1 FROM (SELECT id FROM postit_attivi UNION ALL SELECT id FROM postit_storico)")
    new_id = c.fetchone()[0]
    c.execute("INSERT INTO postit_attivi VALUES (?, 'Aperto', ?, ?, ?, ?, ?, ?, ?)",
              (new_id, operatore, insegna, pv, categoria, data_inizio, data_fine, note))
    c.execute("INSERT INTO cronologia (id_postit, data_ora, azione, dettaglio, operatore) VALUES (?, ?, 'APERTURA', ?, ?)",
              (new_id, datetime.now().strftime('%d/%m/%Y %H:%M'), note, operatore))
    conn.commit()
    conn.close()
    return new_id

def modifica_postit(postit_id, insegna, pv, categoria, data_fine, note, operatore):
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute("UPDATE postit_attivi SET insegna=?, punto_vendita=?, categoria=?, data_fine=?, note=? WHERE id=?",
              (insegna, pv, categoria, data_fine, note, postit_id))
    c.execute("INSERT INTO cronologia (id_postit, data_ora, azione, dettaglio, operatore) VALUES (?, ?, 'MODIFICA', ?, ?)",
              (postit_id, datetime.now().strftime('%d/%m/%Y %H:%M'), f"Note: {note[:50]}", operatore))
    conn.commit()
    conn.close()

def archivia_postit(postit_id, operatore):
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute("SELECT * FROM postit_attivi WHERE id = ?", (postit_id,))
    row = c.fetchone()
    if row:
        ora = datetime.now().strftime('%d/%m/%Y %H:%M')
        c.execute("INSERT INTO postit_storico VALUES (?, 'Chiuso', ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                  (row[0], row[2], operatore, row[3], row[4], row[5], row[6], row[7], row[8], ora))
        c.execute("INSERT INTO cronologia (id_postit, data_ora, azione, dettaglio, operatore) VALUES (?, ?, 'CHIUSURA', 'Archiviato', ?)",
                  (postit_id, ora, operatore))
        c.execute("DELETE FROM postit_attivi WHERE id = ?", (postit_id,))
    conn.commit()
    conn.close()

def elimina_postit(postit_id):
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute("DELETE FROM postit_attivi WHERE id = ?", (postit_id,))
    c.execute("DELETE FROM cronologia WHERE id_postit = ?", (postit_id,))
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
        footer = f"Op: {op_ap} | Scad: {d_fine}"
    else:
        pid, op_ap, op_ch, insegna, pv, cat, d_in, d_fine, nota_raw, d_ch = (
            row[0], row[2], row[3], row[4], row[5], row[6], row[7], row[8], row[9], row[10]
        )
        footer = f"Chiuso da: {op_ch} il {d_ch}"

    bg, border, text = get_colori_categoria(cat)
    nota = (nota_raw[:130] + "...") if nota_raw and len(nota_raw) > 150 else (nota_raw or "")
    nota_safe = html_lib.escape(nota).replace("\n", "<br>")
    insegna_safe = html_lib.escape(insegna.upper())
    pv_safe = html_lib.escape(pv.upper())

    if tabella == "postit_attivi":
        c_title, c_btn = st.columns([5, 1])
        c_title.markdown(
            f"<div style='background:{border}; color:white; padding:5px 10px; border-radius:6px 6px 0 0; font-size:12px; font-weight:bold;'>#{pid} • {cat.upper()}</div>",
            unsafe_allow_html=True
        )
        if c_btn.button("⚙️", key=f"btn_gest_{pid}", help="Gestisci post-it"):
            st.session_state.postit_da_gestire = pid
            st.rerun()
    else:
        st.markdown(
            f"<div style='background:{border}; color:white; padding:5px 10px; border-radius:6px 6px 0 0; font-size:12px; font-weight:bold;'>#{pid} • {cat.upper()} [CHIUSO]</div>",
            unsafe_allow_html=True
        )

    st.markdown(f"""
    <div style="background:{bg}; border-left:5px solid {border}; border-right:1px solid {border}; border-bottom:1px solid {border}; border-radius:0 0 8px 8px; padding:12px; box-shadow:2px 2px 5px rgba(0,0,0,0.08); font-family:'Segoe UI',sans-serif; min-height:150px; margin-bottom:14px;">
        <p style="color:{text}; font-size:14px; font-weight:bold; margin:0 0 6px 0;">{insegna_safe} - {pv_safe}</p>
        <hr style="border:0; border-top:1px solid {border}; margin:5px 0;">
        <p style="color:#0f172a; font-size:13px; margin:6px 0; min-height:55px;">{nota_safe}</p>
        <p style="color:#475569; font-size:11px; margin:8px 0 0 0; text-align:right;">{footer}</p>
    </div>
    """, unsafe_allow_html=True)

def _reset_gestione():
    st.session_state.pop("postit_da_gestire", None)

@st.dialog("⚙️ Gestisci Post-it", on_dismiss=_reset_gestione)
def gestisci_postit(postit_id):
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute("SELECT * FROM postit_attivi WHERE id = ?", (postit_id,))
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

