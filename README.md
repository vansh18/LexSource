# LexSource AI

LexSource AI is a self-hosted legal research workspace for Indian information
technology and data-protection law. It helps a researcher find relevant legal
provisions, inspect their source text, and prepare answers tied to the
application’s indexed corpus.

## What it does

- Searches a focused baseline corpus containing the Digital Personal Data
  Protection Act, 2023, the Digital Personal Data Protection Rules, 2025, and
  the Information Technology Act, 2000.
- Combines PostgreSQL full-text search with semantic similarity from local
  embeddings.
- Displays document section trees, extracted provisions, source pages, and
  citation labels.
- Accepts text-based PDF uploads and indexes each document for its owner.
- Generates source-grounded answers through a configurable OpenAI-compatible
  model endpoint. The application checks source IDs and citation paths and
  refuses when its checks fail, showing nearby provisions to review.
- Saves multi-turn research threads, supports pinning, and formats threads as
  printable research notes.
- Provides usage and latency summaries without storing request bodies in usage
  logs.

LexSource is a research aid. Its citation checks verify that a cited provision
exists and that explicit numbered references match the cited source. They do
not prove that every sentence is legally complete or entailed by the cited
text; review primary sources before relying on a conclusion.

## How it works

```mermaid
flowchart LR
    A[PDF or bundled source] --> B[Text extraction]
    B --> C[Legal structure parsing]
    C --> D[Provisions with page and text spans]
    D --> E[Retrieval chunks]
    E --> F[Local embeddings]
    D --> G[(PostgreSQL)]
    E --> G
    F --> G
    Q[Research question] --> H[Keyword search]
    Q --> I[Semantic search]
    G --> H
    G --> I
    H --> J[Rank fusion]
    I --> J
    J --> K[Retrieved provisions]
    K --> L[Configured answer model]
    L --> M[Source and citation checks]
    M --> N[Answer or refusal with close matches]
```

1. Ingestion extracts text and source locations from PDFs. Scanned image-only
   PDFs are unsupported because OCR is not included.
2. The parser detects legal headings, provisions, nested clauses, schedules,
   and chapter relationships while retaining source spans and page numbers.
3. Provisions are split into overlapping search chunks. A local
   SentenceTransformers model creates normalized vectors for those chunks.
4. Search ranks candidates using PostgreSQL full-text matching and semantic
   similarity, then combines the rankings and returns provision citations.
5. For an answer, the selected provisions are sent to the configured model.
   The backend validates the model’s source IDs and citation references before
   formatting the response.

## Research and evaluation

The **Research** view creates a thread for each topic. Follow-up questions
receive limited recent conversation context to resolve references, while the
system retrieves fresh provisions for each turn. Prior assistant answers are
treated as context rather than legal evidence.

The **Library** view lists the three shared baseline sources and each user’s
own uploads. Search within the library matches document and provision text;
the Research view additionally uses semantic ranking.

The **Evaluation** view has two checks:

- **Retrieval:** 40 questions compare expected legal section labels with the
  top 10 retrieved results. It reports citation-pair accuracy and fully
  correct questions. This measures retrieval, not generated-answer accuracy.
- **Answer/refusal:** ten labeled questions (five answerable from the baseline
  corpus and five outside its scope) are sent to the configured model. It
  reports classification accuracy, refusal rate, refusal recall, and the
  false-answer rate. This requires a working answer endpoint and can vary by
  model.

The separate CLI benchmark in `evaluation/run_retrieval_benchmark.py` reports
Recall@K and MRR@K for authenticated searches. See
[`evaluation/README.md`](evaluation/README.md) for details.

## Privacy and configuration

The baseline documents are shared across accounts. User-uploaded documents,
research threads, and saved answer history are scoped to their owner. Passwords
are stored as scrypt hashes, and protected API calls require a signed bearer
token. The first registered account in a new database becomes its administrator.

Embeddings are generated locally by the backend. Answer-generation requests
send the question and retrieved provision text to the configured model
endpoint; configure a local endpoint if that text must remain on the host.
Provider credentials are read from `backend/.env`. The root `.env` stores local
Compose database and authentication secrets. Both files are ignored by Git;
only example environment files belong in a public repository.

## Technology

- **Backend:** Python 3.11, FastAPI, Pydantic, SQLAlchemy, Alembic, PostgreSQL
- **Retrieval:** SentenceTransformers with `intfloat/multilingual-e5-small`,
  NumPy scoring, and PostgreSQL full-text search
- **Frontend:** React, Vite, and Nginx
- **Deployment:** Docker Compose

Embeddings are stored as JSON/JSONB arrays and semantic candidates are scored
in the backend process. This keeps setup simple for the bundled corpus; a
database vector index would be a reasonable next step for larger corpora.

## Screenshots

Screenshots of the main application areas:

### Sign in and account creation

![Sign in and account creation screens](docs/login-signup.png)

### Research workspace

![Research workspace with a grounded answer and citations](docs/research-workspace.png)

### Research threads and printable notes

![Multi-turn research thread](docs/thread.png)

### Legal library

![Legal library with documents and section tree](docs/library.png)

### Evaluation

![Retrieval and answerability evaluation](docs/evaluation.png)

### Settings

![Model endpoint settings](docs/settings.png)

## Run locally with Docker

### Requirements

- Docker Desktop on Windows or macOS, or Docker Engine on Linux
- Docker Compose plugin
- Internet access on first startup to download container packages and the local
  embedding model

### Start the app

Clone the repository and change into its folder:

```sh
git clone <repository-url>
cd lexsource-ai
```

On Windows, open PowerShell in the repository folder and run:

```powershell
.\install.ps1
```

On macOS or Linux, run:

```sh
bash ./install.sh
```

The installer creates local database and authentication secrets in the ignored
root `.env` when needed. It builds and starts PostgreSQL, the API, corpus
seeding, and the web app, applies database migrations, then waits for
readiness. The first startup can take several minutes.

Open the app at <http://localhost:3000>. API documentation is available at
<http://localhost:8010/docs>. Create an account in the app; the first account
in a new database becomes the administrator.

To enable generated answers, sign in as the administrator, configure the
model endpoint URL and model name in **Settings**. If the provider requires an
API key, put it in `backend/.env`:

```dotenv
LLM_API_KEY=your-provider-api-key
```

Recreate the backend container after changing that key:

```sh
docker compose up -d --force-recreate backend
```

Search and retrieval evaluation work without an answer model. To stop the app
while keeping its database and files, run `docker compose down`; start it again
with `docker compose up -d`. Avoid `docker compose down --volumes` if you want
to keep the database and accounts.

Do not commit real `.env` files, uploaded data, or local model settings.
