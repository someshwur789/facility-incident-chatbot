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

## Using Supabase instead of Docker
Skip `docker compose`. In Supabase press **Connect**, copy the **Session pooler** string into `DATABASE_URL`,
change `postgresql://` to `postgresql+psycopg://`, add your database password and `?sslmode=require`.
After the first start, run this in the SQL Editor so the tables are not exposed through Supabase's web API:

    alter table public.facility_incidents enable row level security;
    alter table public.facility_incident_history enable row level security;

## Put it online (Streamlit Community Cloud)
Netlify cannot run this app because it needs a running Python server.
1. Push this folder to GitHub.
2. At share.streamlit.io choose **Create app**, select the repository, branch `main`, file `app.py`.
3. Under **Advanced settings** pick Python 3.13 and paste your settings into **Secrets** as `NAME = "value"` lines:
   `DATABASE_URL`, `OPENAI_API_KEY`, `LLM_MODEL`, `APP_PASSWORD`, `EMERGENCY_CONTACT`
   (and `OPENAI_BASE_URL` for Groq). Ollama on your own computer is not reachable from the cloud.

"Real time" here means tickets are saved immediately and the dashboard list refreshes every 10 seconds.
Teams are not sent email or message alerts. A model retrained in the cloud may be lost on restart.

## Choose the LLM (in `.env`)
- **OpenAI:** set `OPENAI_API_KEY`.
- **Open source, free:** install Ollama, run `ollama pull llama3.1`, set `OPENAI_BASE_URL=http://localhost:11434/v1`
  and `LLM_MODEL=llama3.1`. The model must support tool calling.
- **Neither:** the app runs in offline mode (keyword-based conversation, same database and classifier).

## Try in the chat
- Water is leaking heavily from the ceiling in the 3rd floor pantry
- show open critical incidents
- mark INC-1 in progress
- add note to INC-1: plumber assigned

## How it fits together
    Streamlit (app.py) -> agent (core/agent.py) -> LLM tool calls -> core/tools.py -> PostgreSQL (core/db.py)
                                                                          |
                                                             ML classifier + safety rules (core/ml.py)

Tools: `create_incident`, `get_incident`, `search_incidents`, `update_incident`.

## ML model and data
- Models: TF-IDF (words and characters) + logistic regression for category, issue type and priority.
- `data/incidents_train.csv`: 5,445 **synthetic** rows built by `ml/generate_data.py`. These are not real tickets.
- `data/holdout.csv`: 32 separately worded test messages. Category 96.9%, priority 87.5% (model alone),
  about 91% priority with safety rules. Issue type is not scored.
- `data/dev_messages.csv`: 48 earlier messages. The first model scored 77% category / 73% priority on them;
  their errors guided the vocabulary added afterwards, so they are no longer a fair test.
- Both message sets were written by the AI that wrote the training phrases, and 32 is a small sample.
  Expect lower accuracy on your real users until you retrain on real tickets.

### Improving it with real data
1. Staff correct priority or category on the Dashboard, or tick "Classification is correct".
2. Press **Retrain now** on the Model page (or `python ml/train.py --include-db`). The app picks up the new model
   without a restart.
3. To import past tickets: `python ml/train.py --extra-csv my_tickets.csv` (columns `text,category,issue_type,priority`).
   "Retrain now" does not include this file, so repeat the option when retraining from the command line.

## Tests
Use a throwaway database, because the tests erase it:

    docker compose exec postgres createdb -U facility facility_test
    TEST_DATABASE_URL=postgresql+psycopg://facility:facility@localhost:5432/facility_test python -m unittest discover tests

The LLM tests use a scripted stand-in, not a real model.

## Before real use
- Set `APP_PASSWORD`. It is one shared password, not individual accounts or roles: anyone who has it can edit
  any ticket, and the name box is not verified. Without it, anyone who can reach the app can use it.
- Change the database password, and set `EMERGENCY_CONTACT`.
- Safety rules match English phrases and can miss or over-trigger. They do not replace fire or security procedures.
- With OpenAI, chat text and ticket details are sent to OpenAI.
- No notifications are sent to teams; assignment is recorded on the ticket.
- Only load `models/classifier.joblib` files you created or trust.
