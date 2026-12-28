import streamlit as st
import libsql
import html as html_lib
from datetime import datetime, timedelta

# ==============================================================================
# 1. CONFIGURAZIONE E DATABASE CLOUD (TURSO)
# ==============================================================================
st.set_page_config(page_title="Post-Vis Web", page_icon="📌", layout="wide")
CATEGORIE = [
    "URGENTE (Nota Turno)", "Portierato", "Video Ronda",
    "Inefficienza", "Manutenzione", "PERMANENTE (Consegna)", "Varie"
]

def get_conn():
    url = st.secrets["TURSO_DATABASE_URL"].strip()
    if url.startswith("libsql://"):
        url = url.replace("libsql://", "https://", 1)
    st.info(f"Connessione in corso a: {url}")  # Rimuovere dopo il test
    token = st.secrets["TURSO_AUTH_TOKEN"].strip()
    return libsql.connect(database=url, auth_token=token)


def init_db():
    try:
        conn = get_conn()
        c = conn.cursor()
        c.execute('''CREATE TABLE IF NOT EXISTS operatori (
            id INTEGER PRIMARY KEY, nome TEXT UNIQUE NOT NULL,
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
            id INTEGER PRIMARY KEY, id_postit INTEGER,
            data_ora TEXT, azione TEXT, dettaglio TEXT, operatore TEXT)''')
        c.execute("SELECT COUNT(*) FROM operatori")
        if c.fetchone()[0] == 0:
            c.execute("INSERT INTO operatori (nome, ruolo, stato) VALUES ('admin', 'ADMIN', 'ATTIVO')")
            c.execute("INSERT INTO operatori (nome, ruolo, stato) VALUES ('mario', 'OPERATORE', 'ATTIVO')")
        conn.commit()
        conn.close()
    except Exception as e:
        st.error(f"Dettaglio errore Turso: {type(e).__name__} - {e}")
        st.stop()

if "db_initialized" not in st.session_state:
    init_db()
    st.session_state.db_initialized = True

# ==============================================================================
# 2. FUNZIONI LOGICHE (CRUD)
# ==============================================================================
def check_login(nome):
    conn = get_conn()
    c = conn.cursor()
    c.execute("SELECT nome, ruolo FROM operatori WHERE LOWER(nome) = ? AND stato = 'ATTIVO'", (nome.lower(),))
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
    conn = get_conn()
    c = conn.cursor()
    c.execute("SELECT COALESCE(MAX(id), 0) + 1 FROM (SELECT id FROM postit_attivi UNION ALL SELECT id FROM postit_storico)")
    new_id = c.fetchone()[0]
    c.execute("INSERT INTO postit_attivi VALUES (?, 'Aperto', ?, ?, ?, ?, ?, ?, ?)",
              (new_id, operatore, insegna, pv, categoria, data_inizio, data_fine, note))
    c.execute("INSERT INTO cronologia (id_postit, data_ora, azione, dettaglio, operatore) VALUES (?, ?, 'APERTURA', ?, ?)",
              (new_id, datetime.now().strftime('%d/%m/%Y %H:%M'), note, operatore))
    conn.commit()
    conn.sync()
    conn.close()
    return new_id

def modifica_postit(postit_id, insegna, pv, categoria, data_fine, note, operatore):
    conn = get_conn()
    c = conn.cursor()
    c.execute("UPDATE postit_attivi SET insegna=?, punto_vendita=?, categoria=?, data_fine=?, note=? WHERE id=?",
              (insegna, pv, categoria, data_fine, note, postit_id))
    c.execute("INSERT INTO cronologia (id_postit, data_ora, azione, dettaglio, operatore) VALUES (?, ?, 'MODIFICA', ?, ?)",
              (postit_id, datetime.now().strftime('%d/%m/%Y %H:%M'), f"Note: {note[:50]}", operatore))
    conn.commit()
    conn.sync()
    conn.close()

def archivia_postit(postit_id, operatore):
    conn = get_conn()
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
    conn.sync()
    conn.close()

def elimina_postit(postit_id):
    conn = get_conn()
    c = conn.cursor()
    c.execute("DELETE FROM postit_attivi WHERE id = ?", (postit_id,))
    c.execute("DELETE FROM cronologia WHERE id_postit = ?", (postit_id,))
    conn.commit()
    conn.sync()
    conn.close()
