# GreenPlan Backend

API REST di GreenPlan, l'app per scegliere e curare le piante di casa, balcone e giardino.

## Requisiti
Python 3.11+, PostgreSQL.

## Avvio
    python3 -m venv .venv
    source .venv/bin/activate
    pip install -r requirements.txt
    cp .env.example .env   # poi modifica i valori
    uvicorn app.main:app --reload

Controllo: http://localhost:8000/health

## Licenza
MIT