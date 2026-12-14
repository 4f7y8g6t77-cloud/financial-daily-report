---
name: world-news-dashboard
description: Use when Ettore scrive "MONDO", chiede la dashboard o il briefing delle notizie internazionali più importanti della giornata (tutto il mondo, non solo finanza) in PDF, o quando lo scheduled task mattutino chiede di generarla e inviarla via email.
---

# World News Dashboard

PDF A4 (`world_news_dashboard_{YYYY-MM-DD}.pdf`) con le notizie internazionali più importanti delle ultime 24 ore, su tutto il mondo e su tutti i temi, leggibile in 5 minuti. Il PDF lo genera `scripts/build_pdf.py` da un JSON: il lavoro dell'agente è **ricerca, verifica e selezione**, non l'impaginazione.

Diverso da `financial-news-digest` (mercati) e `financial-daily-report` (dati di mercato): qui la finanza è una sola sezione breve.

## 1. Finestra temporale

- Ora di riferimento: `TZ=Europe/Rome date`. Finestra = **24 ore** fino all'ora di esecuzione (es. 13/12 06:40 – 14/12 06:40 CET). Nessuna eccezione nel weekend.
- Ogni notizia ha `event_date` **dentro la finestra**. Un evento più vecchio entra solo se nella finestra c'è uno **sviluppo nuovo**, e la notizia racconta lo sviluppo.
- La ricerca web mescola anni diversi (risultati di dicembre 2025 per query di dicembre 2026). Prima di usare un risultato, verifica **anno e giorno** nel testo o nell'URL. Data non verificabile → scarta.

## 2. Ricerca (circa 16-22 ricerche)

Fai le ricerche in parallelo. Ogni query porta la data esplicita in inglese, che è dove la ricerca rende di più: `"<tema> December 13 2026"`, `"<paese> news December 14 2026"`.

**Copertura obbligatoria**: almeno una ricerca per ciascuna riga.

| Asse | Voci |
|---|---|
| Regioni | USA · Europa/UE · Russia-Ucraina · Medio Oriente · Cina e Asia orientale · India e Asia meridionale · Africa · America Latina |
| Temi | Conflitti e sicurezza · Diplomazia ed elezioni · Economia (banche centrali, commercio) · Tecnologia e AI · Scienza e salute · Clima, energia e disastri · Società (diritti, migrazioni, cultura, sport solo se di portata globale) |

Per la conferma usa `allowed_domains` sulle agenzie: `reuters.com`, `apnews.com`, `france24.com` (AFP), `bbc.com`, `ft.com`, `ansa.it`. Bigdata.com (se disponibile) va bene per trovare notizie; il dato decisivo va ricondotto all'agenzia o all'atto ufficiale.

## 3. Fonti e stato di ogni notizia

**Contare le fonti indipendenti**: una fonte = una redazione che ha raccolto la notizia. Lo stesso pezzo AP o Reuters ripreso da dieci siti locali conta **1** (la sigla AP/Reuters nel pezzo ripreso lo rivela). Nel campo `sources` scrivi la redazione originaria (`Reuters`, `AP`, `AFP`, `BBC`), non il sito che l'ha ripresa.

| Stato | Quando |
|---|---|
| `FATTO` | ≥2 redazioni indipendenti tra agenzie e stampa T1 (Reuters, AP, AFP, BBC, FT, NYT, Economist, ANSA, Sole 24 Ore), oppure un atto ufficiale (comunicato, risoluzione, decisione di banca centrale) |
| `CLAIM` | Una sola redazione, oppure l'evento è affermato solo da una parte in causa (governo, esercito, IRGC, Cremlino, Hamas…), anche se molti lo riportano |
| `NARRATIVA` | Interpretazione, previsione o lettura di analisti |

- Media di Stato di parte (Tasnim, RT, Sputnik, CGTN, Press TV) come unica fonte → `CLAIM`, citandoli per nome.
- Testate secondarie (Anadolu, TRT, siti locali) servono a trovare la notizia; per `FATTO` serve la conferma di agenzia.
- Cifre discordanti tra fonti (morti, voti, importi): riporta entrambe nel `summary` («11 morti per AP, 13 per Reuters»), senza medie.
- Cariche e nomi: verifica la carica attuale prima di scriverla; se non verificabile, ometti la carica.

