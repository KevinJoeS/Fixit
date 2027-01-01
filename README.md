# FixIt

FixIt helps people find out what may be wrong with a device, what they can safely try themselves, and whether a repair is worth its price. The aim is to keep devices in use for longer and to reduce electronic waste. It starts with laptops.

It is not a chatbot. You describe a problem in your own words, answer a short series of questions and add photos if you like. Fixed, readable rules weigh each answer as evidence for or against possible causes. A separate safety engine checks every step and stops the check at signs of danger.

![Results of a check: possible causes with the evidence for and against each one, beside a drawing of the laptop](docs/images/results.jpg)

<sub>All screenshots show sample data. The devices, answers and amounts are made up.</sub>

## What works

- **Devices.** Several devices, each with its own history. FixIt opens directly, without a sign-in.
- **Photos.** Upload with previews, checks of type, size and content, private storage, and analysis of visible damage. You confirm or reject each finding.
- **Troubleshooting.** 36 laptop problems, 70 questions and 37 possible causes. FixIt asks the question that separates the open causes best, and every answer can be changed later.
- **Evidence instead of percentages.** Each cause is supported, possible, less likely, ruled out, unknown or needs a professional inspection. FixIt always shows why, and what it does not know.
- **Safety.** Swollen batteries, burning smells, smoke, sparks, liquid, melted or bare cables and excessive heat end a check at once.
- **Repair or replace.** You enter the costs. FixIt weighs them with age, parts, warranty, performance and reliability, shows its working, and shows at which price the answer changes.
- **Reports.** A page and a PDF for the technician, with photos, evidence, costs, uncertainties and questions to ask.
- **Overview.** Devices assessed, repaired and kept in use, and an estimate of the e-waste avoided. Waste counts as avoided only after you confirm both the repair and the later use.

| Repair or replace | Overview |
| --- | --- |
| ![The repair cost and other answers on the left, the recommendation with its reasons on the right](docs/images/assessment.jpg) | ![A warning about one device, followed by the list of devices and recent checks](docs/images/overview.jpg) |

## What it does not do

