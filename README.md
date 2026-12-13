# AI Facility & Incident Management Assistant

Report facility problems in plain language, get them classified and routed, and manage them on a live dashboard.

## Run it
Needs Python 3.11 or newer.

    1. python -m venv .venv
    2. (.venv\Scripts\activate)
    3. pip install -r requirements.txt
    4. copy .env.example to .env and add the missing API Keys
    5. python ml/train.py                 # rebuild the model on your machine
    6. streamlit run app.py
Enter the password as 12345

## How it fits together
    Streamlit (app.py) -> agent (core/agent.py) -> LLM tool calls -> core/tools.py -> PostgreSQL (core/db.py)
                                                                          |
                                                             ML classifier + safety rules (core/ml.py)
                                                             