## 4. Selezione

- **Top 3**: le tre notizie con la maggiore portata globale nella finestra; almeno una deve essere `FATTO`.
- **Sezioni**: le 7 sezioni dei temi nell'ordine della tabella, **2-4 notizie ciascuna**, totale 15-22 notizie (Top 3 inclusa). Se un tema non ha niente di rilevante, mettici 1 notizia e dichiaralo nelle `notes`; non riempire con notizie fuori finestra.
- **Bilanciamento**: almeno 5 regioni su 8 rappresentate. Se Africa, Asia meridionale o America Latina mancano, fai una ricerca mirata prima di arrenderti e annotalo nelle `notes`.
- `impact` solo quando c'è un nesso concreto (energia, tassi, catene di fornitura, rischio per l'Italia/UE); altrimenti omettilo.
- `summary`: 2-3 frasi, chi/cosa/dove/perché conta. Niente aggettivi valutativi.

## 5. JSON e PDF

Scrivi il JSON in un file, poi:

```bash
python3 .claude/skills/world-news-dashboard/scripts/build_pdf.py dashboard.json world_news_dashboard_2026-12-14.pdf
```

Lo script **rifiuta** il JSON se manca un campo, se lo stato non è valido o se un `FATTO` ha meno di 2 fonti: correggi i dati, non lo script. Usa Liberation Sans (caratteri est-europei come ć, č, ł).

```json
{
  "date": "2026-12-14",
  "date_label": "Lunedì 14 dicembre 2026",
  "window": "13/12 06:40 – 14/12 06:40 CET",
  "generated_at": "14/12 06:58 CET",
  "bluf": ["3 righe: i fatti che contano oggi, una frase ciascuno"],
  "top": [
    {"title": "...", "summary": "...", "status": "FATTO", "event_date": "13/12",
     "region": "Medio Oriente", "sources": ["Reuters", "AP"], "impact": "facoltativo"}
  ],
  "sections": [
    {"name": "Conflitti e sicurezza", "stories": [ /* stessi campi */ ]}
  ],
  "watch": [{"when": "14/12 15:00", "what": "Evento atteso nelle prossime 24-48 ore"}],
  "notes": ["Limiti della copertura, fonti discordanti, temi senza notizie"]
}
```

Dopo la build: `pdfinfo` (attese 2-3 pagine) e `pdftoppm -r 70 -png` della pagina 1 per guardarla. Oltre 3 pagine → taglia le notizie meno importanti, non accorciare i `summary` a una riga.

## 6. Consegna

- **Su richiesta in chat**: invia il PDF all'utente (SendUserFile) e rispondi con i 3 punti BLUF.
- **Scheduled task** (sessione senza utente): invia il PDF con `mcp__Gmail__send_message` all'indirizzo indicato nel prompt del task, oggetto `World News Dashboard – {date_label}`, i 3 punti BLUF nel corpo, allegato con `content` = `sha256:<hash>:<percorso assoluto>` (hash da `sha256sum`), `mimeType` `application/pdf`. Se l'invio fallisce, riprova una volta e poi chiudi riportando l'errore. Non committare il PDF.

## Errori comuni

| Errore | Correzione |
|---|---|
| Notizie di 3-5 giorni prima spacciate per oggi | Finestra 24 ore, `event_date` verificato su ogni notizia |
| Risultati del 2025 presi per il 2026 | Controlla l'anno nel testo o nell'URL prima di usarli |
| Dieci siti che riprendono AP contati come dieci conferme | Conta le redazioni originarie |
| Solo geopolitica e banche centrali | Sezioni Tecnologia, Scienza, Clima e Società sempre presenti |
| Africa, Asia e America Latina assenti | Ricerca mirata per regione, buco dichiarato nelle `notes` |
| Scala di conferma inventata (alta/media/bassa) | Solo `FATTO` / `CLAIM` / `NARRATIVA` |
| Dichiarazione di una parte in causa trattata come fatto | `CLAIM`, citando chi lo afferma |
| Script PDF riscritto da zero | Usa `scripts/build_pdf.py` |
