# GENESIS

**Researchers can ask. Your genome stays home.**

**Live demo:** [https://genesis-l9cd.onrender.com](https://genesis-l9cd.onrender.com) — under **Sign in**, use **Use it** (Admin, Researcher, or Participant). The Free instance sleeps after 15 minutes; the first request may take about a minute.

GENESIS lets researchers ask one question about a person's genome without ever seeing the genome. People decide what their genome is used for, and they can see every question.

- **Participants** say yes or no to each kind of research, choose an end date, and see who asked about them.
- **Researchers** propose a project. Once an admin approves it, they can ask about one person ("does P-0042 carry this version?") or about the whole group ("how many people carry it?").
- **Admins** approve researchers and projects, hand out joining codes and check the audit log. They can't ask questions or read answers.

## Public demo (Render)

Vercel cannot run GENESIS. Host it on [Render](https://render.com) with the **Free** Blueprint in `render.yaml` (web service + Postgres, no disk).

1. On Render, **New → Blueprint**, pick this GitHub repo, branch **main**. Choose the Free plans.
2. Render sets `JWT_SECRET_KEY` and `DATABASE_URL`. Do not paste `.env`.
3. Free instances have no disk and sleep after 15 minutes. The first request after sleep rebuilds a **small bundled demo VCF** (not the 214 MB 1000 Genomes file) and demo accounts. Free Postgres expires after 30 days unless you upgrade.
4. This deployment: **https://genesis-l9cd.onrender.com**. Under **Sign in**, use **Use it**. Passwords stay on the server.

## Screenshots

Home and sign-in. Demo accounts sit under **Sign in** (passwords are not shown):

<img src="docs/screenshots/01-home.png" alt="Home and sign-in" width="1920">

**Admin** — home (approvals and joining codes), people, and the append-only audit log. Admins cannot ask genomic questions.

<img src="docs/screenshots/02-admin-home.png" alt="Admin home" width="1920">

<img src="docs/screenshots/03-admin-people.png" alt="Admin people" width="1920">

<img src="docs/screenshots/04-admin-audit.png" alt="Admin audit log" width="1920">

**Researcher** — ask about one person or the whole group, manage projects, and read answers.

![Researcher ask](docs/screenshots/05-researcher-ask.png)

![Researcher projects](docs/screenshots/06-researcher-projects.png)

![Researcher answers](docs/screenshots/07-researcher-answers.png)

**Participant** — yes/no and end dates for each kind of research, and every question asked about them.

![Participant permissions](docs/screenshots/08-participant-permissions.png)

![Participant questions](docs/screenshots/09-participant-questions.png)

## Set it up

You need **Python 3.11+**, **PostgreSQL 15+**, and about 500 MB of disk. Docker is not required.

1. Make sure PostgreSQL is running on `localhost:5432`.

2. Install packages and create settings:

   ```powershell
   python -m venv .venv
   .\.venv\Scripts\activate
   pip install -r requirements.txt
   Copy-Item .env.example .env
   ```

   Put your postgres password in `.env` as `DB_PASSWORD`. If this folder syncs to OneDrive or Dropbox, also set `GENESIS_DATA_DIR` to a folder that doesn't.

3. Create keys, the database, demo accounts, and load genomes. This downloads 214 MB the first time and takes a few minutes:

   ```powershell
   python -m app.setup --examples
   ```

4. Start GENESIS and open **http://127.0.0.1:8200**:

   ```powershell
   python -m app
   ```

### Demo accounts

`--examples` writes emails and passwords to `data/sign-in.txt` (gitignored). On the sign-in page, use **Use it** next to Admin, Researcher, or Participant. Passwords are not shown in the UI. Change them in the app, then delete `sign-in.txt`.

## The data

The genomes are real: 2,504 people and 4,932 spots on chromosome 22, from the [1000 Genomes Project](https://www.internationalgenome.org/) (phase 3). Those volunteers agreed that anyone may use their data, and their names aren't known.

**The permissions are made up.** Those volunteers never used this app, so setup gives 2,400 of them random yes and no choices. The other 104 places are for people who join through the app. Say this in anything you present or publish.

The whole of chromosome 22 has about 1.1 million spots and would need some 60 GB once encrypted, so GENESIS loads the 8 best-known ones and common ones spread evenly along the rest.

## What happens to a question

| Check | What it asks |
|---|---|
| Sign-in | Is it really them? The browser signs every request with a key that can't be copied out of it, and each signature works once. |
| Project | Are they on an approved project, and is this its purpose? |
| Permission | Has this person said yes to this purpose, and is that still true right now? |
| Vault | Is the stored record exactly as it was written? Records are encrypted (AES-256-GCM) and signed (Ed25519). |
| Limit | Are there questions left? A team has 10 for each person. All projects together have 30 for each person and purpose, for good. |
| Answer | One answer goes back: yes, no or unknown, or a blurred and rounded count. Counts below 5 are hidden. |

Every decision goes into an audit log that can only be added to. Each entry is tied to the one before it, so a change shows.

## Is it secure?

The first version let 6 of 15 attacks through. This one blocks all 15, and 15 more. See [the results](security_testing/reports/RESULTS.md), or run them yourself ([how](security_testing/README.md)).

**It isn't ready for real patients.** Before that it would need:

- an ethics review, and legal advice on genetic data where you are
- hosting with HTTPS, backups, monitoring, and the keys kept in a proper key service
- a real way to check who people are, email confirmation and two-step sign-in
- limits on how often someone can try to join
- an outside security test

It runs as one process. The public demo is that process on Render (HTTPS, Postgres, disk). Locally it still binds to `127.0.0.1`.

## Tests

PostgreSQL has to be running. The tests make their own database (`genesis_test`) and a temporary folder, so they never touch your data.

```powershell
python -m pytest
```

## Where things are

```
app/              FastAPI app: accounts, consent, projects, questions, admin, UI
genesis_plugin/   encrypted vault (AES-256-GCM, Ed25519, SHA-256)
privacy/          selective queries, disclosure budgets, familial weighting
security_testing/ attack suite and measured results
docs/screenshots/ UI captures for this README
tests/            app tests
requirements.txt  Python packages
render.yaml       public host on Render (web + Postgres + disk)
.env.example      copy to .env and set DB_PASSWORD
```

The font is [Nunito](https://github.com/googlefonts/nunito), under the SIL Open Font License.
