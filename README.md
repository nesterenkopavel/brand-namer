# brand-namer

A brief-driven naming studio with a CLI and a small web interface. It asks an
OpenAI-compatible model to generate candidates across four naming territories,
scores them on five dimensions, checks `.com` / `.ai` / `.io` DNS signals, and
exports a review-ready shortlist as Markdown and JSON.

The default provider is the xAI API (`grok-3` / `grok-3-mini`), but any
OpenAI-compatible endpoint works. The web UI is plain HTML, CSS, and JavaScript,
served by FastAPI. There is no frontend build step.

## The problem

Naming workshops produce long lists that are hard to compare. A good process
needs three things that are usually split across documents:

* **territory coverage** - are we exploring metaphors, compounds, invented
  words, and descriptive names, or only one style?
* **explicit scoring** - is "I like it" doing the work of a brief?
* **availability signals** - which names are already resolved on the web?

`brand-namer` keeps those steps in one pipeline and shows its work. The model is
a generator and a reviewer, not an authority: the output is a shortlist for
human and legal review, never a clearance.

## Pipeline

```text
 brief (YAML / JSON / web form)
              │
              ▼
   ┌─────────────────────┐
   │ candidate generation│   four territories:
   │ through Grok        │   metaphorical / compound /
   └──────────┬──────────┘   neologism / descriptive
              │
              ▼
   ┌─────────────────────┐
   │ clean + deduplicate │   length, stop words, duplicates
   └──────────┬──────────┘
              │
              ▼
   ┌─────────────────────┐
   │ linguistic scoring  │   pronounceability, memorability,
   │ through Grok        │   relevance, distinctiveness, safety
   └──────────┬──────────┘
              │
              ├──────────────▶ DNS check (.com / .ai / .io)
              ▼
   ┌─────────────────────┐
   │ Markdown + JSON     │   shortlist, territory notes, caveats
   └─────────────────────┘
```

## Quick start

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"

# Run without an API key, using the deterministic demo client.
brand-namer run examples/brief-saas.yaml --offline --out out/saas

# Start the web UI in offline mode.
brand-namer serve --offline

# Run the tests.
pytest -q
```

Open `http://127.0.0.1:8000`. The generated report is written to
`out/saas/report.md` and `out/saas/report.json`.

## Sample Output

Running the offline demo against `examples/brief-saas.yaml`:

```text
$ brand-namer run examples/brief-saas.yaml --offline --out out/saas
Name              Territory        Overall
------------------------------------------
Kestrela          neologism           9.00
Meridian          metaphorical        9.00
Trueform          compound            9.00
Aveniq            neologism           8.80
Beacon            metaphorical        8.80
Clearframe        compound            8.80
Compass           metaphorical        8.80
Kindred           metaphorical        8.80
Lantern           metaphorical        8.80
Lumeno            neologism           8.80
Marivo            neologism           8.80
Orbita            neologism           8.80

Markdown: out/saas/report.md
JSON:     out/saas/report.json
```

The demo client is deterministic, so the same brief produces the same shortlist
without an API key. Scores come from the local heuristic because offline mode
does not call a model; a live Grok run replaces them with structured model
scores.

## Connecting xAI / Grok

```bash
cp .env.example .env
export XAI_API_KEY="replace-with-your-key"
export XAI_BASE_URL="https://api.x.ai/v1"
export XAI_MODEL="grok-3-mini"
```

Then run without `--offline`:

```bash
brand-namer run examples/brief-consumer.yaml --out out/consumer
brand-namer serve
```

The client uses the official OpenAI Python SDK with a custom `base_url`. It
first requests **structured output** with a JSON Schema and `strict: true`. If
the endpoint rejects `response_format`, it falls back to JSON object mode and
parses the result. Every response is validated with Pydantic before scoring.

To use a different compatible provider, change `XAI_BASE_URL` and `XAI_MODEL`.
Keep the key in the environment or a secret manager; it is never written to the
report.

## Brief format

A YAML brief:

```yaml
industry: Specialty coffee subscription
positioning: A curious, low-friction way for home brewers to explore small roasters.
archetype: Explorer
markets:
  - United States
  - Germany
languages:
  - English
  - German
length_min: 5
length_max: 10
stop_words:
  - coffee
  - bean
count_per_territory: 6
notes: Warm but not cute. Avoid cafe-chain cliches.
```

