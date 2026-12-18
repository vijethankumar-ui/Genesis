# GENESIS: Genetic Information Encryption and Selective Information Sharing for Privacy-Preserving Genomic Queries

Vijetha N. Kumar and team (replace Member 2–4 with legal names before submission)

Student team, GENESIS project. Email: vijetha.nkumar@gmail.com

## Abstract

Sharing genomic data enables biomedical discovery but also creates lasting privacy risk: a genome is unique, inherited, and identifying for relatives. GENESIS (Genetic Information Encryption and Selective Information Sharing) is a student-built web system that lets an approved researcher ask one question about a stored genome without browsing or downloading the sequence. Genotypes from the public 1000 Genomes Project (phase 3, chromosome 22) are stored in an AES-256-GCM vault, integrity-checked with SHA-256, and signed with Ed25519. A record is released only after cryptographic verification. Participants grant time-bounded consent by research purpose. Query sessions issue short-lived capability tokens bound to subject, purpose, budget pool, and consent version; withdrawing consent increments that version and revokes issued token IDs before the vault may open. Researcher logins can be linked across mock ORCID, Google, and institutional providers to one canonical identity that owns the budget pool, so a second account does not mint a fresh allowance. Disclosure limits (10 questions per identity per person, 30 per person per purpose) are public; defence is identity binding, not a hidden threshold. Group counts use a geometric-noise heuristic, rounding, and suppression below five (not a formal differential-privacy accountant). An adversarial laboratory of 30 public-API attacks plus privacy-specific repeated-query, collusion, and kinship measurements is reported. GENESIS is a demonstration, not a clinical system.

**Keywords**—genomic privacy, AES-256-GCM, Ed25519, consent, disclosure budget, DPoP, identity linking, audit log, 1000 Genomes

## I. Introduction

Genomic datasets are unusually sensitive. A sequence is both a medical object and a lifelong identifier. It implicates biological relatives who never enrolled [1], [2]. Open archives such as the 1000 Genomes Project showed that large-scale sharing is scientifically valuable [3]. They also showed that “anonymous” genotypes can still be linked to identity when other data exist [4]. Hospitals and research groups therefore need a way to answer a narrow question without handing over a file.

A case survey of 25 incidents from January 2024 to September 2026 (clinical genetics, consumer DNA, biobanks, sequencing-pipeline flaws, and policy responses) found the same pattern: data often left control through a trusted path (valid login, approved user, buyer, vendor, or embedded script), and 16 of 25 responses were legal or administrative rather than technical. GENESIS is a student-scale attempt to put purpose, consent, identity, and a minimum answer on the query path itself.

GENESIS is a four-person student system that keeps encrypted genotypes on a server the researcher never browses. A researcher who is on an approved project may ask whether one participant carries a named variant, or how many consenting people in the cohort carry it. The genome itself never leaves the vault. The participant can see every question and can stop sharing at once.

This paper reports the design, the cryptographic vault, selective disclosure with budgets and kinship weighting, consent with token-bound revocation, identity linking for Sybil resistance, a hash-chained and file-pinned audit log, and an attack laboratory run through the public API. We use only public 1000 Genomes genotypes. Consent records in the demonstration are simulated and must be labelled as such in any presentation.

## II. Related Work

Homer et al. showed that an individual can be identified in a mixture from allele frequencies [4]. Gymrek et al. re-identified 1000 Genomes participants via surname inference from Y-STR profiles [2]. Differential privacy has been proposed for genomic statistics [5], and cryptographic protocols (homomorphic encryption, secure multiparty computation, trusted execution) can compute on encrypted genotypes [6], [7]. Those protocols are strong but heavy for a course project. Beacon-style APIs answer yes/no about a variant in a dataset [8]; beacons still leak membership if queried without rate limits [9].

The Portuguese Beacon (2026) adds a re-identification prevention (RIP) budget for users who do not already have access to a controlled dataset, while authorized insiders retain unlimited queries on datasets they may already see [10]. GENESIS takes the opposite insider stance: even an approved researcher is capped, consent-bound, and identity-linked, so “being on the project” is not an unlimited oracle.

