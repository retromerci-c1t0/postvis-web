import streamlit as st
import sqlite3
import pandas as pd
from datetime import datetime, timedelta

# ==============================================================================
# 1. CONFIGURAZIONE PAGINA
# ==============================================================================
st.set_page_config(page_title="Post-Vis Web", page_icon="📌", layout="wide")

# ==============================================================================
# 2. GESTIONE DATABASE SQLITE
# ==============================================================================
DB_NAME = "postvis.db"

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
# 3. FUNZIONI DI SUPPORTO
# ==============================================================================
def check_login(nome):
    conn = sqlite3.connect(DB_NAME)
    query = "SELECT nome, ruolo FROM operatori WHERE LOWER(nome) = ? AND stato = 'ATTIVO'"
    df = pd.read_sql_query(query, conn, params=[nome.lower()])
    conn.close()
    if not df.empty:
        return df.iloc[0]['nome'], df.iloc[0]['ruolo']
    return None, None

def salva_nuovo_postit(insegna, pv, categoria, data_inizio, data_fine, note, operatore):
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute("SELECT COALESCE(MAX(id), 0) + 1 FROM postit_attivi")
    new_id = c.fetchone()[0]
    
    c.execute("""INSERT INTO postit_attivi (id, stato, operatore_apertura, insegna, punto_vendita, categoria, data_inizio, data_fine, note)
                 VALUES (?, 'Aperto', ?, ?, ?, ?, ?, ?, ?)""", 
              (new_id, operatore, insegna, pv, categoria, data_inizio, data_fine, note))
              
    c.execute("""INSERT INTO cronologia (id_postit, data_ora, azione, dettaglio, operatore)
                 VALUES (?, ?, 'APERTURA', ?, ?)""", 
              (new_id, datetime.now().strftime('%d/%m/%Y %H:%M'), note, operatore))
              
    conn.commit()
    conn.close()
    return new_id

# ==============================================================================
# 4. INTERFACCIA UTENTE (UI)
# ==============================================================================
def main():
    if 'operatore' not in st.session_state:
        st.title("📌 Post-Vis Web - Login Turno")
        st.markdown("---")
        nome_input = st.text_input("Inserisci il tuo nome operatore:")
        if st.button("Conferma Login", type="primary"):
            if not nome_input.strip():
                st.error("⚠️ Il nome operatore non può essere vuoto.")
            else:
                nome_ufficiale, ruolo = check_login(nome_input)
                if nome_ufficiale:
                    st.session_state.operatore = nome_ufficiale
                    st.session_state.ruolo = ruolo
                    st.session_state.inizio_turno = datetime.now()
                    st.rerun()
                else:
                    st.error("❌ Operatore non trovato. Prova con 'mario' o 'admin'.")
    else:
        # Header
        col_h1, col_h2, col_h3 = st.columns([2, 2, 1])
        with col_h1: st.subheader(f"👤 {st.session_state.operatore}")
        with col_h2: st.caption(f"{st.session_state.ruolo} | Inizio: {st.session_state.inizio_turno.strftime('%d/%m %H:%M')}")
        with col_h3: 
            if st.button("🚪 Esci"):
                del st.session_state.operatore
                st.rerun()
        st.markdown("---")
        
        # BACHECA
        st.title("📋 Bacheca Post-It")
        col_btn1, col_btn2 = st.columns([3, 1])
        with col_btn1: st.subheader("Post-it Attivi")
        with col_btn2:
            if st.button("➕ Nuovo Post-It", use_container_width=True):
                st.session_state.mostra_form = True

        # FORM INSERIMENTO
        if st.session_state.get('mostra_form', False):
            st.info("Inserimento Nuovo Post-It")
            with st.form("form_nuovo"):
                insegna = st.text_input("Insegna / Catena *")
                pv = st.text_input("Punto Vendita *")
                categoria = st.selectbox("Categoria *", ["Urgente", "Tecnico", "Consegna Permanente", "Varie"])
                note = st.text_area("Note operative")
                
                submitted = st.form_submit_button("💾 Salva Post-It", type="primary")
                if submitted:
                    if insegna and pv and categoria:
                        new_id = salva_nuovo_postit(insegna, pv, categoria, 
                                                    datetime.now(), datetime.now() + timedelta(days=1), 
                                                    note, st.session_state.operatore)
                        st.success(f"✅ Post-It #{new_id} creato!")
                        st.session_state.mostra_form = False
                        st.rerun()
                    else:
                        st.error("Compila i campi obbligatori (*)")
        else:
            # TABELLA DATI
            conn = sqlite3.connect(DB_NAME)
            df = pd.read_sql_query("SELECT id AS 'ID', insegna AS 'Insegna', punto_vendita AS 'Punto Vendita', categoria AS 'Categoria', data_fine AS 'Scadenza', note AS 'Note' FROM postit_attivi ORDER BY id DESC", conn)
            conn.close()
            
            if df.empty:
                st.info("🚧 Nessun post-it attivo in bacheca.")
            else:
                st.dataframe(df, use_container_width=True, hide_index=True)

if __name__ == "__main__":
    main()
