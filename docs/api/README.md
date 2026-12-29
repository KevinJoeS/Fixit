# API

A REST API that speaks JSON. Base address:

- without Docker: `http://localhost:8000/api`
- with Docker: `http://localhost:8080/api`

Three ways to explore it:

- **Interactive:** <http://localhost:8000/api/docs>, in development only.
- **Postman:** import [fixit.postman_collection.json](fixit.postman_collection.json) and run it from top to bottom. It adds a throwaway device, runs a check, compares costs, creates a report, triggers a safety stop and deletes the device with everything in it. With Docker, set the variable `baseUrl` first. The photo requests are skipped until you choose a photo in "Upload a photo".
- **OpenAPI:** [openapi.json](openapi.json) describes every field.

The collection also runs in a terminal:

```sh
npx newman run docs/api/fixit.postman_collection.json
```

## Access

There is no sign-in and no token. The API answers everyone who can reach it, but only under the host names in `ALLOWED_HOSTS`, and other websites may not call it from a browser.

## Endpoints

**System**

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/health` | answers when the API and its database work |
| GET | `/capabilities` | which AI features this server has, and the photo limits |

**Profile**

| Method | Path | Purpose |
| --- | --- | --- |
| GET, PUT | `/profile` | read or change the name on reports and the currency |

**Devices**

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/device-categories` | fields, photo views and usage profiles of each category |
| GET, POST | `/devices` | list or add devices |
| GET, PUT, DELETE | `/devices/{id}` | one device |
| POST | `/devices/{id}/usage` | record that it was repaired, is still in use, was replaced or recycled |
| DELETE | `/devices/{id}/usage/latest` | undo the last entry |
| POST | `/safety-alerts/{id}/resolve` | close a safety alert after an inspection, or because it was a mistake |

**Photos**

| Method | Path | Purpose |
| --- | --- | --- |
| GET, POST | `/devices/{id}/images` | list or upload photos (`multipart/form-data`: `files`, one `views` entry per file, optional `session_id`) |
| POST | `/images/{id}/analyze` | look for visible damage |
| POST | `/images/{id}/review` | confirm or reject one finding |
| GET | `/images/{id}/file` | the photo itself |
| DELETE | `/images/{id}` | delete a photo |

**Troubleshooting**

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/diagnosis` | list checks, optionally with `?device_id=` |
| POST | `/diagnosis/start` | start a check from a description |
| GET | `/diagnosis/{id}` | the check with its open question, answers and causes |
| POST | `/diagnosis/{id}/answer` | answer the open question, or change an earlier answer |
| POST | `/diagnosis/{id}/explain` | explain the open question |
| POST | `/diagnosis/{id}/finish` | stop asking and assess what is known |
| GET | `/diagnosis/{id}/results` | causes, next steps, uncertainties, questions for a technician |
| GET | `/diagnosis/{id}/assessment` | the last cost comparison of this check, or `null` |

**Costs, reports and overview**

| Method | Path | Purpose |
| --- | --- | --- |
| POST | `/repair-assessment/preview` | compare repair and replacement without saving |
| POST | `/repair-assessment` | the same, saved |
| GET | `/repair-assessment/{id}` | a saved comparison |
| GET | `/reports` | list reports |
| POST | `/reports/generate` | create a report and its PDF |
| GET | `/reports/{id}` | the report |
| GET | `/reports/{id}/download` | the PDF |
| GET | `/dashboard/summary` | open alerts, recent checks and counts |
| GET | `/dashboard/impact` | e-waste estimates |

## A check, step by step

```mermaid
sequenceDiagram
    participant App
    participant API
    App->>API: POST /diagnosis/start (device_id, description)
    API-->>App: status in_progress, current_question = safety_screen
    loop until current_question is null
        App->>API: POST /diagnosis/{id}/answer (question_key, values)
        API-->>App: next question, causes with evidence
    end
    App->>API: GET /diagnosis/{id}/results
    App->>API: POST /repair-assessment (session_id, costs)
    App->>API: POST /reports/generate (session_id)
    App->>API: GET /reports/{id}/download
```

`status` is `in_progress`, `completed` or `safety_stopped`. After a safety stop, `alerts` says what to do, and `faults` is empty.

Two question keys are special. `safety_screen` accepts several values, or `none` alone. `select_problem` appears when FixIt could not tell which problem was meant, and answering it again corrects the problem.

## Errors

Every error has the same form. `fields` is present only for invalid input:

```json
{
  "code": "invalid_input",
  "message": "Some of the details need correcting.",
  "fields": { "brand": "Field required" }
}
```

| Status | Meaning |
| --- | --- |
| 400 | the host name is not in `ALLOWED_HOSTS` |
| 404 | does not exist |
| 409 | does not fit the current state. `open_safety_alert`: close the device's alert before you start a new check. |
| 413, 415 | the photo is too large, or not a JPG, PNG or WEBP image |
| 422 | invalid input |

## After a change

[openapi.json](openapi.json) and the web app's types are generated from the code. After changing a route or schema, run in `backend`:

```sh
python -m app.cli export-openapi
```

and in `frontend`:

```sh
npm run types
```
