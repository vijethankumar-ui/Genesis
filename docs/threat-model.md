# GENESIS threat model and claims (T1)

Student system, not a medical device. 1000 Genomes phase-3 genotypes are public and de-identified. Consents, display names, and family graphs in the application are simulated.

## Security property (intended bound)

Let \(B_{\text{id}} = 10\) (per canonical identity, per participant, per purpose) and \(B_{\text{life}} = 30\) (per participant, per purpose, all identities). A **variant fact** is one `variant_presence` answer (`true` / `false` / `unknown`) about one participant.

**Property S.** For a fixed participant \(p\) and purpose \(u\):

1. The number of successful `variant_presence` disclosures about \(p\) for \(u\) is at most \(B_{\text{life}}\), summed across all researcher identities, projects, concurrent requests, and (when kinship charging is on) weighted relative charges.
2. Under identity linking, \(k\) logins that complete the same provider subject share one pool of size \(B_{\text{id}}\) (and still sit inside \(B_{\text{life}}\)).
3. After consent for \((p, u)\) is withdrawn, no further successful disclosure about \(p\) for \(u\) occurs: live capability `jti` values are revoked and the vault is not opened for that pair.

Group `variant_count` answers are **not** covered by S. They are a separate cap of 50 per project plus a geometric-noise **heuristic** (not \((\varepsilon,\delta)\)-DP). See T3.

## Adversary

- **A1.** One or more *approved* researchers (admin has accepted the account and at least one project).
- **A2.** Up to \(k\) application identities (email accounts / mock IdP subjects) controlled by the attacker.
- **A3.** Up to \(m\) colluding real people, each of whom may hold unlinked identities unless they complete identity linking.
- **A4.** Adaptive choice of participant, variant, project, and query type, including concurrency.
- **A5.** Network attacker who can steal cookies but not the browser DPoP key (in-scope for DPoP tests, out of scope for TLS-level attacks).

The attacker may know \(B_{\text{id}}\) and \(B_{\text{life}}\) exactly. Secrecy of the threshold is not a defence.

## Out of scope (aligned with the project report)

- Malicious server root holding the AES master key and PostgreSQL.
- Production OIDC/ORCID/Google (the broker is a mock HS256 token).
- Real patient identity proofing, email verification, MFA.
- Formal \((\varepsilon,\delta)\)-DP for the whole API.
- Published 1000 Genomes relatedness files unless a `--pedigree-file` is supplied.
- External penetration testing, ZAP, Docker-based labs.
- Clinical use.

## Heuristic count blurring (T3) — not DP

`question_service._blur` adds keyed geometric noise (`COUNT_PRIVACY=0.5`), then rounds to 5 and hides values below 5, with `MIN_GROUP=20`. Repeating the same group cannot average the noise away. Groups that differ by one person get an unrelated draw, so **exact ±1 differencing is not reliable**, but published rounded values **can still change** when one person is added or removed. That is leakage of a heuristic, not a privacy budget.

Observed in tests:

- `tests/test_count_blur_differencing.py` (T3): one-person overlap; leak rate of published integers is in \((0,1)\), never a DP claim.
- `security_testing/test_attacks.py::test_comparing_counts_doesnt_give_one_person_away`: 24 consent-toggle trials; an exact count would leak carriers; the test only requires ≤20/24 correct “it dropped” guesses — i.e. the heuristic may still help an attacker well above chance.

## Claims table

| Claim ID | Exact wording | Evidence | Experiment / test ID |
|---|---|---|---|
| C-S1 | GENESIS **bounds** successful `variant_presence` disclosures about one person and purpose by \(B_{\text{life}}=30\) across unlinked identities and projects. | PostgreSQL `UPDATE … AND cost ≤ overall − SUM(used)`; concurrent 10/10 split; tests | `tests/test_questions.py::test_all_projects_together_share_one_limit`; T7 policy (b) |
| C-S2 | GENESIS **bounds** one canonical identity (and its project team) to \(B_{\text{id}}=10\) presence answers about one person. | Same `UPDATE` on `(participant, requester=canonical, purpose)` | `tests/test_questions.py::test_a_team_shares_ten_questions_about_one_person`; T7 policy (d) |
| C-S3 | Linking two logins to the same mock provider subject **bounds** them to one spent pool (second login does not mint +10). | `identity_service.link` merge; measured `second=0` | `tests/test_privacy.py::test_linked_accounts_cannot_mint_a_fresh_allowance`; T7 |
| C-S4 | Unlinked identities on two approved projects are **bounded** only by \(B_{\text{life}}\), not by \(B_{\text{id}}\) once each (they can pool \(10+10\)). | Same tests, unlinked | `tests/test_privacy.py::test_unlinked_accounts_can_pool_until_the_lifetime_cap`; T7 policy (b) |
| C-S5 | After `Stop sharing`, presenting the old `jti` **bounds** further disclosure to zero (403 before vault open). | `bump_and_revoke` + `assert_live` | `tests/test_identity.py::test_withdrawing_consent_cancels_the_issued_query_token`; T14 revocation timing |
| C-S6 | Concurrent requests **bound** successes to the remaining integer cap (no 11th yes). | `rowcount==1` charge | `tests/test_questions.py::test_twenty_questions_at_once_still_give_ten_answers`; T14 conc=8 |
| C-K1 | With scaled credits (10× so weight 0.5 charges 5), kinship-on **bounds** parent-SNP queries by the child’s remaining credits (20 at half-credit vs 30 lifetime-style on the parent when charging is off). Production still rounds 0.5 to 1. | T8 JSON | T8 `docs/eval_leakage.py` |
| C-U1 | Under the 10/30/50 caps, the three scripted research tasks complete a measured number of people/queries; group published counts have a measured absolute error vs exact. | Simulation on loaded matrix | T9 `docs/eval_utility.py` |
| C-L1 | Greedy common SNPs uniquely identify a measured fraction of the loaded cohort at \(k=10\) and \(k=30\). This **critiques** those caps with data; it does not prove they are optimal. | Loaded VCF or synthetic fallback | T8 |
| C-B1 | A Raisaro-style log-LR halt at \(\tau=3\) nats uses fewer or more queries than GENESIS’s cap of 10, on the same matrix; **approved_users_unlimited** is a separate policy label, not Oliveira et al. | Same queries | T10 `docs/eval_baselines.py` |
| C-T3 | Count blurring **does not bound** one-person differencing in the DP sense; it is a heuristic. | T3 test + consent-toggle test | `tests/test_count_blur_differencing.py` |
| C-C13 | Case-survey coverage is **covered / 25**, with placeholders unnamed. | CSV | T13 `docs/eval_coverage.py` |
| C-P | Stage and end-to-end latency (median, p95, p99) and concurrency 1/8/32 are those in `docs/report_measurements.json` for the recorded commit and `GENESIS_AUDIT_FSYNC`. | Measurement script | T14 `docs/measure_report.py` |

Wording uses **bounds** where the evidence is a numeric cap or a measured halt. It does not say the system “resists” membership inference in general.
