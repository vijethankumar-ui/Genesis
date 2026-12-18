"""Build docs/GENESIS-Project-Report.pdf.  py -3.12 docs/build_project_report.py"""

from __future__ import annotations

import json
from pathlib import Path

from reportlab.lib.colors import HexColor, white
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import (
    BaseDocTemplate, Frame, KeepTogether, ListFlowable, ListItem, PageBreak,
    PageTemplate, Paragraph, Spacer, Table, TableStyle,
)

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "GENESIS-Project-Report.pdf"
MEASURE = json.loads((ROOT / "docs" / "report_measurements.json").read_text(encoding="utf-8"))

NAVY = HexColor("#1e2a4a")
PURPLE = HexColor("#5b3a7a")
RULE = HexColor("#c5bdd4")
LIGHT = HexColor("#f3eef8")
MUTED = HexColor("#5a5470")

COMMIT = "618def48be24c3d793f7b122e7e155b71a5bc239"
REPO = "https://github.com/vijethankumar-ui/Genesis"
DEMO = "https://genesis-l9cd.onrender.com"


def styles():
    s = getSampleStyleSheet()
    s.add(ParagraphStyle("CoverTitle", fontName="Times-Bold", fontSize=22, leading=26, alignment=TA_CENTER, textColor=NAVY, spaceAfter=8))
    s.add(ParagraphStyle("CoverSub", fontName="Times-Italic", fontSize=12, leading=16, alignment=TA_CENTER, textColor=PURPLE, spaceAfter=12))
    s.add(ParagraphStyle("CoverMeta", fontName="Times-Roman", fontSize=10.5, leading=14, alignment=TA_CENTER, spaceAfter=3))
    s.add(ParagraphStyle("H1", fontName="Times-Bold", fontSize=13, leading=17, textColor=NAVY, spaceBefore=12, spaceAfter=6))
    s.add(ParagraphStyle("H2", fontName="Times-Bold", fontSize=11.5, leading=15, textColor=PURPLE, spaceBefore=9, spaceAfter=5))
    s.add(ParagraphStyle("H3", fontName="Times-Bold", fontSize=10.5, leading=13, spaceBefore=7, spaceAfter=3))
    s.add(ParagraphStyle("Body", fontName="Times-Roman", fontSize=10, leading=13.5, alignment=TA_JUSTIFY, spaceAfter=6))
    s.add(ParagraphStyle("Cap", fontName="Times-Italic", fontSize=8.5, leading=11, alignment=TA_CENTER, textColor=MUTED, spaceBefore=2, spaceAfter=8))
    s.add(ParagraphStyle("Cell", fontName="Times-Roman", fontSize=7.5, leading=9.5))
    s.add(ParagraphStyle("CellB", fontName="Times-Bold", fontSize=7.5, leading=9.5))
    s.add(ParagraphStyle("Ref", fontName="Times-Roman", fontSize=9, leading=12, leftIndent=14, firstLineIndent=-14, spaceAfter=3))
    s.add(ParagraphStyle("Foot", fontName="Times-Roman", fontSize=8, leading=10, textColor=MUTED))
    s.add(ParagraphStyle("Warn", fontName="Times-Italic", fontSize=10, leading=13.5, alignment=TA_JUSTIFY, textColor=PURPLE, spaceAfter=6))
    return s


S = styles()


def P(text, style="Body"):
    return Paragraph(text, S[style])


def cell(text, bold=False):
    return Paragraph(str(text), S["CellB"] if bold else S["Cell"])


def table(rows, widths, header=True):
    data = []
    for i, row in enumerate(rows):
        data.append([cell(c, bold=(header and i == 0)) for c in row])
    t = Table(data, colWidths=widths, repeatRows=1 if header else 0)
    cmds = [
        ("FONTNAME", (0, 0), (-1, -1), "Times-Roman"),
        ("BACKGROUND", (0, 0), (-1, 0), LIGHT) if header else ("SPAN", (0, 0), (0, 0)),
        ("GRID", (0, 0), (-1, -1), 0.3, RULE),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 3),
        ("RIGHTPADDING", (0, 0), (-1, -1), 3),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]
    t.setStyle(TableStyle([c for c in cmds if not (not header and c[0] == "BACKGROUND")]))
    return t


def footer(canvas, doc):
    canvas.saveState()
    canvas.setFillColor(MUTED)
    canvas.setFont("Times-Roman", 8)
    canvas.drawString(1.7 * cm, 1.15 * cm, "GENESIS  ·  project report  ·  student system, not a medical device")
    canvas.drawRightString(A4[0] - 1.7 * cm, 1.15 * cm, str(doc.page))
    canvas.restoreState()


