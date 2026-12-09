# Workflows to enable

GitHub doesn't let apps create files in `.github/workflows/` without a
separate "workflows" permission, so these three files are parked here.
Move them into place once (takes about a minute):

1. Open each file below on github.com and click the ✏️ edit button.
2. In the file-name box at the top, change the path from
   `workflows-to-enable/ci.yml` to `.github/workflows/ci.yml`.
3. Click **Commit changes**.

| File | What it does |
|---|---|
| `ci.yml` | Tests on Python 3.9–3.13 (Linux) plus Windows and macOS, runs ruff, builds the package |
| `codeql.yml` | GitHub CodeQL security scan on every PR and weekly |
| `publish.yml` | Publishes to PyPI when you create a GitHub Release (trusted publishing, no token stored) |

Or locally: `git mv workflows-to-enable/*.yml .github/workflows/ && git commit -m "Enable workflows" && git push`

Delete this folder afterwards.
