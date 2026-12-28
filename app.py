import streamlit as st
import sqlite3
from datetime import datetime, timedelta
import os

# ==============================================================================
# 1. CONFIGURAZIONE
# ==============================================================================
st.set_page_config(page_title="Post-Vis Web", page_icon="📌", layout="wide")

# Database in /tmp/ (directory scrivibile su Streamlit Cloud)
DB_NAME = "/tmp/postvis.db"

# ==============================================================================
# 2. INIZIALIZZAZIONE DATABASE (Forza reset ad ogni avvio)
# ==============================================================================
def init_db():
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    
    # Crea le tabelle SOLO se non esistono (non cancella i dati)
    c.execute('''CREATE TABLE IF NOT EXISTS operatori (
                    id INTEGER PRIMARY KEY AUTOINCREMENT, 
                    nome TEXT UNIQUE NOT NULL, 
                    ruolo TEXT DEFAULT 'OPERATORE', 
                    stato TEXT DEFAULT 'ATTIVO')''')
                    
    c.execute('''CREATE TABLE IF NOT EXISTS postit_attivi (
                    id INTEGER PRIMARY KEY, 
                    stato TEXT DEFAULT 'Aperto', 
                    operatore_apertura TEXT, 
                    insegna TEXT, 
                    punto_vendita TEXT, 
                    categoria TEXT, 
                    data_inizio TEXT, 
                    data_fine TEXT, 
                    note TEXT)''')
                    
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
                    data_chiusura TEXT)''')
                    
    c.execute('''CREATE TABLE IF NOT EXISTS cronologia (
                    id INTEGER PRIMARY KEY AUTOINCREMENT, 
                    id_postit INTEGER, 
                    data_ora TEXT, 
                    azione TEXT, 
                    dettaglio TEXT, 
                    operatore TEXT)''')
    
    # Inserisci operatori di test SOLO se la tabella è vuota
    c.execute("SELECT COUNT(*) FROM operatori")
    if c.fetchone()[0] == 0:
        c.execute("INSERT INTO operatori (nome, ruolo, stato) VALUES ('admin', 'ADMIN', 'ATTIVO')")
        c.execute("INSERT INTO operatori (nome, ruolo, stato) VALUES ('mario', 'OPERATORE', 'ATTIVO')")
    
    conn.commit()
    conn.close()
# ==============================================================================
# 3. FUNZIONI LOGICHE
# ==============================================================================
def check_login(nome):
    """Login usando sqlite3 puro (più affidabile di pandas)."""
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute("SELECT nome, ruolo FROM operatori WHERE LOWER(nome) = ? AND stato = 'ATTIVO'", (nome.lower(),))
    row = c.fetchone()
    conn.close()
    if row:
        return row[0], row[1]
    return None, None

def salva_nuovo_postit(insegna, pv, categoria, data_inizio, data_fine, note, operatore):
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute("SELECT COALESCE(MAX(id), 0) + 1 FROM postit_attivi")
    new_id = c.fetchone()[0]
    c.execute("""INSERT INTO postit_attivi 
        (id, stato, operatore_apertura, insegna, punto_vendita, categoria, data_inizio, data_fine, note)
        VALUES (?, 'Aperto', ?, ?, ?, ?, ?, ?, ?)""", 
        (new_id, operatore, insegna, pv, categoria, data_inizio, data_fine, note))
    c.execute("""INSERT INTO cronologia (id_postit, data_ora, azione, dettaglio, operatore)
        VALUES (?, ?, 'APERTURA', ?, ?)""", 
        (new_id, datetime.now().strftime('%d/%m/%Y %H:%M'), note, operatore))
    conn.commit()
    conn.close()
    return new_id

def archivia_postit(postit_id, operatore):
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute("SELECT * FROM postit_attivi WHERE id = ?", (postit_id,))
    row = c.fetchone()
    if not row:
        conn.close()
        return False
    # row: (id, stato, op_ap, insegna, pv, cat, d_inizio, d_fine, note)
    c.execute("""INSERT INTO postit_storico 
        (id, stato, operatore_apertura, operatore_chiusura, insegna, punto_vendita, 
         categoria, data_inizio, data_fine, note, data_chiusura)
        VALUES (?, 'Chiuso', ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (row[0], row[2], operatore, row[3], row[4], row[5], row[6], row[7], row[8], 
         datetime.now().strftime('%d/%m/%Y %H:%M')))
    c.execute("""INSERT INTO cronologia (id_postit, data_ora, azione, dettaglio, operatore)
        VALUES (?, ?, 'CHIUSURA', 'Archiviato da operatore', ?)""",
        (postit_id, datetime.now().strftime('%d/%m/%Y %H:%M'), operatore))
    c.execute("DELETE FROM postit_attivi WHERE id = ?", (postit_id,))
    conn.commit()
    conn.close()
    return True

def get_colori_categoria(categoria):
    cat = categoria.upper()
    if "URGENTE" in cat: return "#ffe0e0", "#ef4444", "#7f1d1d"
    if "PORTIERATO" in cat: return "#dae4ff", "#3b82f6", "#1e3a8a"
    if "VIDEO RONDA" in cat: return "#eadeff", "#8b5cf6", "#4c1d95"
    if "INEFFICIENZA" in cat: return "#ffebd2", "#f97316", "#7c2d12"
    if "MANUTENZIONE" in cat: return "#fff6cc", "#eab308", "#713f12"
    if "PERMANENTE" in cat: return "#d7f5e1", "#22c55e", "#14532d"
    return "#f1f5f9", "#94a3b8", "#1e293b"

def disegna_card_postit(row, operatore):
    bg, border, text = get_colori_categoria(row['Categoria'])
    nota = row['Note'] if row['Note'] else ""
    if len(nota) > 150: nota = nota[:130] + "... [Leggi tutto]"
    
    html = f"""
    <div style="background-color: {bg}; border: 1.5px solid {border}; border-radius: 8px; 
                padding: 12px; margin-bottom: 15px; box-shadow: 2px 2px 5px rgba(0,0,0,0.1); 
                font-family: 'Segoe UI', sans-serif;">
        <p style="color: {text}; font-size: 14px; font-weight: bold; margin: 0 0 5px 0;">
            {row['Insegna'].upper()} - {row['Punto Vendita'].upper()}
        </p>
        <p style="color: {text}; font-size: 11px; font-weight: bold; margin: 0 0 5px 0;">
            {row['Categoria'].upper()}
        </p>
        <hr style="border: 0; border-top: 1px solid {border}; margin: 5px 0;">
        <p style="color: #0f172a; font-size: 13px; margin: 5px 0; min-height: 40px;">{nota}</p>
        <p style="color: #475569; font-size: 10px; margin: 5px 0 0 0; text-align: right;">
            Op: {row['Operatore']} | Scad: {row['Scadenza']}
        </p>
    </div>
    """
    st.markdown(html, unsafe_allow_html=True)
    
    col_a1, col_a2 = st.columns([3, 1])
    with col_a1:
        if st.button("🗂️ Archivia", key=f"arch_{row['ID']}", use_container_width=True):
            if archivia_postit(row['ID'], operatore):
                st.success(f"Post-it #{row['ID']} archiviato in Storico.")
                st.rerun()
    with col_a2:
        if st.button("🗑️", key=f"del_{row['ID']}", help="Elimina definitivamente"):
            st.session_state.elimina_id = row['ID']
            st.rerun()

# ==============================================================================
# 4. INTERFACCIA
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
        col_h1, col_h2, col_h3 = st.columns([2, 2, 1])
        with col_h1: st.subheader(f"👤 {st.session_state.operatore}")
        with col_h2: st.caption(f"{st.session_state.ruolo} | Inizio: {st.session_state.inizio_turno.strftime('%d/%m %H:%M')}")
        with col_h3: 
            if st.button("🚪 Esci"):
                del st.session_state.operatore
                st.rerun()
        st.markdown("---")
        
        st.title("📋 Bacheca Post-It")
        col_btn1, col_btn2 = st.columns([3, 1])
        with col_btn1: st.subheader("Post-it Attivi")
        with col_btn2:
            if st.button("➕ Nuovo Post-It", use_container_width=True):
                st.session_state.mostra_form = True

        if st.session_state.get('mostra_form', False):
            st.info("Inserimento Nuovo Post-It")
            with st.form("form_nuovo"):
                insegna = st.text_input("Insegna / Catena *")
                pv = st.text_input("Punto Vendita *")
                categoria = st.selectbox("Categoria *", 
                    ["URGENTE (Nota Turno)", "Portierato", "Video Ronda", 
                     "Inefficienza", "Manutenzione", "PERMANENTE (Consegna)", "Varie"])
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
            # Gestione eliminazione
            if 'elimina_id' in st.session_state:
                conn = sqlite3.connect(DB_NAME)
                c = conn.cursor()
                c.execute("DELETE FROM postit_attivi WHERE id = ?", (st.session_state.elimina_id,))
                c.execute("DELETE FROM cronologia WHERE id_postit = ?", (st.session_state.elimina_id,))
                conn.commit()
                conn.close()
                del st.session_state.elimina_id
                st.rerun()

            # Lettura dati
            conn = sqlite3.connect(DB_NAME)
            c = conn.cursor()
            c.execute("SELECT id, insegna, punto_vendita, categoria, data_fine, note, operatore_apertura FROM postit_attivi ORDER BY id DESC")
            rows = c.fetchall()
            conn.close()
            
            if not rows:
                st.info("🚧 Nessun post-it attivo in bacheca.")
            else:
                cols = st.columns(3)
                for index, row in enumerate(rows):
                    # Mappa i valori in un dizionario per la funzione disegna_card_postit
                    row_dict = {
                        'ID': row[0], 'Insegna': row[1], 'Punto Vendita': row[2],
                        'Categoria': row[3], 'Scadenza': row[4], 'Note': row[5], 'Operatore': row[6]
                    }
                    col_idx = index % 3
                    with cols[col_idx]:
                        disegna_card_postit(row_dict, st.session_state.operatore)

if __name__ == "__main__":
    main()