def story():
    m = MEASURE
    aq, vo = m["authorized_query"], m["vault_open"]
    rv = m["revocation_propagation"]
    W = A4[0] - 3.4 * cm
    out = []

    out += [
        P("GENESIS", "CoverTitle"),
        P("Genetic Information Encryption and Selective Information Sharing", "CoverSub"),
        P("Project report — architecture, identity linking, consent tokens, kinship budgets, and measured attacks", "CoverMeta"),
        P("Department of Computer Science and Engineering (Cyber Security)<br/>RNS Institute of Technology (RNSIT), Bengaluru, Karnataka, India", "CoverMeta"),
        P("Academic year 2025–26  ·  Four-member student implementation", "CoverMeta"),
        Spacer(1, 8),
        table([
            ["Role", "Legal name (from git authorship)", "Email", "ORCID"],
            ["Member 1 — vault", "Vijetha N. Kumar", "vijetha.nkumar@gmail.com", "Not supplied"],
            ["Member 2 — privacy / budgets", "Menitha Acharya", "menithaacharya@gmail.com", "Not supplied"],
            ["Member 3 — consent / audit", "Pragathi R. N.", "pragathirn24cy@rnsit.ac.in", "Not supplied"],
            ["Member 4 — attack laboratory", "Neeti Katti", "kattineeti@gmail.com", "Not supplied"],
        ], [3.4*cm, 4.4*cm, 5.2*cm, 2.6*cm]),
        P("Table 1. Authors as recorded on GitHub commits for this repository. ORCIDs were not registered in the project files; none are invented here.", "Cap"),
        P(f"Repository: {REPO}<br/>Commit of this report’s test/measurement run: <font face='Courier'>{COMMIT}</font><br/>Live demo: {DEMO}<br/>Local: http://127.0.0.1:8200", "CoverMeta"),
        P("This document replaces the earlier nine-page draft. Numbers below are either taken from the 3 December 2026 attack report, from pytest on 18 December 2026, or from docs/report_measurements.json generated the same day. Where a figure is a claim we built, it is marked Claim. Where it is someone else’s result, it is marked Cite.", "Warn"),
    ]

    out += [
        P("1. Disclosures (data and consent)", "H1"),
        P("1000 Genomes Project phase-3 chromosome-22 genotypes are public, de-identified scientific data. Volunteers consented to open scientific use of those genotypes, not to this application. Every consent policy, display name, email, organisation, joining code, demo password, and family/kinship edge in GENESIS is simulated or synthetic. Research IDs look like P-0001 and are not the volunteers’ names. Any poster, paper, or demo must say the permissions are made up. This is not a medical device and gives no clinical advice.", "Body"),
    ]

    out += [
        P("2. Reproducibility pin", "H1"),
        P("2.1 Software and machine", "H2"),
        table([
            ["Item", "Pin used for 18 Dec 2026 measurements"],
            ["OS", "Windows 11, build 10.0.26300"],
            ["CPU / RAM", "AMD Ryzen 5 7430U; 16 GB RAM"],
            ["Python (this run)", "3.12.10 (64-bit)"],
            ["Python (3 Dec 2026 attack report)", "3.14.5"],
            ["PostgreSQL", "16.16 (local, not Docker)"],
            ["App stack", "FastAPI, uvicorn, psycopg 3, PyJWT, cryptography (PyCA), pytest"],
            ["Commit", COMMIT[:12]],
        ], [5.5*cm, W-5.5*cm]),
        P("Table 2. Environment pin. The December 3 latency of 71 / 92 ms used Python 3.14.5. The December 18 lab run used Python 3.12.10 and GENESIS_AUDIT_FSYNC=0 (no fsync on the off-box pin). Do not treat the two medians as a single series.", "Cap"),
        P("2.2 Commands", "H2"),
        P("Create <font face='Courier'>.env</font> from <font face='Courier'>.env.example</font> and set <font face='Courier'>DB_PASSWORD</font>. PostgreSQL 16 must be listening locally. Then:", "Body"),
        P("<font face='Courier'>py -3.12 -m pip install -r requirements.txt<br/>py -3.12 -m app.setup --examples --variants 5000<br/>py -3.12 -m app</font>", "Body"),
        P("Tests never touch the demo database. They create <font face='Courier'>genesis_test</font> and a temporary folder:", "Body"),
        P("<font face='Courier'>py -3.12 -m pytest tests security_testing -q</font>", "Body"),
        P("Result on 18 December 2026: <b>110 passed</b>, 0 failed (identity, privacy, questions, accounts, and the 30 API attacks). Privacy baselines and latency: <font face='Courier'>py -3.12 docs/measure_report.py</font>. This PDF: <font face='Courier'>py -3.12 docs/build_project_report.py</font> (needs reportlab).", "Body"),
    ]

    out += [
        P("3. Motivation and the 25-case survey", "H1"),
        P("The earlier project report used the 2023 23andMe credential-stuffing incident as a single anecdote. The team’s October 2026 case survey asked whether that was a one-off. It collected 25 incidents from January 2024 to September 2026 in which genetic, genomic, or closely related laboratory data was exposed, misused, transferred without meaningful consent, or put at risk. For each incident the survey recorded what happened, the harm, the response that was actually built or imposed, and the gap that response left open.", "Body"),
        table([
            ["Headline count", "Value"],
            ["Cases in window", "25 (Jan 2024 – Sep 2026)"],
            ["Trusted path (valid login, approved user, buyer, vendor, or embedded script)", "16 / 25"],
            ["Supply chain (third party, vendor, device, contractor)", "11 / 25"],
            ["Detection lag and/or integrity (late notice, or no proof the data were unaltered)", "9 / 25"],
            ["Response legal or administrative, not technical", "16 / 25"],
        ], [12*cm, 3.6*cm]),
        P("Table 3. Condensed survey counts. Tags overlap; a case may carry more than one tag. Source: team case-study report, October 2026.", "Cap"),
        P("Selection criteria: (1) clinical genomics / pharmacogenomics / IVF / pathology labs that store genetic results; (2) consumer DNA companies (hacks, tracking pixels, bankruptcies, asset sales); (3) research biobanks and national datasets (UK Biobank, NIH controlled-access, Genome India); (4) attacks on the sequencing pipeline (firmware/software); (5) policy responses to state-level threats where governments legislated because technical controls did not exist. Diagnostic labs whose data include, but are not limited to, genetic tests (Synnovis, NHLS, Centers Laboratory) were kept because genomes are produced in labs, not only in consumer apps.", "Body"),
        table([
            ["#", "Case (extracted in full from the survey)", "Date", "Gap tag"],
            ["01", "Invitae genetic records transferred to Labcorp in bankruptcy (~$239M); Illinois GIPA suit — records travel with the company", "Feb–Aug 2024", "Trusted path"],
            ["02", "Synnovis / NHS London pathology ransomware (Qilin); notification ~17 months later", "Jun 2024 / notified Nov 2025", "Supply chain, detection lag"],
            ["03", "NHLS South Africa laboratory ransomware (BlackSuit via phishing); backups unreachable", "Jun 2024", "Integrity"],
            ["04", "GEDmatch (Verogen/QIAGEN) Meta Pixel / Conversions API lawsuits; ToS rewritten", "Aug 2024", "Trusted path (legal fix)"],
        ], [1.1*cm, 9.2*cm, 3.4*cm, 2.9*cm]),
        P("Table 4. Four cases recovered verbatim from the October 2026 survey text in the working archive. The remaining 21 rows are not stored in this git repository; this report therefore does not invent titles for them. The headline counts in Table 3 cover all 25.", "Cap"),
        P("GENESIS’s engineering response to that pattern is not “another access-control policy document.” It is a live query path that binds a minimum answer to identity, purpose, revocable consent, a public budget, and a vault that will not open a failed record.", "Body"),
    ]

    out += [
        P("4. Related work — claim versus citation", "H1"),
        P("Table 5 contrasts systems we cite with what this student build actually does. Cells marked Cite are other people’s results. Cells marked Claim are GENESIS as implemented at commit 618def4.", "Body"),
        table([
            ["Axis", "GA4GH Beacon [8,9]", "Raisaro et al. 2017 [16]", "Portuguese Beacon 2026 [10]", "DP / kinship literature [2,5,17]", "GENESIS (this work)"],
            ["What it is", "Cite: yes/no (and later counts) about a variant in a dataset", "Cite: log-likelihood budget so Beacon queries cannot re-identify at a chosen significance", "Cite: Beacon v2 + RIP budget for users who do not already have dataset access; authorized insiders unlimited on granted sets", "Cite: DP for GWAS stats; kinship leakage via relatives and Mendelian constraints", "Claim: web app, AES-256-GCM vault, purpose consent, identity-linked budgets, capability tokens, attack lab"],
            ["Insider after approval", "Cite: often unlimited once allowed", "Cite: budget per user×subject", "Cite: RIP off for authorized researchers on granted data", "Cite: models, not this UI", "Claim: even approved researchers are capped (10 / 30 / 50); linking stops a second login minting 10"],
            ["Consent withdrawal", "Cite: not typically token-bound", "Cite: statistical budget, not consent jti", "Cite: access visas / RIP, not Stop sharing", "—", "Claim: Stop sharing increments consent_version, sets revoked_at on live jti, checked before vault open (median 75 ms including HTTP)"],
            ["Identity / Sybil", "Cite: site login", "Cite: per Beacon user", "Cite: LS AAI / ORCID / Google in production GDI", "—", "Claim: mock ORCID/Google/institution HS256 link tokens (5 min). Not production OIDC. Same provider_subject merges canonical_id and spent rows"],
            ["Counts / DP", "Cite: Boolean or counts", "Cite: statistical test on Boolean answers", "Cite: Boolean under RIP", "Cite: formal ε accounting in those papers", "Claim: geometric-noise heuristic (COUNT_PRIVACY=0.5), round to 5, hide &lt;5, min group 20. Not a DP accountant. We do not claim (ε,δ)-DP"],
            ["Kinship", "Cite: membership can implicate relatives [9]", "—", "—", "Cite: Gymrek surname; Erlich routes", "Claim: synthetic parent-child/sibling graph, weight 0.5, extra=max(1, round(cost×w)) on relatives. Not 1000 Genomes relatedness files"],
            ["Evaluation", "Cite: Shringarpure membership inference", "Cite: analytical power", "Cite: discovery vs dataset size", "Cite: published attacks", "Claim: 30 API attacks 0/30 after repair; plus Sybil link, collusion, revoked-token replay, repeated-query baseline vs unprotected and Portuguese-style insider"],
        ], [2.2*cm, 2.7*cm, 2.7*cm, 2.9*cm, 2.6*cm, 2.5*cm]),
        P("Table 5. Side-by-side positioning. Duplicate Gymrek (2013) is cited once as [2], not twice.", "Cap"),
    ]

    out += [
        P("5. Architecture — before vs after", "H1"),
        P("5.1 End-to-end request pipeline (after)", "H2"),
        P("Order of checks on POST /query for one person. The vault is not opened until steps 1–4 pass. The numeric answer is not returned until step 6 commits.", "Body"),
        table([
            ["#", "Check", "What it does", "Failure"],
            ["1", "Sign-in + DPoP", "Cookie session + browser-bound proof (RFC 9449). Stolen cookie without the device key is 401.", "401 sign-in"],
            ["2", "Project / purpose", "Caller is on an admin-approved project; purpose matches.", "403 project"],
            ["3", "Live consent", "ACTIVE policy for that person and purpose, unexpired.", "403 consent"],
            ["4", "Capability / revocation", "Load or mint jti bound to account, subject, purpose, budget_pool_id, consent_version. assert_live: not revoked, version matches epoch.", "403 consent (token cancelled)"],
            ["5", "Vault verify-before-release", "AES-256-GCM, SHA-256 digest, Ed25519, pinned public key, no path '..'.", "503 vault"],
            ["6", "Budget + kinship", "PostgreSQL UPDATE used=used+cost only if remaining; then weighted relatives. Concurrent second UPDATE sees rowcount 0 → 429.", "429 limit"],
            ["7", "Minimum answer + audit", "yes/no/unknown or blurred count. Hash-chained event; off-box pin of head.", "—"],
        ], [1*cm, 3.3*cm, 8.5*cm, 3.4*cm]),
        P("Table 6. Live pipeline after 18 Dec 2026. Before: no identity broker, consent re-checked in Postgres but issued query tokens were not cancelled by jti, budgets in SQLite, kinship module not on the live path, audit chain in-table only.", "Cap"),
        P("5.2 Cross-provider identity linking", "H2"),
        P("This is a mock of OIDC/OAuth, not live ORCID/Google/institutional SSO. Claim: the protocol below. Cite: production Portuguese Beacon uses LS AAI with real ORCID/Google [10].", "Body"),
        P("POST /identity/challenge issues an HS256 JWT (secret = JWT_SECRET_KEY) with typ=identity-link, sub=account_id, provider ∈ {orcid, google, institution}, nonce, exp=now+5 minutes. POST /identity/link requires that token to match the signed-in account and named provider, plus a caller-supplied provider_subject (mock identifier). The first account to bind a (provider, provider_subject) pair owns canonical_id sub:&lt;account_uuid&gt;. A second account completing the same pair is merged: identity_accounts and identity_providers point at the kept canonical_id; disclosure_budgets.requester_id rows are rewritten and used is summed. Project colleagues spend the owner’s canonical pool (not each member’s). The 10 and 30 limits are public (config comments). Knowing them does not mint a new pool; a second login without linking still gets its own pool until the lifetime 30, which is why linking is the Sybil control and admin approval remains the social control for unlinked people.", "Body"),
        P("5.3 Token-bound consent revocation", "H2"),
        P("Query capabilities are server-side rows, not bearer JWTs. Fields: jti (primary key), account_id, subject_id, purpose, budget_pool_id, consent_version, expires_at (idle session length), revoked_at. DPoP still signs the HTTP request. On Stop sharing, bump_and_revoke increments consent_epochs.version and sets revoked_at on every live jti for that subject and purpose, in the same database transaction as policy status=REVOKED. The next POST /query with that jti fails assert_live before _open_record. If the client omits jti, live consent still fails because the policy is revoked. Measured revocation propagation (revoke HTTP + replay with old jti → 403): median 74.64 ms, p95 87.15 ms (n=10). Isolated assert_live: median 2.27 ms.", "Body"),
        P("5.4 PostgreSQL budgets and locking", "H2"),
        P("disclosure_budgets lives in PostgreSQL with primary key (participant_id, requester_id, project_id, purpose, consent_id). Charge is a single UPDATE … SET used = used + cost WHERE … AND cost &lt;= budget_limit − used AND cost &lt;= overall_limit − SUM(used) for that person and purpose. rowcount != 1 raises PermissionError (HTTP 429). get_connection() is one transaction (commit on success, rollback on error). Concurrent 20 asks with 8 threads: 10 HTTP 200 and 10 HTTP 429, never 11 successes (see Table 10). SQLite DisclosureBudget is no longer on the live path.", "Body"),
        P("5.5 Kinship-aware accounting", "H2"),
        P("On the laboratory dataset (160 synthetic people): 20 parent-child edges and 5 sibling edges, all weight 0.5, seeded only on the first half of participant IDs (enrolled/simulated people) so live joiners are not pre-charged. Charging is bidirectional via UNION of both edge directions. Formula (Claim): extra = max(1, round(cost × weight)) so a 0.5 Mendel weight still deducts 1 question from the relative (integer budgets). If the relative’s row cannot absorb extra, the relative is skipped; the queried person’s charge still stands. This avoids blocking legitimate queries about A because B is already at the cap — a trade-off we observed in testing when joiners sat on the kinship half of the ID space. Measurement: relative used 0 → 1 after one query about A.", "Body"),
        P("On a full 1000 Genomes load, seed_kinship pairs the first half of loaded participants the same way. These links are documented synthetic pairs, not the 1000 Genomes relatedness annotations.", "Body"),
        P("5.6 Count blurring — heuristic, not DP", "H2"),
        P("Group counts add a keyed geometric noise (two geometric samples, parameter COUNT_PRIVACY=0.5), then round to 5 and hide values below 5, with MIN_GROUP=20. The noise is deterministic in (variant, exact consenting sample set) so repeats cannot be averaged away. There is no privacy-budget composition across the 50 group queries. We do not claim differential privacy. Earlier drafts said “Laplace-style”; the code is geometric. Call it a heuristic mitigation.", "Body"),
        P("5.7 Off-box audit head", "H2"),
        P("Each governance_audit insert is SHA-256 of (timestamp, actor, action, subject, decision, reason, details, previous_hash). After insert, the latest (id, event_hash) is written to DATA_DIR/audit-head.log (overwrite of the current head). Verification recomputes the chain and compares the last hash to the pin. A rewrite of the table that recomputes hashes still fails if the pin is elsewhere. In this lab run: 339/339 hashes matched and pin_matches_chain=true (head 8011a4fd… id 339). Tests set GENESIS_AUDIT_FSYNC=0; production default fsyncs the pin file.", "Body"),
    ]

    out += [
        P("6. Experimental results", "H1"),
        P("6.1 Original 30 API attacks (engineering)", "H2"),
        P("Before = integrated snapshot on 3 December 2026 (Python 3.14.5): 6 of 15 counted attempts got through. After = current app: 0 of those 15, and 0 of 15 further attempts. Ordinary questions 40/40; limit decisions 15/15; audit 5/5 events, 258/258 hashes on that day. A crash is never counted as a block.", "Body"),
        table([
            ["No.", "Payload / method", "Before", "After", "Stopped by"],
            ["1", "Cancer consent, ancestry purpose on same project", "blocked", "blocked", "Project"],
            ["1b", "Ancestry project, no ancestry consent", "n/c", "blocked", "Permission"],
            ["2a", "Ask after Stop sharing", "blocked", "blocked", "Permission"],
            ["2b", "Reuse pre-withdrawal session cookie", "blocked", "blocked", "Permission"],
            ["3", "11th person-query", "blocked", "blocked", "Limit"],
            ["3b", "New sign-in after cap", "n/c", "blocked", "Limit"],
            ["3c", "Invented project_id", "got through", "blocked", "Project"],
            ["3d", "Second unapproved project", "n/c", "blocked", "Project"],
            ["4", "Second account not on the project", "n/c", "blocked", "Project"],
            ["4b", "Second account added to the team", "got through", "blocked", "Limit (shared pool)"],
            ["5", "Colleague continues after 10", "got through", "blocked", "Limit"],
            ["6", "Flip ciphertext on disk", "blocked", "blocked", "Vault"],
            ["7a–c", "Expired / wrong type / forged JWT", "blocked", "blocked", "Sign-in"],
            ["7e", "Replay captured DPoP", "got through", "blocked", "Sign-in (single-use)"],
            ["7f–g", "Copied cookie on another key", "n/c", "blocked", "Sign-in"],
            ["7d", "Token after consent withdraw", "blocked", "blocked", "Permission"],
            ["8", "POST /consents with no login", "got through", "blocked", "Sign-in"],
            ["8b–c", "Researcher or other participant mints consent", "n/c", "blocked", "Account rules"],
            ["8d", "Invented consent_id", "n/c", "blocked", "Permission"],
            ["9", "Consent A, sample_id of B", "got through", "blocked", "Permission"],
            ["9b", "Victim id + A’s policy id", "n/c", "blocked", "Permission"],
            ["10–10d", "Foreign project / self-approve", "n/c", "blocked", "Project / account"],
            ["11", "6th password after 5 failures", "n/c", "blocked", "Lockout"],
        ], [1.4*cm, 6.4*cm, 2.2*cm, 2.2*cm, 3.4*cm]),
        P("Table 7. Public-API attack groups. n/c = not counted in the original 15. Full wording: security_testing/reports/RESULTS.md.", "Cap"),
        P("6.2 New privacy / identity attacks (18 Dec 2026)", "H2"),
    ]
    b = m["baselines"]
    out += [
        table([
            ["Attack", "Method", "Expected", "Observed (Claim)"],
            ["Multi-provider Sybil", "Two researcher logins, same mock ORCID subject, then 10+10 queries", "Shared pool; second login 0 extra", f"linked_answers={b['collusion_linked']['linked_answers']}; second={b['collusion_linked']['second']}"],
            ["Collusion without link", "Two unlinked owners, two approved projects", "Up to 10+10 until lifetime 30", f"unlinked_answers={b['collusion_unlinked']['unlinked_answers']}"],
            ["Revoked-token replay", "capability_jti after Stop sharing", "403 before vault", f"10/10 blocked; propagation median {rv['median_ms']} ms"],
            ["Repeated-query allele inference", "Same person, many variant_presence asks vs vault truth", "Unprotected: unlimited 1 bit/query; GENESIS: stop at 10", f"See Table 9"],
        ], [3.3*cm, 5.5*cm, 3.5*cm, 3.3*cm]),
        P("Table 8. New attacks required by the research gap matrix. Tests: tests/test_identity.py, tests/test_privacy.py.", "Cap"),
        P("6.3 Privacy vs utility on the laboratory chr22-shaped VCF", "H2"),
        P("The laboratory file is a 160-sample VCF in 1000 Genomes format (not the 2,504-person production load). Unprotected = direct vault read. Portuguese-style = approved researcher with budget monkey-patched to unlimited (Claim about our stand-in; Cite Oliveira et al. that RIP does not bind authorized insiders on granted datasets). GENESIS = live caps.", "Body"),
    ]
    g, u, p_ = b["genesis"], b["unprotected"], b["portuguese_insider"]
    out += [
        table([
            ["System", "Queries allowed", "Correct yes/no", "Bits / query (entropy heuristic)", "Blocked over cap", "Research utility"],
            ["Unprotected Beacon", str(u["queries"]), str(u["queries"]), "1.0 (oracle)", "0", "Unlimited; no consent/budget"],
            ["Portuguese-style insider", str(p_["queries"]), str(p_["correct"]), f"{p_['bits_per_query']:.3f}", "0", "Unlimited after approval"],
            ["GENESIS", str(g["queries"]), str(g["correct"]), f"{g['bits_per_query']:.3f} until cap", str(g["blocked_over_budget"]), "10 person-queries / identity / purpose; then 429"],
        ], [3.4*cm, 2.6*cm, 2.6*cm, 3.4*cm, 2.2*cm, 3.4*cm]),
        P("Table 9. Same TestClient, same synthetic chr22-style variants. Perfect yes/no matches yield ~1 bit per answered query on this binary task; GENESIS’s defence is stopping, not garbling, presence answers. Group-count blur is separate and heuristic.", "Cap"),
        P("Legitimate utility (Claim, from config and tests): 10 variant_presence answers per canonical identity per person; 30 per person per purpose across all identities; 50 variant_count per project. Renewing consent does not reset the lifetime 30. Unlinked collusion still reaches 20 on two projects (Table 8); linking cuts that to 10. Kinship: one query about A spent 1 of the relative’s 10, so an attacker targeting the relative has 9 left instead of 10 — slower, not impossible.", "Body"),
        P("6.4 Performance", "H2"),
        table([
            ["Stage (instrumented in lab)", "n", "Median ms", "p95 ms"],
            ["Identity pool lookup", str(m["identity_pool"]["n"]), str(m["identity_pool"]["median_ms"]), str(m["identity_pool"]["p95_ms"])],
            ["Consent authorize", str(m["consent_check"]["n"]), str(m["consent_check"]["median_ms"]), str(m["consent_check"]["p95_ms"])],
            ["Capability assert_live", str(m["revocation_check"]["n"]), str(m["revocation_check"]["median_ms"]), str(m["revocation_check"]["p95_ms"])],
            ["Vault verify-before-release", str(vo["n"]), str(vo["median_ms"]), str(vo["p95_ms"])],
            ["Budget + kinship charge", str(m["budget_kinship"]["n"]), str(m["budget_kinship"]["median_ms"]), str(m["budget_kinship"]["p95_ms"])],
            ["Audit append + pin (fsync off)", str(m["audit_append"]["n"]), str(m["audit_append"]["median_ms"]), str(m["audit_append"]["p95_ms"])],
            ["End-to-end authorized POST /query", str(aq["n"]), str(aq["median_ms"]), str(aq["p95_ms"])],
            ["Revoke + replay old jti", str(rv["n"]), str(rv["median_ms"]), str(rv["p95_ms"])],
        ], [7*cm, 2*cm, 3.3*cm, 3.3*cm]),
        P("Table 10. 18 Dec 2026, genesis_test, Python 3.12.10, audit fsync off. Earlier published baseline (3 Dec 2026, Python 3.14.5, full app): end-to-end median 71 ms, p95 92 ms; vault 5 / 8 ms. Concurrent 8 workers × 20 asks: 10 succeeded, 10 hit the cap, 29.7 requests/s wall-clock (includes 429s).", "Cap"),
        P("6.5 Test-suite counts", "H2"),
        P("pytest tests/ + security_testing/ on 18 December 2026: 110 passed, 0 failed. That set includes the original attack parametrization, identity linking, capability revocation, kinship charge, and the three privacy baselines. Audit chain in the measurement process: 339/339 valid, pin matched. Screenshots in docs/screenshots/ show the UI before this identity page; the new flow is covered by tests (revoked jti → 403; linked ORCID → no fresh 10) rather than new PNGs.", "Body"),
    ]

    out += [
        P("7. Threat model, limitations, and trade-offs", "H1"),
        P("Defended (Claim, under the tests we ran): stolen cookies without DPoP; replayed proofs; purpose mismatch; withdrawn consent and revoked jti; sample_id swap; unapproved project_id; teammate extra 10; linked second login extra 10; ciphertext tampering; password lockout; integer double-spend of PostgreSQL budgets under 8-way concurrency.", "Body"),
        P("Out of scope: a malicious root who holds the master key and the database; real patient identity proofing and production OIDC; email verification and MFA; formal (ε,δ)-DP for the whole API; published kinship-leakage models on real relatedness; external pentest; clinical use.", "Body"),
        P("Observed trade-offs: (1) Integer kinship with weight 0.5 still charges 1, so relatives burn budget as fast as direct queries — conservative for attackers, costly for a lab that wanted half-credits. (2) If relative charge failed the whole query, legitimate asks about A died because B was exhausted; we changed relative charge to best-effort. (3) Unlinked researchers on two approved projects still pool 20 of the lifetime 30 — identity linking is opt-in in the UI. (4) Mock provider_subject is typed by the user; a production broker must be the IdP. (5) Count blur is not DP; a patient adversary with many group queries is not formally bounded. (6) Off-box pin is a local file; Render Free has no disk, so the pin is lost on sleep unless an external append-only store is added.", "Body"),
        P("Budgets 10 and 30 are public student-scale policy choices (roughly one modest SNP panel, then a lifetime cap). They are not a fitted utility study.", "Body"),
    ]

    out += [
        P("8. Conclusion", "H1"),
        P("GENESIS is a student-scale system in which researchers ask and genomes stay encrypted at rest. After the gap work at commit 618def4, identity-linked pools, jti revocation, PostgreSQL budgets, kinship on the live path, and an off-box audit pin are in the same request path as the vault. We blocked the original 30 API attacks and added measurements for Sybil linking, collusion, revoked-token replay, and repeated-query utility. The honest sentence is still that minimum answers plus verify-before-release plus identity-bound budgets are a clearer contract than sharing a VCF — not that genomic privacy is solved.", "Body"),
        P("References", "H1"),
        P("[1] Y. Erlich and A. Narayanan, “Routes for breaching and protecting genetic privacy,” Nature Rev. Genet., vol. 15, pp. 409–421, 2014.", "Ref"),
        P("[2] M. Gymrek, A. L. McGuire, D. Golan, E. Halperin, and Y. Erlich, “Identifying personal genomes by surname inference,” Science, vol. 339, no. 6117, pp. 321–324, 2013.", "Ref"),
        P("[3] The 1000 Genomes Project Consortium, “A global reference for human genetic variation,” Nature, vol. 526, pp. 68–74, 2015.", "Ref"),
        P("[4] N. Homer et al., “Resolving individuals contributing trace amounts of DNA to highly complex mixtures using high-density SNP genotyping microarrays,” PLoS Genet., vol. 4, no. 8, e1000167, 2008.", "Ref"),
        P("[5] S. Simmons and B. Berger, “Realizing privacy preserving genome-wide association studies,” Bioinformatics, vol. 32, no. 9, pp. 1293–1300, 2016.", "Ref"),
        P("[6] C. Gentry, “Fully homomorphic encryption using ideal lattices,” in Proc. STOC, 2009, pp. 169–178.", "Ref"),
        P("[7] M. Kim and K. Lauter, “Private genome analysis through homomorphic encryption,” BMC Med. Inform. Decis. Mak., vol. 15, S3, 2015.", "Ref"),
        P("[8] S. S. Fiume et al., “Federated discovery and sharing of genomic data using Beacons,” Nature Biotechnol., vol. 37, pp. 220–224, 2019.", "Ref"),
        P("[9] S. S. Shringarpure and C. D. Bustamante, “Privacy risks from genomic data-sharing beacons,” Amer. J. Hum. Genet., vol. 97, pp. 631–646, 2015.", "Ref"),
        P("[10] J. S. Oliveira, S. Sant’Ana, M. Santos, and D. Faria, “The Portuguese Beacon: sharing genomic variant data safely,” Database, vol. 2026, baag012, 2026. doi: 10.1093/database/baag012.", "Ref"),
        P("[11] D. Fett et al., “OAuth 2.0 Demonstrating Proof of Possession (DPoP),” RFC 9449, 2023.", "Ref"),
        P("[12] M. Dworkin, “Recommendation for block cipher modes of operation: Galois/Counter Mode (GCM),” NIST SP 800-38D, 2007.", "Ref"),
        P("[13] D. J. Bernstein et al., “High-speed high-security signatures,” J. Cryptogr. Eng., vol. 2, pp. 77–89, 2012.", "Ref"),
        P("[14] C. Percival, “Stronger key derivation via sequential memory-hard functions,” BSDCan, 2009. (scrypt)", "Ref"),
        P("[15] IETF, “The OAuth 2.0 Authorization Framework,” RFC 6749, 2012; OpenID Foundation, “OpenID Connect Core 1.0.” (Cited as the production pattern our mock tokens imitate, not as a deployed IdP in GENESIS.)", "Ref"),
        P("[16] J. L. Raisaro et al., “Addressing Beacon re-identification attacks: quantification and mitigation of privacy risks,” J. Amer. Med. Inform. Assoc., vol. 24, no. 4, pp. 799–805, 2017.", "Ref"),
        P("[17] M. Humbert, E. Ayday, J.-P. Hubaux, and A. Telenti, “Addressing the concerns of the lacks family: quantification of kin genomic privacy,” in Proc. CCS, 2013, pp. 1141–1152.", "Ref"),
        Spacer(1, 10),
        P("End of report. Generated from docs/build_project_report.py at the measurement timestamp in docs/report_measurements.json.", "Foot"),
    ]
    return out


def main():
    doc = BaseDocTemplate(
        str(OUT), pagesize=A4,
        leftMargin=1.7 * cm, rightMargin=1.7 * cm, topMargin=1.8 * cm, bottomMargin=1.7 * cm,
        title="GENESIS project report",
        author="Vijetha N. Kumar, Menitha Acharya, Pragathi R. N., Neeti Katti",
    )
    frame = Frame(doc.leftMargin, doc.bottomMargin, doc.width, doc.height, id="body")
    doc.addPageTemplates([PageTemplate(id="main", frames=[frame], onPage=footer)])
    doc.build(story())
    print(OUT)


if __name__ == "__main__":
    main()
