# GreenPlan Backend

API REST di **GreenPlan**, l'app per scegliere e curare le piante di casa, balcone e giardino, pensata per chi ha il «pollice nero». Ogni pianta ha un nome proprio, un promemoria di irrigazione scelto dall'utente, un diario e una mascotte, **Florì**, che ricorda quando annaffiare.

Il backend calcola la **compatibilità** tra uno spazio (interno, balcone, terrazzo, giardino) e una pianta, con regole trasparenti e senza AI. Il frontend è nel repository `greenplan-frontend`.

## Stack
Python 3.11+, FastAPI, SQLAlchemy 2, Alembic, PostgreSQL, Pydantic, JWT (PyJWT), Argon2, pytest.

## Requisiti
- Python 3.11 o superiore
- PostgreSQL (in WSL Ubuntu: `sudo apt install postgresql`)
- Git

## Installazione

```bash
git clone https://github.com/GessicaCalcagno/greenplan-backend.git
cd greenplan-backend

python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Se `venv` non funziona: `sudo apt install python3-full python3-venv`.

### Database

```bash
sudo service postgresql start
sudo -u postgres psql
```

Dentro `psql`:

```sql
CREATE USER greenplan WITH PASSWORD 'scegli-una-password';
CREATE DATABASE greenplan OWNER greenplan;
CREATE DATABASE greenplan_test OWNER greenplan;
\q
```

`greenplan_test` serve ai test automatici, che non toccano i dati veri.

### Variabili d'ambiente

```bash
cp .env.example .env
```

Poi modifica `.env`:

| Variabile | Significato |
|---|---|
| `DATABASE_URL` | per esempio `postgresql+psycopg://greenplan:PASSWORD@localhost:5432/greenplan` |
| `SECRET_KEY` | stringa lunga e casuale per firmare i token (generala con `python3 -c "import secrets; print(secrets.token_hex(32))"`) |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | durata del token, 60 |
| `ALLOWED_ORIGINS` | origini CORS del frontend, separate da virgola (default `http://localhost:3000`) |

Il file `.env` non va mai caricato su Git.

### Tabelle e dati di partenza

```bash
alembic upgrade head
python -m scripts.seed_plants
```

Il secondo comando carica il catalogo di 50 specie. Si può rilanciare senza creare doppioni.

## Avvio

Ogni terminale nuovo deve prima attivare l'ambiente virtuale (il prompt mostra `(.venv)`):

```bash
cd greenplan-backend
source .venv/bin/activate
uvicorn app.main:app --reload
```

- API: http://localhost:8000
- Documentazione interattiva: http://localhost:8000/docs
- Controllo: http://localhost:8000/health

In `/docs` clicca **Authorize** e incolla l'`access_token` ottenuto da `POST /auth/login` (solo la stringa, senza `Bearer`). Il token dura 60 minuti.

Dopo un riavvio del computer, prima di tutto: `sudo service postgresql start`.

## Test

```bash
source .venv/bin/activate
pytest -v
```

I test usano il database `greenplan_test` e lo ricreano a ogni prova.

## Comandi utili

| Comando | A cosa serve |
|---|---|
| `source .venv/bin/activate` | attiva l'ambiente virtuale |
| `uvicorn app.main:app --reload` | avvia il server |
| `pytest -v` | lancia i test |
| `alembic upgrade head` | crea o aggiorna le tabelle |
| `alembic revision --autogenerate -m "messaggio"` | genera una nuova migrazione dopo aver cambiato i modelli |
| `alembic downgrade -1` | annulla l'ultima migrazione |
| `python -m scripts.seed_plants` | carica o aggiorna le specie da `app/data/plants_seed.json` |
| `pip freeze > requirements.txt` | aggiorna l'elenco delle librerie |
| `sudo service postgresql start` | avvia PostgreSQL in WSL |
| `alembic upgrade head && alembic check` | Controlla che non manchino migrazioni (da lanciare dopo ogni modifica ai modelli)|