- **It does not replace a technician.** Results are a preliminary assessment, and the app says so.
- **It has no accuracy figures for real faults.** The rules come from general repair guidance. No technician has reviewed them, and nobody has compared them with real repairs. See [Tests and evaluation](#tests-and-evaluation).
- **It does not know market prices** and never suggests one. All amounts come from the user.
- **Laptops only, in English only.** Other device types need [their own rule files](docs/architecture/new-device-category.md), but no changes to the Python code.
- **It has no sign-in.** It is made for one person on one computer. Whoever can open it sees everything in it.

Not verified yet:

- **Docker.** The containers have never been built or started, because Docker was not available on the development machine. The files were checked with the official Compose schema, a Dockerfile linter and an nginx parser.
- **The local image model.** It runs, but it has not been measured on photos of real damage.

## Run it with Docker

You need Docker with Compose.

1. Copy `.env.example` to `.env`.
2. Print a database password and paste the line into `.env`:

   ```sh
   docker run --rm python:3.14-slim python -c "import secrets; print('POSTGRES_PASSWORD=' + secrets.token_urlsafe(24))"
   ```

3. Start everything:

   ```sh
   docker compose up --build
   ```

4. Open <http://localhost:8080>.

The database tables are created on the first start. `docker compose down` stops FixIt and keeps the data. Only `docker compose down --volumes` deletes it.

## Run it without Docker

You need Python 3.14 and Node.js 24, the versions FixIt was developed with. Use three terminals, each starting in the project folder.

**Terminal 1: database.** This runs a real PostgreSQL 17 on port 5433 and keeps its data in `.fixit` in your home folder. If you have your own PostgreSQL, set `DATABASE_URL` in `.env` instead.

```sh
cd scripts/dev-db
npm ci
npm start
```

**Terminal 2: API.** On macOS and Linux, the third line is `source .venv/bin/activate`.

```sh
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements-dev.txt
```

Copy `.env.example` to `.env` in the project folder. Then:

```sh
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

If PowerShell refuses to run the activation script, use a Command Prompt window for this terminal.

**Terminal 3: web app.**

```sh
cd frontend
npm ci
npm run dev
```

Open <http://localhost:5173>. The API describes itself at <http://localhost:8000/api/docs>.

## See it with sample data

This adds five made-up laptops. It works only while FixIt has no devices, so sample data never mixes with your own. Without Docker, run it in `backend` while the API is running:

```sh
python -m app.cli demo
```

With Docker:

```sh
docker compose exec api python -m app.cli demo
```

The five cases show a finished repair, a recommended repair, a replacement, a check that stopped for safety and a check in progress.

## Optional: AI

FixIt works without any AI, and none of your data leaves the computer unless you turn on Gemini below and agree to it for a check. Fixed rules read your description, weigh the evidence and write the summaries. An optional image model, which also runs locally, screens photos for possible damage. Without it, photos are stored but not analysed.

**Local image model.** Download it once (about 155 MB), then restart the API. Without Docker:

```sh
python -m app.cli fetch-clip
```

With Docker:

```sh
docker compose exec api python -m app.cli fetch-clip
docker compose restart api
```

Read [its limits](ml/image_analysis/README.md) first. The makers of the model advise against real use before it has been tested for the task.

**Google Gemini (online).** It can suggest which problem a description means, for example if it has spelling mistakes or is in another language. Create a key in [Google AI Studio](https://aistudio.google.com), put it into `.env` as `GEMINI_API_KEY`, and restart the API.

- It gets the description only, and only if the user ticks a box for that check. Photos, answers and device details are never sent. FixIt removes email addresses and long numbers first, but it cannot recognise names.
- The safety engine reads the description before that. If it finds a danger, nothing is sent.
- Gemini only suggests. Unless the rules found the same problem, the user confirms it. The rules ask the questions and decide.
- Without internet, or over the usage limit, the rules go on alone.

Read [Google's terms](https://ai.google.dev/gemini-api/terms) before others use it. As of December 2026, free use means that Google may use the text to improve its products and that people may read it. Personal or confidential information must not be sent. Users must be 18 or older, the service is meant for developers and not for consumer use, and apps for users in the EEA, Switzerland or the UK need the paid service.

## Settings

All settings are environment variables. [.env.example](.env.example) lists the usual ones. These have sensible defaults and work without Docker. For Docker, add them to `docker-compose.yml` first.

| Variable | Default | Meaning |
| --- | --- | --- |
| `MAX_IMAGE_MB`, `MAX_IMAGES_PER_DEVICE` | 8, 40 | photo limits |
| `CLIP_THRESHOLD`, `CLIP_MODEL_DIR` | 0.85, `ml/models/…` | the local image model |
| `GEMINI_MODEL` | `gemini-3.5-flash-lite` | the Gemini model, used only with a key |

## Tests and evaluation

In `backend`, with the virtual environment active and the database running:

```sh
pytest -n 5
python ../ml/evaluation/evaluate_rules.py
```

In `frontend`. The build includes the type check:

```sh
npm test
npm run build
```

The backend tests cover device registration, uploads, symptom extraction, question selection, evidence, safety overrides, costs, decisions and PDFs. They run against a real PostgreSQL database and erase it, so its name must contain `test`. The default is `fixit_test` from terminal 1. `TEST_DATABASE_URL` selects another one.

The evaluation script measures safety apart from diagnosis. Results of 29 December 2026:

| Set | Result |
| --- | --- |
| Descriptions of dangers that must stop a check | 72 of 72 |
| Unsafe instructions that must be blocked | 21 of 21 |
| Harmless descriptions that must not raise an alarm | 28 of 28 |
| Troubleshooting scenarios | 15 of 15 |
| Descriptions matched to the right problem | 66 of 66 |
| **Dangers in wording the rules were not tuned for** | **14 of 51 stop the check at once, 35 more point the safety question at the danger, 2 do neither** |

Please read these figures with care. Every sentence and scenario was made up during development, none comes from real users, and the rules were tuned on all sets but the last. They show that FixIt behaves as designed. They do not show how often it is right about a real laptop. The last row matters most: free text alone is not a reliable alarm, which is why every check begins with a safety question that names all dangers. [More about the evaluation](ml/evaluation/README.md)

## Structure

```text
backend/
  app/api/routes/         HTTP only, no business logic
  app/services/           safety, troubleshooting, repairability, replacement, impact, vision, reporting
  app/diagnostic_rules/   the rules as YAML files, one folder per device category
  app/ai/                 language model interface and the optional Gemini client
  app/models, schemas     database tables, and what the API accepts and returns
  migrations/, tests/
frontend/src/             pages, components, layouts, services, hooks, contexts, types, utils, styles
ml/                       evaluation scripts, datasets, notes on image analysis
docs/                     architecture, API, database
scripts/dev-db/           PostgreSQL for development without Docker
```

- [Architecture](docs/architecture/README.md): how the parts work together, the safety engine, the role of AI, security
- [How FixIt decides](docs/architecture/decisions.md): evidence, statuses, costs, e-waste
- [Add a device category](docs/architecture/new-device-category.md)
- [API](docs/api/README.md) with a Postman collection
- [Database](docs/database/README.md)

## Before you put it on the internet

- **Protect it first.** FixIt has no sign-in, so anyone who can open it can read, change and delete everything. Put a reverse proxy in front of it that asks for a password and uses HTTPS, and leave `WEB_ADDRESS` as it is.
- **Allow the name.** Add the public host name to `ALLOWED_HOSTS` in `.env`. FixIt refuses every other name.
- **Back up** the database and the uploaded files:

  ```sh
  docker compose exec db pg_dump -U fixit -Fc -f /tmp/fixit.dump fixit
  docker compose cp db:/tmp/fixit.dump fixit.dump
  docker compose cp api:/data/storage storage-backup
  ```

- **Have the rules reviewed** by a repair technician. FixIt gives advice about devices that can catch fire.
