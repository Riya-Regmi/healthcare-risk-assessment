# Patient Risk Alerts – DemoMed API Assessment

Fetches patients from the DemoMed API, scores each patient's risk (blood pressure + temperature + age), and builds three alert lists: high-risk patients, fever patients, and patients with data quality issues.

## Setup

```bash
python -m venv .venv
.venv\Scripts\Activate.ps1        # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env              # then put your API key in .env
```

## Run

```bash
python -m src.main            # dry run: fetches, scores, prints the 3 lists, sends nothing
python -m src.main --submit   # sends the lists (asks you to type YES first)
pytest -v                     # runs the tests (no network needed)
```

## How it works

| File | Job |
|---|---|
| `src/config.py` | Settings; reads the API key from `.env` |
| `src/client.py` | Calls the API, retries failures, walks through the pages |
| `src/scoring.py` | Scoring rules: BP, temperature, age, and total |
| `src/alerts.py` | Sorts patient IDs into the 3 lists |
| `src/main.py` | Runs everything and prints the result |

Patients are processed one page at a time: fetch a page, score it, add the IDs to the lists, then fetch the next page. Paging stops when the API says `hasNext: false`.

### Decisions

- **Invalid data scores 0, but the patient is still scored on their other fields** and goes on the data quality list. For example, DEMO035 (BP 145/90, age `null`) scores 3 + 0 + 0 = 3, so it is not high risk.
- **Numbers sent as text** (`"101.5"`) count as valid. `NaN`, `inf`, words, and partial BP like `"150/"` are invalid.
- **Retries:** 429, 500/502/503/504, dropped connections and non-JSON responses are retried with backoff (1, 2, 4, 8 … up to 30 s), or longer if the server sends `retry_after`. Other errors (like 401) fail right away, because retrying won't fix them.
- **Submit only retries 429.** A 500 on the POST might mean the server already recorded it, and retrying could use up another of the 3 attempts.
- **If any page still fails after all retries, nothing is submitted.** Submitting with missing patients would waste an attempt.
- **Dry run by default.** Sending needs `--submit` and typing `YES`.
- **Duplicates:** the lists are sets, so a patient sent twice is counted once.
- **Count check:** after the last page, the number of unique patient IDs is compared with the `total` the API reports. If any are missing, the program refuses to submit.
- **Gap in the temperature rules:** a value between 99.5 and 99.6 (like 99.55) is not covered. I score it 0 and don't count it as a fever, since the fever list starts at 99.6.

## How I verified this

- **Looked at the raw data first**, before writing any scoring code.
- **Scored the first 10 patients by hand** and checked that the program gave the same lists. Two were tricky: `120/80` is Stage 1, not Normal (diastolic 80 is in the 80–89 range), and `125/82` is Elevated by systolic but Stage 1 by diastolic, so it takes the higher stage.
- **Went through all 47 records** in `data/raw_patients.json` and checked the edge cases: `"150/"`, `"/90"`, `null` BP, `"TEMP_ERROR"`, age `"fifty-three"`, age `null`. DEMO035 and DEMO043 would be high risk if their age were readable. Under the rules they score 3, so they are not.
- **Ran the dry run several times**, including runs that hit 429 and 502 errors. Every run got the same 47 patients and the same lists (20 high risk, 9 fever, 8 data issues).
- **Checked the rate limit.** The API allowed about 5–10 requests in a short window, then returned 429 with `retry_after` in the JSON body, not in a header. My first version only read the header, so I fixed that. I also switched to 20 patients per page with a 1.5 s pause: 3 requests instead of 5, and no 429s since.
- **76 automated tests** (`pytest`) cover each scoring rule at its boundaries, mixed BP stages, invalid and missing values, and pagination through 429/500/503 and dropped connections using a fake API (`httpx.MockTransport`), plus the submit retry rules and the patient count check.
- **DEMO011 never appears.** IDs run from 001 to 048, but the API reports `total: 47`, so I treated it as not in the dataset rather than lost.
- **Submission result:** 100/100 on the first attempt: high risk 20/20, fever 9/9, data quality 8/8. I checked the lists with a dry run before submitting, so only 1 of the 3 attempts was used.

### What I'd check with more time

- Values that are numbers but not realistic (age 250, BP 300/20) are currently accepted as valid.
- Use proper logging instead of `print`, and run the tests in CI.

## AI usage

I used Claude (Anthropic) as a coding assistant.

**What it did**
- Explained the task and suggested the module layout.
- Wrote first drafts of the code in `src/` and the test files.
- Helped me score the first page by hand and pointed out the tricky BP cases.
- Sent a few test requests to see how the rate limit behaves.
- Suggested the patient count check, and applied it directly in the repo when I asked.

**What I decided or changed**
- Processing the data page by page (fetch, score, sort, then the next page) was my design.
- I looked at the raw API data before any code was written.
- I raised the page size to 20 and the pause between pages to 1.5 s after seeing repeated 429s.
- I rewrote the client in a plainer style and dropped a separate normalizer module that wasn't needed.

**What was wrong at first, and how I caught it**
- The first retry code only read the `Retry-After` header. A real run had five 429s in a row, I asked why, and we found the wait time is in the response body. It's fixed and covered by `test_waits_as_long_as_the_server_asks`.
- The retry limit was 6, and one run used 5 of them, so I raised it to 8.

**How I checked the AI's work:** hand-scoring, reading every raw record, repeated runs, and the test suite.