GENESIS sits between a beacon and a full computation service. It stores real genotypes under authenticated encryption, answers one variant at a time, binds answers to consent and a budget owned by a canonical identity, and measures whether the public API holds up under scripted attacks and simple inference workloads. It does not claim cryptographic privacy against a curious server operator who holds the keys.

## III. System Overview

### A. Roles

Three roles use the same web application. Participants set yes or no and an end date for each research purpose (cancer, medicine response, liver and kidney health, ancestry) and read the questions asked about them. Researchers propose a project; after an admin approves it they may query one person or a group count, only for people who consented to that purpose. Admins approve researchers and projects, issue joining codes that bind an account to a research ID such as P-0042, and inspect the audit log. Admins cannot run genomic questions or read answers.

### B. Question path

Every question is checked in a fixed order: (1) sign-in, (2) approved project and purpose, (3) live consent and a live capability token, (4) vault verify-before-release, (5) remaining disclosure budget (including Mendel-weighted kinship charges), (6) a minimum answer (yes, no, unknown, or a blurred rounded count). A refusal names the check that stopped it. The decision is appended to the audit chain.

### C. Architecture

The stack is Python 3.11+, FastAPI, PostgreSQL 15+, and a file vault. The browser holds an ECDSA P-256 key that cannot be exported; each HTTP request carries a DPoP-style proof (RFC 9449) so a stolen cookie is not enough [11]. Sessions last eight hours or 30 minutes idle. Passwords use scrypt. The public demonstration is intended to run as one process with HTTPS, Postgres, and a disk (Render). Local development binds to 127.0.0.1:8200. Disclosure budgets live in PostgreSQL with the rest of the application state.

## IV. Cryptographic Vault

Member 1 implemented an on-disk vault. Each genotype record is encrypted with AES-256-GCM using a 256-bit master key. Associated data bind the record identifier to the ciphertext so a swapped file fails authentication. SHA-256 hashes the canonical plaintext. Ed25519 signs a payload that includes the digest and the signer key identifier, so a signature cannot be transplanted onto another key. Keys are loaded from files; a pinned trusted public key must match. Record identifiers reject path characters and “..”.

Verify-before-release is mandatory: the vault decrypts and checks the MAC, digest, and signature before any application code sees genotypes. A tampered file returns a lock error (HTTP 503 in the API) and is not repaired in place. Envelope and provenance writes are flushed and fsynced. A provenance log records store and release events. The vault does not decide consent; callers must authorize first. Automated tests cover store, verify, release, key pinning, and traversal.

## V. Selective Disclosure and Privacy

Member 2’s privacy engine answers only `variant_presence` for one participant and `variant_count` for a consenting group. Presence returns yes, no, or unknown. Counts add a geometric-noise heuristic (parameter 0.5), round to steps of 5, hide values below 5, and require at least 20 consenting people. This is **not** a formal differential-privacy accountant across the 50 group queries; it is a repeatable blur so one extra person does not produce a stable differencing signal. People who did not agree to the purpose are not counted.

Disclosure budgets are persistent PostgreSQL rows. One canonical identity pool shares 10 questions about each person. All pools together share 30 questions about each person for one purpose, for good; renewing consent does not reset that lifetime cap. A project may ask 50 group questions. The numbers 10 and 30 are public student-scale policy choices (roughly one modest SNP panel, then a lifetime cap so several projects cannot stack 10s forever). They are not a fitted utility study. Knowing the threshold does not grant extra queries.

Researcher accounts link through short-lived signed tokens to mock ORCID, Google, or institutional subjects. Two logins that complete the same provider subject merge into one canonical identifier and one spent pool. Project colleagues spend the owner’s pool.

Familial exposure is on the live path. A documented synthetic parent-child and sibling graph (Mendel weight 0.5) is seeded over a subset of loaded participants. Querying person A deducts a weighted unit from listed relatives’ remaining budgets, so an attacker inferring a relative’s genotype exhausts both accounts faster than when kinship charging is off.

