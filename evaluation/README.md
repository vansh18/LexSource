# Evaluation

The default seeded corpus covers the Digital Personal Data Protection Act,
2023, the Digital Personal Data Protection Rules, 2025, and the Information
Technology Act, 2000.

## In-app retrieval evaluation

`benchmark_40.json` contains 40 natural-language questions with expected
section, rule, regulation, or schedule labels. It only measures retrieval from
the official bundled sources; it does not call the answer model or establish
legal correctness.

Sign in and open **Evaluation** in the web app. **Run retrieval evaluation**
uses top 10 results and reports expected-citation-pair accuracy, fully correct
questions, and the per-question sections found and missing.

## In-app answer and refusal evaluation

`refusal_10.json` contains ten labeled prompts: five answerable from the
bundled corpus and five outside its scope. **Run refusal check** sends each
prompt to the configured answer model and compares `ANSWERED`/`REFUSED` with
the expected label. The screen reports classification accuracy, refusal rate,
refusal recall on the unanswerable prompts, and the false-answer rate for
those prompts. Results depend on the configured model and endpoint. This
small set is a regression signal, not a legal-quality certification.

The refusal check requires a model endpoint configured in **Settings** and an
API key in `backend/.env` when the provider requires one. It makes ten model
requests per run. A provider failure stops the evaluation and is surfaced to
the user.

## CLI retrieval benchmark

With the Docker app running, open PowerShell at the project root and provide
credentials for a signed-in account:

```powershell
$env:LEXSOURCE_EMAIL = Read-Host "LexSource email"
$securePassword = Read-Host "LexSource password" -AsSecureString
$env:LEXSOURCE_PASSWORD = [System.Net.NetworkCredential]::new("", $securePassword).Password
python -m evaluation.run_retrieval_benchmark
Remove-Item Env:LEXSOURCE_EMAIL, Env:LEXSOURCE_PASSWORD -ErrorAction SilentlyContinue
$securePassword = $null
```

The runner calls `POST /api/v1/search`, then reports Recall@K and MRR@K
(default K is 5). It writes per-question details to
`evaluation/results/retrieval_benchmark_latest.json`. Set
`LEXSOURCE_API_URL` for a non-default API address or
`LEXSOURCE_BENCHMARK_TOP_K` to change K. This CLI measures retrieval only;
the in-app refusal check is separate.