The same object can be posted as JSON to `/api/generate`. Fields:

| Field | Meaning |
| --- | --- |
| `industry` | Category or sector. |
| `positioning` | One or two sentences on the promise and audience. |
| `archetype` | Brand archetype used as a creative constraint. |
| `markets` | Target markets, used in the prompt. |
| `languages` | Languages for the linguistic safety review. |
| `length_min`, `length_max` | Letter count bounds. |
| `stop_words` | Words or fragments that must not appear. |
| `count_per_territory` | Requested names per territory (2-20). |
| `notes` | Extra constraints for the model. |

## Territories

| Territory | What it explores | Example shape |
| --- | --- | --- |
| Metaphorical | An image connected to the positioning. | `Northstar`, `Harborline` |
| Compound | Two real words joined into one readable unit. | `Fieldnote`, `Clearframe` |
| Neologism | An invented but pronounceable word. | `Veltora`, `Lumeno` |
| Descriptive | A clear, literal name for the offer. | `Plainworks`, `OpenFrame` |

Generating across all four prevents the workshop from collapsing into one
aesthetic too early. The examples above are illustrative, not cleared names.

## Scoring

Each name is scored from 0 to 10 on:

* **pronounceability** - can a person say it after reading it once?
* **memorability** - does it survive a short conversation?
* **relevance** - does it connect to the brief and category?
* **distinctiveness** - does it avoid the category's default vocabulary?
* **linguistic safety** - does it avoid negative or awkward meanings in the
  listed languages?

`Overall` is a fixed weighted total, computed in code:

```text
20% pronounceability + 25% memorability + 25% relevance
+ 20% distinctiveness + 10% linguistic safety
```

The model supplies the dimensions; the weighted total is deterministic. If a
model response omits a name, the pipeline falls back to a transparent heuristic
score so the shortlist is never silently incomplete.

## Domain signals

`availability.py` resolves `name.com`, `name.ai`, and `name.io` through DNS with
a timeout and a small concurrency limit.

| Status | Meaning |
| --- | --- |
| `resolves` | A DNS record exists; the domain is likely in use. |
| `no_record` | No record found; verify availability at a registrar. |
| `timeout` | The lookup did not finish. |
| `unknown` | The lookup failed for another reason. |

**DNS is not a purchase check.** A domain with no record can still be
registered, premium-priced, or reserved. A resolving domain does not prove who
owns it. Confirm every name with a registrar and a trademark search.

## Web interface

`brand-namer serve` starts FastAPI on `127.0.0.1:8000` by default. The page is a
single server-rendered HTML document with inline CSS and JavaScript. It posts to:

* `POST /api/generate?check_domains=true` - body is a `Brief`; response contains
  the structured result and the Markdown report.
* `GET /api/health` - process and mode check.

The UI shows the shortlist, score bars, territory notes, domain signals, and
download buttons for Markdown and JSON. No external fonts, scripts, or images
are loaded.

## Project layout

```text
brand_namer/
  models.py        Pydantic brief, candidate, score, result models
  client.py        xAI adapter, structured output fallback, demo client
  generator.py     territory pipeline, cleaning, scoring
  scoring.py       deterministic heuristic and weighted total
  availability.py  DNS checks
  report.py        Markdown and JSON export
  web.py           FastAPI app and inline UI
  cli.py           run and serve commands
examples/          two briefs and generated reports
tests/
```

## Design decisions

* **Structured output first.** The model is asked for a schema, not a prose
  list. Validation happens before scoring, so malformed names never reach the
  report.
* **Territories are fixed.** Four routes make coverage visible and comparable.
  The prompt changes; the frame does not.
* **The weighted total is code.** A model can score dimensions, but it cannot
  quietly redefine the ranking formula.
* **Offline mode is first-class.** Tests, examples, and UI demos run without a
  key. The demo client is deterministic, so reports are reproducible.
* **Availability is a signal.** The tool never claims a name is legally or
  commercially free.

## Limitations

* Model output is creative material, not trademark or legal advice.
* DNS checks are best-effort and do not query registrar availability or pricing.
* Linguistic safety needs native speakers, especially for languages beyond the
  model's reliable coverage.
* The demo client uses a fixed name bank; it is for tests and examples only.
* No persistence layer. Each run is a standalone report.

## License

MIT. See `LICENSE`.