Invalid queries are rejected before the budget is charged.

## VI. Consent, Tokens, and Governance

Member 3’s layer stores purpose-specific policies with expiry. Only the signed-in participant can create or withdraw their own permission. Researchers and other participants cannot mint consent for someone else. An admin-approved project is the only channel for queries.

When a researcher asks, the server issues or reuses a short-lived capability (`jti`) tying account, subject, purpose, budget pool, and `consent_version`. Stop sharing increments the epoch and marks every live `jti` for that person and purpose revoked. The revocation list is checked before the vault opens. Presenting a revoked `jti` is refused even if the token has not expired. Answers already given are not recalled.

The audit log is append-only. Each row’s SHA-256 hash covers timestamp, actor, action, subject, decision, reason, details, and the previous hash, forming a chain. After each insert the latest head hash is appended to a file outside the table (`audit-head.log`). An admin can recompute the chain and compare it to the pin. An operator who rewrites the whole table still has to match the off-box pin.

## VII. Adversarial Evaluation

Member 4’s laboratory drives the public API with a synthetic browser that signs DPoP proofs. Attacks run against a throwaway database and made-up genomes, never the demo vault. Each attack first sends a legitimate request that must succeed, so a broken build cannot look like a defence. A crash is not counted as a block.

An earlier integrated snapshot let 6 of 15 attacks through (forged consent, sample mix-up, fresh project names as extra budget, extra accounts, replay of a captured request). After the repairs, 0 of those 15 succeeded, and 0 of 15 further attacks succeeded. Ordinary questions answered correctly: 40 of 40. Budget-limit decisions: 15 of 15. Audit events: 5 of 5 logged; 258 of 258 hashes matched. Median question time 71 ms (95th percentile 92 ms); median safe record open 5 ms (95th percentile 8 ms). Measured 3 December 2026.

Privacy-specific tests add three metrics: (1) attacks blocked (engineering suite), (2) information leaked (attacker accuracy / bits before the cap), (3) research utility (legitimate variant queries that succeed before the cap). Baselines: an unprotected Beacon (vault read, unlimited), a Portuguese-style insider (approved, unlimited), and GENESIS (capped). Account-duplication tests show two unlinked owners can still pool up to the lifetime 30, while ORCID-linked owners cannot mint a second 10. Kinship tests show a query about A increments the relative’s used budget.

## VIII. Implementation and Data

The user interface is a single-page app (JavaScript modules, Nunito typeface). Demo accounts can be started with Use it; passwords are not displayed. Setup loads 2,504 anonymous people and about 4,932 sites on chromosome 22 from 1000 Genomes phase 3 (214 MB compressed VCF) [3]. Eight well-known variants (including COMT rs4680, PNPLA3 rs738409, APOL1 G1, CYP2D6) are always included; other common sites are sampled along the chromosome. Full chromosome 22 would be about 1.1 million sites and tens of gigabytes encrypted, which is out of scope. 2,400 people receive simulated random consents; 104 slots are reserved for live joining codes.

Software: FastAPI, uvicorn, psycopg 3, PyJWT, cryptography (PyCA), pytest. Tests use database `genesis_test` and a temporary directory. Secrets (`.env`, keys, VCF, `sign-in.txt`) are gitignored. The GitHub repository is https://github.com/vijethankumar-ui/Genesis . Live demo: https://genesis-l9cd.onrender.com .

## IX. Results

Functionally, the four member modules operate as one application: vault, budgets, consent, identity, and the attack suite share the same question path. Security tests and application tests run with pytest against PostgreSQL.

Honest negative results matter. Passing 30 invented engineering attacks does not prove there are no others. Researchers on different unlinked identities can still obtain up to 30 answers about one person for one purpose. Blurred counts make differencing harder, not impossible; we do not claim DP. Anyone with the server and master key can decrypt the vault. Kinship graphs here are synthetic, not the published 1000 Genomes relatedness annotations.

## X. Ethics, Limitations, and Future Work

