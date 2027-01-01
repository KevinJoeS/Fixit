# Architecture

FixIt has three parts: a web app, an API and a PostgreSQL database. Uploaded photos and finished PDFs lie in a private folder that only the API can reach.

```mermaid
flowchart LR
    browser["Web app<br/>React, TypeScript"] -->|"/api"| nginx["nginx<br/>serves the app, passes on /api"]
    nginx --> routes
    subgraph api["API (FastAPI)"]
        routes["Routes<br/>HTTP only"] --> services["Services"]
        services --> safety["Safety engine"]
        services --> diagnosis["Diagnostic engine"]
        services --> cost["Repairability and<br/>replacement engines"]
        services --> models["Image model<br/>optional, local"]
        rules[("Rule files<br/>YAML")] --> safety
        rules --> diagnosis
    end
    services --> db[("PostgreSQL")]
    services --> files[("Private files")]
```

In development, Vite's proxy takes the place of nginx.

## Rules of the code

- **Routes hold no business logic.** They check the input, call one service and return its result.
- **Engines are plain functions of their input.** The diagnostic, repairability, replacement and impact engines know nothing about HTTP, the database or AI. The same input always gives the same result, so they are easy to test.
- **Device knowledge lives in the rule files.** Python code does not name laptop parts. [A test](../../backend/tests/test_modularity.py) adds a printer with nothing but rule files.
- **AI is optional and replaceable.** Services see two small interfaces, `LanguageModel` and `VisionProvider`. Without a provider they use the rules, or say that a photo was not analysed. FixIt includes a local image model and an optional client for Google Gemini, which is off without a key.

| Folder in `backend/app` | Purpose |
| --- | --- |
| `api/routes` | endpoints |
| `services/safety` | detects danger, stops checks, blocks unsafe text |
| `services/troubleshooting` | reads descriptions, picks questions, weighs evidence, writes summaries |
| `services/repairability` | decides whether the evidence allows a repair recommendation at all |
| `services/replacement` | weighs repair against replacement |
| `services/impact` | e-waste estimates |
| `services/vision` | prepares photos and finds visible damage |
| `services/reporting` | report contents and PDF |
| `diagnostic_rules` | rule files and their validation |
| `ai` | the interface for a language model, and the Gemini client |

## How a check runs

1. **The description comes in.** The safety engine reads it first. A clear sign of danger stops the check here, whatever else the text says.
2. **FixIt recognises the problem** and any answers the text already gives. If it is unsure, it asks. The user can correct the problem and every answer later.
3. **The safety question** is always the first question. It lists every danger. If the text or a photo brushed against one, that danger comes first.
4. **Questions follow** while they can still change the result. Each answer goes through the safety engine, then the evidence is weighed again.
5. **The results** show each cause with its status and evidence, safe next steps, questions for a technician and what remains unknown.
6. **Repair or replace** weighs the costs the user enters.
7. **A report** freezes all of this in one record and one PDF. Later changes never alter an old report.

[How FixIt decides](decisions.md) describes steps 4 to 6 in detail.

## Safety engine

The safety engine reads only [its own rule file](../../backend/app/diagnostic_rules/common/safety.yaml). It never asks the diagnostic engine or a model, so neither can overrule it. It acts in five places:

| Where | What it does |
| --- | --- |
| Description and messages | Clear signs of danger stop the check. Words that only brush against a danger point the safety question at it. |
| Answers | Answers such as "too hot to keep a hand on" stop the check. |
| Photos | Damage that is clearly visible, or that the user confirms, stops the check. Possible damage shows a warning and asks the user to look. |
| Before any recommendation | While a critical alert is open, only its safety steps are shown. Otherwise, steps that touch the inside of the device are removed. |
| Generated text | Unsafe instructions, probabilities and claims about things that cannot be observed are withheld. The rules' own text takes their place. |

More safeguards:

- The API refuses to start if any instruction in the rule files breaks the safety rules.
- An open critical alert belongs to the device, not to one check. It covers all checks, results and reports of that device until the user closes it. No new check can start before that.
- A stopped check shows no causes. It can only be replaced by a new check.

The engine works with word patterns, and [the evaluation](../../ml/evaluation/README.md) shows what they miss. The safety question exists because of that.

## What AI may do

**Google Gemini** is online, so it may do one thing only: suggest up to three known problems for a description, if the user agreed for that check. Unknown keys are dropped. The rules read the same text. If both name the same problem, the check goes on. Otherwise the user chooses. [gemini.py](../../backend/app/ai/gemini.py) sends text only and never logs the key or the text.

A model that runs on this computer could do more. None is included. If you add one behind the `LanguageModel` interface, in [llm.py](../../backend/app/ai/llm.py), these limits already apply to it.

| Task | Rules without a model | With a local language model | How the output is checked |
| --- | --- | --- | --- |
| Read a description | word patterns | picks from the known problems and answers | Unknown keys are dropped. A symptom or answer counts only with a quote that appears word for word in the description. |
| Summarise results | fixed sentences | rewrites the findings | The safety engine checks it, and percentages are refused. |
| Explain a question | the help text | answers in up to three sentences | The same checks. |
| Look at a photo | not possible | names visible damage from a fixed list | Only damage that can appear in that view counts. The user confirms or rejects it. |

A model never chooses a question, a status, a step or a recommendation. If it fails or its text is refused, the rules' version is used. Results, explanations and reports say which of the two wrote them.

## Security and privacy

- **No sign-in.** One local profile owns all data. FixIt opens on `localhost` only.
- **Other websites are kept out.** The API answers only to the host names in `ALLOWED_HOSTS`, and browsers let only the web app's own address call it. A strict content security policy in [nginx.conf](../../frontend/nginx.conf) allows only the app's own scripts. The API's interactive page, which loads scripts from another site, is off in production.
- **Photos** are decoded and stored as new JPEG files under random names, which removes GPS positions and other metadata. They are served only through the API.
- **Secrets** come from environment variables. The web app contains none. The Gemini key is sent to Google only.
- **Online help** is off by default. With a Gemini key, a description leaves the computer only if the user ticks the box for that check, and never if the safety engine finds a danger in it.
- **Deleting** a device also deletes its photos and PDFs.
- **Containers** run without root rights and with read-only file systems.

Trade-offs to know about:

- **Everyone who can open FixIt can see and change everything.** It is made for one person on one computer. To share it, put a proxy with a password in front.
- **Uploaded files are not encrypted by FixIt.** Use an encrypted disk if you need that.
