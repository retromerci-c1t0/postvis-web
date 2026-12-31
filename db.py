import streamlit as st
import psycopg2
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

TZ_IT = ZoneInfo("Europe/Rome")

def now_it():
    return datetime.now(TZ_IT).replace(tzinfo=None)

CATEGORIE = [
    "URGENTE (Nota Turno)", "Portierato", "Video Ronda",
    "Inefficienza", "Manutenzione", "PERMANENTE (Consegna)", "Varie"
]

GRUPPO_1 = ["URGENTE (Nota Turno)", "Portierato", "Video Ronda"]
GRUPPO_2 = ["Inefficienza", "Manutenzione"]
GRUPPO_3 = ["PERMANENTE (Consegna)", "Varie"]

def get_conn():
    return psycopg2.connect(st.secrets["DATABASE_URL"].strip())

def check_login(nome, pin):
    conn = get_conn()
    c = conn.cursor()
    c.execute("""SELECT nome, ruolo, COALESCE(pin, '0000') FROM operatori
                 WHERE LOWER(nome) = %s AND UPPER(stato) = 'ATTIVO'""", (nome.strip().lower(),))
    row = c.fetchone()
    conn.close()
    if row and str(row[2]).strip() == str(pin).strip():
        return row[0], row[1].upper()
    return None, None

def cambia_pin_operatore(nome, nuovo_pin):
    conn = get_conn()
    c = conn.cursor()
    c.execute("UPDATE operatori SET pin = %s WHERE LOWER(nome) = %s", (str(nuovo_pin).strip(), nome.strip().lower()))
    conn.commit()
    conn.close()

def genera_nuovo_id(c):
    c.execute("SELECT COALESCE(MAX(id), 0) + 1 FROM (SELECT id FROM postit_attivi UNION ALL SELECT id FROM postit_storico) AS t")
    return c.fetchone()[0]

def registra_cronologia(c, id_postit, azione, dettaglio, operatore):
    ora = now_it().strftime('%d/%m/%Y %H:%M')
    c.execute("INSERT INTO cronologia (id_postit, data_ora, azione, dettaglio, operatore) VALUES (%s, %s, %s, %s, %s)",
              (id_postit, ora, azione.upper(), dettaglio, operatore))

def leggi_cronologia_postit(id_postit):
    conn = get_conn()
    c = conn.cursor()
    c.execute("SELECT data_ora, azione, dettaglio, operatore FROM cronologia WHERE id_postit = %s ORDER BY id ASC", (id_postit,))
    rows = c.fetchall()
    conn.close()
    return rows

def get_insegne_attive():
    conn = get_conn()
    c = conn.cursor()
    c.execute("SELECT DISTINCT insegna FROM anagrafica_pv WHERE UPPER(stato) = 'ATTIVO' ORDER BY insegna ASC")
    res = [r[0] for r in c.fetchall()]
    conn.close()
    return res

def get_negozi_attivi(insegna):
    conn = get_conn()
    c = conn.cursor()
    c.execute("SELECT DISTINCT punto_vendita FROM anagrafica_pv WHERE insegna = %s AND UPPER(stato) = 'ATTIVO' ORDER BY punto_vendita ASC", (insegna,))
    res = [r[0] for r in c.fetchall()]
    conn.close()
    return res

def get_tipologie_guasti_attive():
    conn = get_conn()
    c = conn.cursor()
    c.execute("SELECT tipologia FROM tipologie_guasti WHERE UPPER(stato) = 'ATTIVO' ORDER BY id ASC")
    res = [r[0] for r in c.fetchall()]
    conn.close()
    return res

def get_tutti_postit(tabella):
    if tabella not in ["postit_attivi", "postit_storico"]:
        return []
    conn = get_conn()
    c = conn.cursor()
    if tabella == "postit_attivi":
        c.execute("""SELECT id, stato, operatore_apertura, insegna, punto_vendita, categoria,
                            data_inizio, data_fine, note, COALESCE(sottocategoria, '')
                     FROM postit_attivi ORDER BY id DESC""")
    else:
        c.execute("""SELECT id, stato, operatore_apertura, operatore_chiusura, insegna, punto_vendita, categoria,
                            data_inizio, data_fine, note, data_chiusura, COALESCE(sottocategoria, '')
                     FROM postit_storico ORDER BY id DESC""")
    rows = c.fetchall()
    conn.close()
    return rows

