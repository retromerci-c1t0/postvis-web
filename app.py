import streamlit as st
import sqlite3
from datetime import datetime, timedelta

# ==============================================================================
# 1. CONFIGURAZIONE
# ==============================================================================
st.set_page_config(page_title="Post-Vis Web", page_icon="📌", layout="wide")
DB_NAME = "/tmp/postvis.db"
CATEGORIE = ["URGENTE (Nota Turno)", "Portierato", "Video Ronda", "Inefficienza", "Manutenzione", "PERMANENTE (Consegna)", "Varie"]

# ==============================================================================
# 2. DATABASE
# ==============================================================================
def init_db():
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS operatori (id INTEGER PRIMARY KEY AUTOINCREMENT, nome TEXT UNIQUE NOT NULL, ruolo TEXT DEFAULT 'OPERATORE', stato TEXT DEFAULT 'ATTIVO')''')
    c.execute('''CREATE TABLE IF NOT EXISTS postit_attivi (id INTEGER PRIMARY KEY, stato TEXT DEFAULT 'Aperto', operatore_apertura TEXT, insegna TEXT, punto_vendita TEXT, categoria TEXT, data_inizio TEXT, data_fine TEXT, note TEXT)''')
    c.execute('''CREATE TABLE IF NOT EXISTS postit_storico (id INTEGER PRIMARY KEY, stato TEXT DEFAULT 'Chiuso', operatore_apertura TEXT, operatore_chiusura TEXT, insegna TEXT, punto_vendita TEXT, categoria TEXT, data_inizio TEXT, data_fine TEXT, note TEXT, data_chiusura TEXT)''')
    c.execute('''CREATE TABLE IF NOT EXISTS cronologia (id INTEGER PRIMARY KEY AUTOINCREMENT, id_postit INTEGER, data_ora TEXT, azione TEXT, dettaglio TEXT, operatore TEXT)''')
    c.execute("SELECT COUNT(*) FROM operatori")
    if c.fetchone()[0] == 0:
        c.execute("INSERT INTO operatori (nome, ruolo, stato) VALUES ('admin', 'ADMIN', 'ATTIVO')")
        c.execute("INSERT INTO operatori (nome, ruolo, stato) VALUES ('mario', 'OPERATORE', 'ATTIVO')")
    conn.commit()
    conn.close()

init_db()

# ==============================================================================
# 3. FUNZIONI LOGICHE
# ==============================================================================
def check_login(nome):
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute("SELECT nome, ruolo FROM operatori WHERE LOWER(nome) = ? AND stato = 'ATTIVO'", (nome.lower(),))
    row = c.fetchone()
    conn.close()
    return (row[0], row[1]) if row else (None, None)

def get_postits(tabella, filtro_cat, ricerca):
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    query = f"SELECT * FROM {tabella} WHERE 1=1"
    params = []
    if filtro_cat:
        placeholders = ','.join(['?'] * len(filtro_cat))
        query += f" AND categoria IN ({placeholders})"
        params.extend(filtro_cat)
    if ricerca:
        query += " AND (insegna LIKE ? OR punto_vendita LIKE ?)"
        params.extend([f"%{ricerca}%", f"%{ricerca}%"])
    query += " ORDER BY id DESC"
    c.execute(query, params)
    rows = c.fetchall()
    conn.close()
    return rows

def salva_nuovo_postit(insegna, pv, categoria, data_inizio, data_fine, note, operatore):
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute("SELECT COALESCE(MAX(id), 0) + 1 FROM postit_attivi")
    new_id = c.fetchone()[0]
    c.execute("INSERT INTO postit_attivi (id, stato, operatore_apertura, insegna, punto_vendita, categoria, data_inizio, data_fine, note) VALUES (?, 'Aperto', ?, ?, ?, ?, ?, ?, ?)", (new_id, operatore, insegna, pv, categoria, data_inizio, data_fine, note))
    c.execute("INSERT INTO cronologia (id_postit, data_ora, azione, dettaglio, operatore) VALUES (?, ?, 'APERTURA', ?, ?)", (new_id, datetime.now().strftime('%d/%m/%Y %H:%M'), note, operatore))
    conn.commit()
    conn.close()
    return new_id

def modifica_postit(postit_id, insegna, pv, categoria, data_fine, note, operatore):
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute("UPDATE postit_attivi SET insegna=?, punto_vendita=?, categoria=?, data_fine=?, note=? WHERE id=?", (insegna, pv, categoria, data_fine, note, postit_id))
    c.execute("INSERT INTO cronologia (id_postit, data_ora, azione, dettaglio, operatore) VALUES (?, ?, 'MODIFICA', ?, ?)", (postit_id, datetime.now().strftime('%d/%m/%Y %H:%M'), f"Note: {note[:50]}", operatore))
    conn.commit()
    conn.close()

def archivia_postit(postit_id, operatore):
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute("SELECT * FROM postit_attivi WHERE id = ?", (postit_id,))
    row = c.fetchone()
    if not row:
        conn.close()
        return False
    c.execute("INSERT INTO postit_storico (id, stato, operatore_apertura, operatore_chiusura, insegna, punto_vendita, categoria, data_inizio, data_fine, note, data_chiusura) VALUES (?, 'Chiuso', ?, ?, ?, ?, ?, ?, ?, ?, ?)", (row[0], row[2], operatore, row[3], row[4], row[5], row[6], row[7], row[8], datetime.now().strftime('%d/%m/%Y %H:%M')))
    c.execute("INSERT INTO cronologia (id_postit, data_ora, azione, dettaglio, operatore) VALUES (?, ?, 'CHIUSURA', 'Archiviato', ?)", (postit_id, datetime.now().strftime('%d/%m/%Y %H:%M'), operatore))
    c.execute("DELETE FROM postit_attivi WHERE id = ?", (postit_id,))
    conn.commit()
    conn.close()
    return True

def elimina_postit(postit_id):
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute("DELETE FROM postit_attivi WHERE id = ?", (postit_id,))
    c.execute("DELETE FROM cronologia WHERE id_postit = ?", (postit_id,))
    conn.commit()
    conn.close()

def get_colori_categoria(categoria):
    cat = categoria.upper()
    if "URGENTE" in cat: return "#ffe0e0", "#ef4444", "#7f1d1d"
    if "PORTIERATO" in cat: return "#dae4ff", "#3b82f6", "#1e3a8a"
    if "VIDEO RONDA" in cat: return "#eadeff", "#8b5cf6", "#4c1d95"
    if "INEFFICIENZA" in cat: return "#ffebd2", "#f97316", "#7c2d12"
    if "MANUTENZIONE" in cat: return "#fff6cc", "#eab308", "#713f12"
    if "PERMANENTE" in cat: return "#d7f5e1", "#22c55e", "#14532d"
    return "#f1f5f9", "#94a3b8", "#1e293b"

def disegna_blocco_postit(row, tabella):
    """Bavero stretto con ingranaggio dentro + post-it attaccato."""
    bg, border, text = get_colori_categoria(row[5])
    nota = row[8] if row[8] else ""
    if len(nota) > 150: nota = nota[:130] + "..."
    footer = f"Op: {row[2]} | Scad: {row[7]}" if tabella == "postit_attivi" else f"Chiuso da: {row[3]} il {row[10]}"
    
    # Due colonne: bavero stretto (20px) + post-it
    col_bavero, col_postit = st.columns([0.06, 0.94])
    
    with col_bavero:
        # Bavero colorato con pulsante ingranaggio dentro
        st.markdown(f'''
            <div style="background-color: {border}; border-radius: 8px 0 0 8px; min-height: 180px; 
                        display: flex; align-items: flex-start; justify-content: center; padding-top: 8px;">
        ''', unsafe_allow_html=True)
        if st.button("⚙️", key=f"gear_{row[0]}", help="Gestisci post-it", type="tertiary"):
            st.session_state.postit_da_gestire = row[0]
            st.rerun()
        st.markdown('</div>', unsafe_allow_html=True)
    
    with col_postit:
        # Post-it attaccato al bavero (bordo sinistro piatto)
        html = f"""
        <div style="background-color: {bg}; border: 1.5px solid {border}; border-left: none; border-radius: 0 8px 8px 0; 
                    padding: 12px; min-height: 180px; box-shadow: 2px 2px 5px rgba(0,0,0,0.1); 
                    font-family: 'Segoe UI', sans-serif;">
            <p style="color: {text}; font-size: 14px; font-weight: bold; margin: 0 0 5px 0;">{row[3].upper()} - {row[4].upper()}</p>
            <p style="color: {text}; font-size: 11px; font-weight: bold; margin: 0 0 5px 0;">{row[5].upper()}</p>
            <hr style="border: 0; border-top: 1px solid {border}; margin: 5px 0;">
            <p style="color: #0f172a; font-size: 13px; margin: 5px 0; min-height: 40px;">{nota}</p>
            <p style="color: #475569; font-size: 10px; margin: 5px 0 0 0; text-align: right;">{footer}</p>
        </div>
        """
        st.markdown(html, unsafe_allow_html=True)

# ==============================================================================
# 4. DIALOG MODALE (popup)
# ==============================================================================
@st.dialog("⚙️ Gestisci Post-it")
def gestisci_postit(postit_id):
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute("SELECT * FROM postit_attivi WHERE id = ?", (postit_id,))
    row = c.fetchone()
    conn.close()
    
    if not row:
        st.error("Post-it non trovato")
        if 'postit_da_gestire' in st.session_state:
            del st.session_state.postit_da_gestire
        return
    
    st.write(f"**ID #{row[0]}** | {row[5]}")
    st.write(f"**{row[3]}** - {row[4]}")
    st.divider()
    
    azione = st.radio("Scegli cosa fare:", ["✏️ Modifica", "🗂️ Archivia", "🗑️ Elimina"], horizontal=True)
    
    if azione == "✏️ Modifica":
        st.subheader("Modifica Post-it")
        with st.form("form_modifica"):
            insegna = st.text_input("Insegna / Catena", value=row[3])
            pv = st.text_input("Punto Vendita", value=row[4])
            try:
                idx_cat = CATEGORIE.index(row[5])
            except ValueError:
                idx_cat = 0
            categoria = st.selectbox("Categoria", CATEGORIE, index=idx_cat)
            data_fine = st.date_input("Scadenza", value=datetime.strptime(row[7][:10], '%Y-%m-%d') if row[7] and len(row[7]) >= 10 else datetime.now() + timedelta(days=1))
            note = st.text_area("Note operative", value=row[8] or "", height=100)
            col_m1, col_m2 = st.columns(2)
            with col_m1:
                salva = st.form_submit_button("💾 Salva modifiche", type="primary")
            with col_m2:
                annulla = st.form_submit_button("Annulla")
            if salva:
                modifica_postit(postit_id, insegna, pv, categoria, data_fine.strftime('%Y-%m-%d'), note, st.session_state.operatore)
                del st.session_state.postit_da_gestire
                st.success("✅ Modifiche salvate!")
                st.rerun()
            if annulla:
                del st.session_state.postit_da_gestire
                st.rerun()
    elif azione == "🗂️ Archivia":
        st.warning(f"Archiviare il post-it #{row[0]}? Verrà spostato nello Storico.")
        col_a1, col_a2 = st.columns(2)
        with col_a1:
            if st.button("✅ Conferma archiviazione", type="primary"):
                archivia_postit(postit_id, st.session_state.operatore)
                del st.session_state.postit_da_gestire
                st.success("Archiviato!")
                st.rerun()
        with col_a2:
            if st.button("Annulla"):
                del st.session_state.postit_da_gestire
                st.rerun()
    elif azione == "🗑️ Elimina":
        st.error(f"⚠️ Eliminare DEFINITIVAMENTE il post-it #{row[0]}? Azione non reversibile.")
        col_e1, col_e2 = st.columns(2)
        with col_e1:
            if st.button("🗑️ Sì, elimina", type="primary"):
                elimina_postit(postit_id)
                del st.session_state.postit_da_gestire
                st.success("Eliminato!")
                st.rerun()
        with col_e2:
            if st.button("Annulla"):
                del st.session_state.postit_da_gestire
                st.rerun()

# ==============================================================================
# 5. INTERFACCIA PRINCIPALE
# ==============================================================================
def main():
    if 'operatore' not in st.session_state:
        st.title("📌 Post-Vis Web - Login Turno")
        nome_input = st.text_input("Inserisci il tuo nome operatore:")
        if st.button("Conferma Login", type="primary"):
            if not nome_input.strip():
                st.error("⚠️ Il nome operatore non può essere vuoto.")
            else:
                nome_uff, ruolo = check_login(nome_input)
                if nome_uff:
                    st.session_state.operatore = nome_uff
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

        st.sidebar.title("🔍 Navigazione e Filtri")
        vista = st.sidebar.radio("Cosa vuoi vedere?", ["📋 Post-it Attivi", "🗄️ Storico Archiviato"])
        filtro_cat = st.sidebar.multiselect("Filtra per Categoria", CATEGORIE)
        ricerca = st.sidebar.text_input("Cerca Insegna o Punto Vendita...")

        if vista == "📋 Post-it Attivi":
            st.title("📋 Bacheca Post-It Attivi")
            if st.button("➕ Nuovo Post-It", use_container_width=True):
                st.session_state.mostra_form = True

            if st.session_state.get('mostra_form', False):
                st.info("Inserimento Nuovo Post-It")
                with st.form("form_nuovo"):
                    insegna = st.text_input("Insegna / Catena *")
                    pv = st.text_input("Punto Vendita *")
                    cat = st.selectbox("Categoria *", CATEGORIE)
                    note = st.text_area("Note operative")
                    if st.form_submit_button("💾 Salva Post-It", type="primary"):
                        if insegna and pv and cat:
                            salva_nuovo_postit(insegna, pv, cat, datetime.now(), datetime.now() + timedelta(days=1), note, st.session_state.operatore)
                            st.session_state.mostra_form = False
                            st.rerun()
                        else:
                            st.error("Compila i campi obbligatori (*)")
            else:
                rows = get_postits("postit_attivi", filtro_cat, ricerca)
                if not rows:
                    st.info("🚧 Nessun post-it attivo con questi filtri.")
                else:
                    cols = st.columns(3)
                    for index, row in enumerate(rows):
                        with cols[index % 3]:
                            # 1. Disegna il blocco unico (Bavero + Post-it)
                            disegna_blocco_postit(row, "postit_attivi")
                            
                            # 2. Disegna l'ingranaggio SOTTO, allineato a sinistra
                            col_gear, col_empty = st.columns([0.12, 0.88])
                            with col_gear:
                                if st.button("⚙️", key=f"gear_{row[0]}", help="Gestisci post-it", type="tertiary", use_container_width=True):
                                    st.session_state.postit_da_gestire = row[0]
                                    st.rerun()
        else:
            st.title("🗄️ Storico Post-It Archiviati")
            rows = get_postits("postit_storico", filtro_cat, ricerca)
            if not rows:
                st.info("🗄️ Nessun post-it archiviato con questi filtri.")
            else:
                cols = st.columns(3)
                for index, row in enumerate(rows):
                    with cols[index % 3]:
                        # Per lo storico usiamo un blocco unico senza bavero scuro (tutto colore chiaro)
                        bg, border, text = get_colori_categoria(row[5])
                        nota = row[8] if row[8] else ""
                        if len(nota) > 150: nota = nota[:130] + "..."
                        html = f"""
                        <div style="background-color: {bg}; border: 1.5px solid {border}; border-radius: 8px; 
                                    padding: 12px; box-shadow: 2px 2px 5px rgba(0,0,0,0.1); font-family: 'Segoe UI', sans-serif;">
                            <p style="color: {text}; font-size: 14px; font-weight: bold; margin: 0 0 5px 0;">{row[3].upper()} - {row[4].upper()}</p>
                            <p style="color: {text}; font-size: 11px; font-weight: bold; margin: 0 0 5px 0;">{row[5].upper()}</p>
                            <hr style="border: 0; border-top: 1px solid {border}; margin: 5px 0;">
                            <p style="color: #0f172a; font-size: 13px; margin: 5px 0; min-height: 40px;">{nota}</p>
                            <p style="color: #475569; font-size: 10px; margin: 5px 0 0 0; text-align: right;">Chiuso da: {row[3]} il {row[10]}</p>
                        </div>
                        """
                        st.markdown(html, unsafe_allow_html=True)

        # Apri il dialog se c'è un post-it da gestire
        if 'postit_da_gestire' in st.session_state:
            gestisci_postit(st.session_state.postit_da_gestire)

if __name__ == "__main__":
    main()
