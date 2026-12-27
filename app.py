import streamlit as st
import sqlite3
import pandas as pd
from datetime import datetime

# ==============================================================================
# 1. CONFIGURAZIONE PAGINA (Come le proprietà della UserForm in VBA)
# ==============================================================================
st.set_page_config(page_title="Post-Vis Web", page_icon="📌", layout="wide")

# ==============================================================================
# 2. GESTIONE DATABASE SQLITE (Sostituisce i Fogli Excel)
# ==============================================================================
DB_NAME = "postvis.db"

def init_db():
    """Crea le tabelle se non esistono. Equivalente a creare i fogli Excel."""
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    
    # Tabella Operatori (ex foglio Lista_Operatori)
    c.execute('''CREATE TABLE IF NOT EXISTS operatori (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    nome TEXT UNIQUE NOT NULL,
                    ruolo TEXT DEFAULT 'OPERATORE',
                    stato TEXT DEFAULT 'ATTIVO'
                )''')
    
    # Tabella Post-it Attivi (ex foglio Database_Attivi)
    c.execute('''CREATE TABLE IF NOT EXISTS postit_attivi (
                    id INTEGER PRIMARY KEY,
                    stato TEXT DEFAULT 'Aperto',
                    operatore_apertura TEXT,
                    insegna TEXT,
                    punto_vendita TEXT,
                    categoria TEXT,
                    data_inizio TEXT,
                    data_fine TEXT,
                    note TEXT,
                    sotto_categoria TEXT
                )''')
                
    # Tabella Storico (ex foglio Storico)
    c.execute('''CREATE TABLE IF NOT EXISTS postit_storico (
                    id INTEGER PRIMARY KEY,
                    stato TEXT DEFAULT 'Chiuso',
                    operatore_apertura TEXT,
                    operatore_chiusura TEXT,
                    insegna TEXT,
                    punto_vendita TEXT,
                    categoria TEXT,
                    data_inizio TEXT,
                    data_fine TEXT,
                    note TEXT,
                    sotto_categoria TEXT
                )''')

    # Tabella Cronologia (ex foglio Cronologia_Modifiche)
    c.execute('''CREATE TABLE IF NOT EXISTS cronologia (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    id_postit INTEGER,
                    data_ora TEXT,
                    azione TEXT,
                    dettaglio TEXT,
                    operatore TEXT
                )''')

    # Inseriamo un operatore ADMIN di test se la tabella è vuota
    c.execute("SELECT COUNT(*) FROM operatori")
    if c.fetchone()[0] == 0:
        c.execute("INSERT INTO operatori (nome, ruolo, stato) VALUES ('admin', 'ADMIN', 'ATTIVO')")
        c.execute("INSERT INTO operatori (nome, ruolo, stato) VALUES ('mario', 'OPERATORE', 'ATTIVO')")
        
    conn.commit()
    conn.close()

# Inizializza il DB all'avvio
init_db()

# ==============================================================================
# 3. LOGICA DI LOGIN (Equivalente a frmLogin in VBA)
# ==============================================================================
def check_login(nome):
    """Verifica se l'operatore esiste ed è attivo."""
    conn = sqlite3.connect(DB_NAME)
    # Usiamo LOWER per rendere il login case-insensitive come nel VBA
    query = "SELECT nome, ruolo FROM operatori WHERE LOWER(nome) = ? AND stato = 'ATTIVO'"
    df = pd.read_sql_query(query, conn, params=[nome.lower()])
    conn.close()
    
    if not df.empty:
        return df.iloc[0]['nome'], df.iloc[0]['ruolo']
    return None, None

# ==============================================================================
# 4. INTERFACCIA UTENTE (UI)
# ==============================================================================
def main():
    # Se non c'è operatore in sessione, mostra il Login
    if 'operatore' not in st.session_state:
        st.title("📌 Post-Vis Web - Login Turno")
        st.markdown("---")
        
        nome_input = st.text_input("Inserisci il tuo nome operatore:", focus=True)
        
        col1, col2 = st.columns([1, 4])
        with col1:
            btn_login = st.button("Conferma Login", type="primary")
            
        if btn_login:
            if not nome_input.strip():
                st.error("⚠️ Il nome operatore non può essere vuoto.")
            else:
                nome_ufficiale, ruolo = check_login(nome_input)
                if nome_ufficiale:
                    st.session_state.operatore = nome_ufficiale
                    st.session_state.ruolo = ruolo
                    st.session_state.inizio_turno = datetime.now()
                    st.success(f"✅ Benvenuto/a {nome_ufficiale}. Ruolo: {ruolo}")
                    st.rerun() # Ricarica la pagina per mostrare la bacheca
                else:
                    st.error("❌ Operatore non trovato o cessato. Riprovare.")
                    
    # Se l'operatore è loggato, mostra la Bacheca (per ora vuota)
    else:
        # Header
        col_h1, col_h2, col_h3 = st.columns([2, 2, 1])
        with col_h1:
            st.subheader(f"👤 Operatore: {st.session_state.operatore}")
        with col_h2:
            st.caption(f"Ruolo: {st.session_state.ruolo} | Inizio turno: {st.session_state.inizio_turno.strftime('%d/%m %H:%M')}")
        with col_h3:
            if st.button("🚪 Esci / Fine Turno"):
                # Qui in futuro genereremo il Verbale
                del st.session_state.operatore
                st.rerun()
                
        st.markdown("---")
        st.title("📋 Bacheca Post-It")
        st.info("🚧 La bacheca è pronta. Il prossimo step sarà inserire i pulsanti 'Nuovo Post-It' e i filtri.")

if __name__ == "__main__":
    main()