def get_storico_by_pv(insegna, pv):
    conn = get_conn()
    c = conn.cursor()
    c.execute("""SELECT id, categoria, COALESCE(sottocategoria, ''), note, data_chiusura
                 FROM postit_storico
                 WHERE LOWER(insegna) = %s AND LOWER(punto_vendita) = %s
                 ORDER BY id DESC LIMIT 15""", (insegna.strip().lower(), pv.strip().lower()))
    rows = c.fetchall()
    conn.close()
    return rows
def salva_postit(postit_id, insegna, pv, cat, sottocat, d_inizio, d_fine, note, op, motivo_mod=""):
    conn = get_conn()
    c = conn.cursor()
    is_tecnico = cat in GRUPPO_2
    sotto_val = sottocat if is_tecnico else ""
    if postit_id == 0:
        new_id = genera_nuovo_id(c)
        c.execute("""INSERT INTO postit_attivi
                     (id, stato, operatore_apertura, insegna, punto_vendita, categoria, data_inizio, data_fine, note, sottocategoria)
                     VALUES (%s, 'Aperto', %s, %s, %s, %s, %s, %s, %s, %s)""",
                  (new_id, op, insegna, pv, cat, d_inizio, d_fine, note, sotto_val))
        pref = f"[{sotto_val}] " if sotto_val else ""
        registra_cronologia(c, new_id, "APERTURA", pref + note, op)
    else:
        new_id = postit_id
        c.execute("""UPDATE postit_attivi SET insegna=%s, punto_vendita=%s, categoria=%s,
                     data_inizio=%s, data_fine=%s, note=%s, sottocategoria=%s WHERE id=%s""",
                  (insegna, pv, cat, d_inizio, d_fine, note, sotto_val, postit_id))
        mot = motivo_mod.strip() or "Aggiornamento nota"
        registra_cronologia(c, postit_id, "MODIFICA", f"{mot} -> {note}", op)
    conn.commit()
    conn.close()
    return new_id

def proroga_postit(postit_id, nuova_scad_str, motivo, op):
    conn = get_conn()
    c = conn.cursor()
    c.execute("UPDATE postit_attivi SET data_fine = %s WHERE id = %s", (nuova_scad_str, postit_id))
    mot = motivo.strip() or "Proroga scadenza"
    registra_cronologia(c, postit_id, "PROROGA", f"{mot} -> Nuova scadenza: {nuova_scad_str}", op)
    conn.commit()
    conn.close()
    return nuova_scad_str

def archivia_postit(postit_id, op):
    conn = get_conn()
    c = conn.cursor()
    c.execute("SELECT * FROM postit_attivi WHERE id = %s", (postit_id,))
    row = c.fetchone()
    esito = False
    if row:
        ora = now_it().strftime('%d/%m/%Y %H:%M')
        sotto = row[9] if len(row) > 9 else ""
        c.execute("""INSERT INTO postit_storico
                     (id, stato, operatore_apertura, operatore_chiusura, insegna, punto_vendita,
                      categoria, data_inizio, data_fine, note, data_chiusura, sottocategoria)
                     VALUES (%s, 'Chiuso', %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)""",
                  (row[0], row[2], op, row[3], row[4], row[5], row[6], row[7], row[8], ora, sotto))
        registra_cronologia(c, postit_id, "CHIUSURA", "Evento risolto e archiviato.", op)
        c.execute("DELETE FROM postit_attivi WHERE id = %s", (postit_id,))
        esito = True
    conn.commit()
    conn.close()
    return esito

