# Third Attempts: success rate by jump size

**[Open the live page](https://boldizsarnagy0518.github.io/powerlifting-data-platform/)**

A small data platform that follows the weekly releases of public [OpenPowerlifting](https://www.openpowerlifting.org)
results. It shows how often third attempts succeed at different jump sizes, for each lift, sex, weight class and
equipment type.

> The numbers describe what happened. They do **not** show that a jump size causes success. Lifters choose the jump
> after they feel how the second attempt moved.

## What it shows

From the release of 19 December 2026: 4,100,791 results, with 4,286,736 usable third attempts. Success rate of the
third attempt after a **made** second attempt, everybody together:

| Weight added | Squat | Bench press | Deadlift |
|---|---|---|---|
| 2.5 kg | 61.4% | 50.2% | 58.4% |
| 5 kg | 65.6% | 50.3% | 63.4% |
| 7.5 kg | 69.3% | 48.7% | 66.5% |
| 10 kg | 67.5% | 45.1% | 64.5% |
| 12.5–15 kg | 66.1% | 38.6% | 61.6% |
| over 15 kg | 57.9% | 28.9% | 50.9% |

Most jumps are exactly these sizes. The few in between, for example from pound meets or record attempts, count in the
next larger row. The exact limits are in the [powerlifting rules](docs/DOMAIN_RULES.md#jump-size).

The page adds the filters, sample sizes and 95% intervals. Below them, a short story follows 100 lifts from the second
attempt to the third, also after a miss. The data quality page shows which federations report attempts, year by year,
and what changed between releases.

## How it works

```mermaid
flowchart LR
    A[OpenPowerlifting zip] --> B[ingest.py<br>checks, SHA-256, Parquet]
    B --> C[fingerprint.py<br>keyed hashes, no names]
    B --> D[dbt + DuckDB<br>staging, intermediate, marts, tests]
    C --> D
    D --> E[export.py<br>only if all tests passed]
    E --> F[page_check.py<br>every number on the page]
    F --> G[site/<br>static page]
```

| Folder | Content |
|---|---|
| `pipeline/` | Python steps: download and validate, fingerprint, export |
| `transform/` | dbt project: models, tests, unit tests, seeds |
| `checks/` | Independent recalculation with Polars, a trace of 10 random results, standard errors per lifter, and a comparison of the finished page with the marts |
| `site/` | The page: plain HTML, CSS and JavaScript, without a framework or a build step |
| `tests/` | pytest, with invented data only |
| `.github/workflows/` | Tests on every push, and the weekly release |

A new release is published only when every check passes. Otherwise the last good page stays online and an issue is
opened. More detail: [design decisions](docs/DECISIONS.md) and [powerlifting rules](docs/DOMAIN_RULES.md).

## Run it locally

You need [uv](https://docs.astral.sh/uv/), Chrome or Edge for the page tests, and about 3 GB of free disk space. The commands are for
PowerShell.

```powershell
uv sync
Copy-Item .env.example .env
uv run python -c "import secrets; print(secrets.token_hex(32))"
```

Paste the printed key after `FINGERPRINT_KEY=` in `.env`. Then run the pipeline:

```powershell
uv run python -m pipeline.ingest
uv run --env-file .env python -m pipeline.fingerprint
uv run dbt build --project-dir transform --profiles-dir transform
uv run python -m pipeline.export
```

Open the page:

```powershell
uv run python -m http.server 8000 --directory site
```

It is at <http://localhost:8000>. Stop the server with Ctrl+C. Run the checks from the project folder:

```powershell
uv run pytest
uv run ruff check .
uv run python -m checks.independent_check
uv run python -m checks.trace_results
uv run python -m checks.clustered_errors
uv run python -m checks.page_check
```

## Limits

- About half of all recorded lifts have no attempts, because many federations publish only the best lift.
- The checks may miss errors within a small group, such as wrong units in one federation.
- The data does not say how hard the second attempt was. That is the main reason why the rates are not advice.
- Weight classes are worked out from bodyweight, so they can differ from the class a lifter entered.
- The intervals treat attempts as independent, although many lifters appear more than once. Counted per lifter, the
  standard error is 2.4% larger in the median group and 17.5% larger at most (release of 19 December 2026).
- The release comparison has no stable ID to work with. A corrected name, date, meet, event,
  equipment or division appears as one removed and one added result, so the counts of changes are estimates.
- The wall shows whole lights out of 100, so 65.4% and 64.6% look the same. The exact rates are in the text and the table.

## Weekly workflow

`weekly.yml` needs a repository secret called `FINGERPRINT_KEY` and GitHub Pages set to "GitHub Actions". It opens an
issue when a step fails or when no new release has appeared for more than 7 days. The run also stops when the last
fingerprints are missing or when the main numbers moved too much. If the release is fine, start the workflow by hand with
`new_baseline` selected. The same is needed once after our own counting rules change, because numbers that were counted
with other rules are never compared. No schedule or script sets `new_baseline`. GitHub turns off schedules after 60
days without activity. The weekly commit to `release_log.csv` prevents that. If the schedule was turned off anyway, open
the Actions tab, choose "Weekly release" and select "Enable workflow".

## How this project was built

I set the question, the requirements and the checks the result had to pass. As a coach, I reviewed the powerlifting
rules and defaults before accepting them.

## Data and privacy

This page uses data from the OpenPowerlifting project, <https://www.openpowerlifting.org>. You may download a copy of the
data at <https://gitlab.com/openpowerlifting/opl-data>. The data is in the public domain. This project is independent
and is not run by OpenPowerlifting.

The page uses the font [Archivo](https://github.com/Omnibus-Type/Archivo) under the SIL Open Font License 1.1. The
file holds only the characters that the page needs. The licence is in [site/fonts/OFL.txt](site/fonts/OFL.txt).

The published page and files contain no lifter names. The file kept between two releases contains only keyed hashes, and
the key is never committed.
