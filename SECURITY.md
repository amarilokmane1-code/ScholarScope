# Security policy

## Reporting a vulnerability

Please do **not** open a public issue for a security problem. Use GitHub's
private vulnerability reporting instead: **Security → Report a vulnerability**
on this repository. You will get an answer within 7 days.

## How the project is kept safe

- **No secrets in the code.** The only credential the project can use is an optional
  OpenAlex API key, read from the `OPENALEX_API_KEY` environment variable and never
  written to disk. `.env` files and keys are excluded by `.gitignore`.
- **Read-only access to public data.** The crawlers only send `GET` requests to the
  public OpenAlex API and store open (CC0) bibliographic metadata.
- **Safe web pages.** Every value loaded from data or from the API is escaped before it is
  inserted in the page (`esc()` in `webapp/app.js` and `dashboard/index.html`), so a malicious
  title or author name cannot inject HTML or script. The web app has no server, no login and
  no cookies.
- **SQL.** The generated SQL scripts escape quotes in every string literal
  (`crawler/build_sql.py`, `world/build_world_sql.py`) and are tested for it.
- **Verifiable data.** A Merkle root (RFC 6962) of every dataset is stored in
  `data/MANIFEST.json` and in the database: `python provenance/merkle.py verify` detects any
  change to any record.
- **Automated checks.** Every push runs the 68 tests (GitHub Actions); Dependabot watches the
  Python dependencies and the workflow actions.