## Struttura

```
app/
  core/       configurazione, sicurezza (password, JWT), dipendenze
  db/         connessione e base dei modelli
  models/     tabelle (SQLAlchemy)
  schemas/    formati di richiesta e risposta (Pydantic)
  routers/    un router per risorsa
  services/   logica: compatibilità, promemoria, Florì
  data/       plants_seed.json (catalogo piante)
alembic/      migrazioni
scripts/      seed_plants.py
tests/        test automatici
```

## Endpoint principali

Tutti richiedono il token JWT, tranne `register`, `login` e `health`. Una risorsa di un altro utente risponde `404`.

| Metodo e percorso | Cosa fa |
|---|---|
| `GET /health` | controllo del server e del database |
| `POST /auth/register`, `POST /auth/login` | iscrizione e accesso |
| `GET /auth/me`, `PATCH /auth/me` | utente corrente; `onboarding_completed` |
| `GET, POST /projects` | elenco e creazione dei progetti (questionario) |
| `GET, PATCH, DELETE /projects/{id}` | dettaglio, modifica, eliminazione |
| `GET /plants` | catalogo (`query`, `archetype`, `limit`, `project_id` per la compatibilità) |
| `GET /plants/{id}` | scheda pianta |
| `GET /projects/{id}/compatibility/{plant_id}` | compatibilità progetto e pianta |
| `GET, POST /projects/{id}/plants` | piante del progetto (ognuna con il suo nome) |
| `PATCH, DELETE /projects/{id}/plants/{project_plant_id}` | nome, stato, note, intervallo di irrigazione |
| `GET, POST /projects/{id}/plants/{project_plant_id}/care-events` | diario; «Annaffiata oggi» |
| `DELETE /care-events/{id}` | elimina un intervento dal diario |
| `GET, POST /reminders`, `PATCH, DELETE /reminders/{id}` | promemoria |
| `GET /buddy/message` | umore e messaggio di Florì |

## Come funziona la compatibilità

Una funzione pura (`app/services/compatibility.py`) confronta progetto e pianta:

1. **Tipo di spazio**: pianta da interno o da esterno (bloccante).
2. **Luce**: livelli ombra, mezz'ombra, sole; spazio coperto = un livello in meno.
3. **Vento** (solo esterni).
4. **Gelo** (solo esterni): temperatura minima della pianta contro la temperatura di riferimento della zona climatica.
5. **Copertura** (solo esterni): note.
6. **Animali**: avviso separato, solo se l'utente ha animali.

Il livello è `high`, `partial` o `low`. Ogni risposta riporta i motivi e il messaggio «Indicazione basata sui dati disponibili, non una garanzia.».

Le **6 zone climatiche** sono alpina, padana, appenninica, adriatica, ligure-tirrenica, mediterranea. Le temperature di riferimento sono **stime indicative da validare**.

## Nota sui dati delle piante

Il catalogo contiene 50 specie. Per 15 di esse (quelle della demo) luce, temperatura minima e tossicità per cani e gatti vengono da fonti pubbliche: [ASPCA](https://www.aspca.org/pet-care/aspca-poison-control/toxic-and-non-toxic-plants) per la tossicità e [RHS](https://www.rhs.org.uk/plants) per luce e rusticità (la temperatura minima è il limite inferiore della classe di rusticità RHS). Il fabbisogno d'acqua e la tolleranza al vento sono stime. Per le altre 35 specie tutti i valori sono stime. Tutte le voci restano con `verified = false` finché non vengono controllate a mano. Dove un dato manca, la regola viene saltata e la risposta lo segnala (`missing_data`). L'irrigazione è solo una guida indicativa: l'intervallo lo sceglie sempre l'utente.

## Fuori dal MVP

Foto delle piante, email di promemoria, notifiche push, planimetria, geolocalizzazione, Perenual, interfaccia in inglese, agente AI per Florì.