def riapri_da_storico(id_vecchio, op):
    conn = get_conn()
    c = conn.cursor()
    c.execute("SELECT * FROM postit_storico WHERE id = %s", (id_vecchio,))
    row = c.fetchone()
    nuovo_id = 0
    if row:
        nuovo_id = genera_nuovo_id(c)
        cat = row[6]
        d_in = now_it().strftime('%d/%m/%Y %H:%M')
        if cat == "PERMANENTE (Consegna)":
            d_fine = "PERMANENTE"
        elif cat in GRUPPO_2:
            d_fine = "SENZA SCADENZA"
        else:
            d_fine = (now_it() + timedelta(days=1)).strftime('%d/%m/%Y %H:%M')
        sotto = row[11] if len(row) > 11 else ""
        c.execute("""INSERT INTO postit_attivi
                     (id, stato, operatore_apertura, insegna, punto_vendita, categoria, data_inizio, data_fine, note, sottocategoria)
                     VALUES (%s, 'Aperto', %s, %s, %s, %s, %s, %s, %s, %s)""",
                  (nuovo_id, op, row[4], row[5], cat, d_in, d_fine, row[9], sotto))
        registra_cronologia(c, nuovo_id, "APERTURA", f"[RIAPERTO DA STORICO #{id_vecchio}] {row[9]}", op)
    conn.commit()
    conn.close()
    return nuovo_id

def genera_verbale_fine_turno(op_nome, dt_inizio):
    conn = get_conn()
    c = conn.cursor()
    c.execute("SELECT data_ora, azione, operatore FROM cronologia WHERE LOWER(operatore) = %s", (op_nome.lower(),))
    cnt_ap = cnt_mod = cnt_ch = 0
    for d_ora, az, _ in c.fetchall():
        try:
            if datetime.strptime(d_ora, '%d/%m/%Y %H:%M') >= dt_inizio.replace(second=0, microsecond=0):
                if az == "APERTURA": cnt_ap += 1
                elif az in ("MODIFICA", "PROROGA"): cnt_mod += 1
                elif az == "CHIUSURA": cnt_ch += 1
        except ValueError:
            pass
    c.execute("SELECT id, insegna, punto_vendita, categoria, data_fine, note FROM postit_attivi WHERE stato = 'Aperto' ORDER BY id DESC")
    attivi = c.fetchall()
    scaduti_txt, attivi_txt, cnt_scad = [], [], 0
    for pid, ins, pv, cat, df, nota in attivi:
        is_scad = False
        senza_scad = (cat == "PERMANENTE (Consegna)" or cat in GRUPPO_2 or str(df).upper() in ("PERMANENTE", "SENZA SCADENZA"))
        if not senza_scad:
            try:
                if datetime.strptime(str(df), '%d/%m/%Y %H:%M') < now_it(): is_scad = True
            except ValueError:
                pass
        riga = f"  • [{df}] #{pid} {ins.upper()} - {pv.upper()} ({cat}): {nota}"
        if is_scad:
            cnt_scad += 1
            scaduti_txt.append(riga.replace("•", "! SCADUTO"))
        else:
            attivi_txt.append(riga)
    ora_fine = now_it()
    testo = (f"================================================================\n"
             f"VERBALE CONSEGNA TURNO — OPERATORE: {op_nome.upper()}\n"
             f"Periodo: {dt_inizio.strftime('%d/%m/%Y %H:%M')} -> {ora_fine.strftime('%d/%m/%Y %H:%M')}\n"
             f"================================================================\n\n"
             f"1. ATTIVITÀ SVOLTE: Aperti {cnt_ap} | Modificati/Pror. {cnt_mod} | Chiusi {cnt_ch}\n"
             f"2. CONSEGNE IN BACHECA ({len(attivi)} totali, {cnt_scad} scaduti):\n\n"
             + (">>> SCADUTI DA VERIFICARE SUBITO:\n" + "\n".join(scaduti_txt) + "\n\n" if scaduti_txt else "")
             + (">>> SERVIZI IN CORSO / PERMANENTI:\n" + "\n".join(attivi_txt) if attivi_txt else "  Nessuno."))
    c.execute("""INSERT INTO verbali_turno (operatore, inizio_turno, fine_turno, aperti, modificati, chiusi, attivi_lasciati, scaduti_lasciati, dettaglio_consegna)
                 VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)""",
              (op_nome, dt_inizio.strftime('%d/%m/%Y %H:%M'), ora_fine.strftime('%d/%m/%Y %H:%M'), cnt_ap, cnt_mod, cnt_ch, len(attivi), cnt_scad, testo))
    conn.commit()
    conn.close()
    return testo