This is not a medical device and gives no clinical advice. 1000 Genomes volunteers consented to open scientific use of de-identified genotypes, not to this application’s simulated permissions [3]. Any paper, poster, or demo must say the permissions are made up. Deployment for real patients would need ethics review, legal advice on genetic data, HTTPS and key management in a proper KMS, production OIDC rather than mock providers, identity proofing, email verification, multi-factor authentication, rate limits on joining, backups, monitoring, and an external penetration test.

Future work includes a smaller homomorphic or MPC path for counts, replacing the count heuristic with a real DP accountant if a paper claims DP, using published kinship-leakage models on real relatedness annotations, and federated identity with short-lived tokens from live ORCID and institutional SSO.

## XI. Conclusion

GENESIS shows a practical student-scale design in which researchers ask and genomes stay encrypted at rest. Authenticated encryption, signatures, consent-bound capability tokens, identity-linked budgets, DPoP-bound sessions, and a hash-chained, file-pinned audit log work together on a public API that we attacked and then repaired. The right next sentence is not that genomic privacy is solved, but that minimum answers plus verify-before-release plus identity-bound budgets are a clearer contract than sharing a VCF.

## Acknowledgment

The authors thank the 1000 Genomes Project for public phase-3 data, and teammates on vault, privacy, consent, and security testing. Nunito is used under the SIL Open Font License.

## References

[1] Y. Erlich and A. Narayanan, “Routes for breaching and protecting genetic privacy,” Nature Rev. Genet., vol. 15, pp. 409–421, 2014.

[2] M. Gymrek, A. L. McGuire, D. Golan, E. Halperin, and Y. Erlich, “Identifying personal genomes by surname inference,” Science, vol. 339, no. 6117, pp. 321–324, 2013.

[3] The 1000 Genomes Project Consortium, “A global reference for human genetic variation,” Nature, vol. 526, pp. 68–74, 2015.

[4] N. Homer et al., “Resolving individuals contributing trace amounts of DNA to highly complex mixtures using high-density SNP genotyping microarrays,” PLoS Genet., vol. 4, no. 8, e1000167, 2008.

[5] S. Simmons and B. Berger, “Realizing privacy preserving genome-wide association studies,” Bioinformatics, vol. 32, no. 9, pp. 1293–1300, 2016.

[6] C. Gentry, “Fully homomorphic encryption using ideal lattices,” in Proc. STOC, 2009, pp. 169–178.

[7] M. Kim and K. Lauter, “Private genome analysis through homomorphic encryption,” BMC Med. Inform. Decis. Mak., vol. 15, S3, 2015.

[8] S. S. Fiume et al., “Federated discovery and sharing of genomic data using Beacons,” Nature Biotechnol., vol. 37, pp. 220–224, 2019.

[9] S. S. Shringarpure and C. D. Bustamante, “Privacy risks from genomic data-sharing beacons,” Amer. J. Hum. Genet., vol. 97, pp. 631–646, 2015.

[10] J. S. Oliveira, S. Sant’Ana, M. Santos, and D. Faria, “The Portuguese Beacon: sharing genomic variant data safely,” Database, vol. 2026, baag012, 2026. doi: 10.1093/database/baag012.

[11] D. Fett, B. Campbell, J. Bradley, T. Lodderstedt, M. Jones, and D. Waite, “OAuth 2.0 Demonstrating Proof of Possession (DPoP),” RFC 9449, 2023.

[12] M. Dworkin, “Recommendation for block cipher modes of operation: Galois/Counter Mode (GCM),” NIST SP 800-38D, 2007.

[13] D. J. Bernstein, N. Duif, T. Lange, P. Schwabe, and B.-Y. Yang, “High-speed high-security signatures,” J. Cryptogr. Eng., vol. 2, pp. 77–89, 2012.

[14] C. Percival, “Stronger key derivation via sequential memory-hard functions,” BSDCan, 2009. (scrypt)

[15] IEEE, “IEEE conference template (A4),” conference proceedings guidance, accessed 2026.
