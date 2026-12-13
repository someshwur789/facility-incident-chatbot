# AI Facility & Incident Management Assistant

Report facility problems in plain language, get them classified and routed, and manage them on a live dashboard.

## Run it
Needs Python 3.11 or newer, and Docker (or your own PostgreSQL).

    python -m venv .venv
    source .venv/bin/activate          # Windows: .venv\Scripts\activate
    pip install -r requirements.txt
    cp .env.example .env               # Windows: copy .env.example .env
    docker compose up -d               # PostgreSQL
    python ml/train.py                 # rebuild the model on your machine
    streamlit run app.py               # http://localhost:8501
Enter the password as 12345

## How it fits together
    Streamlit (app.py) -> agent (core/agent.py) -> LLM tool calls -> core/tools.py -> PostgreSQL (core/db.py)
                                                                          |
                                                             ML classifier + safety rules (core/ml.py)
                                                             
