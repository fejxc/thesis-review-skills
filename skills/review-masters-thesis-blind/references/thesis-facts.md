# Project Facts Worksheet

> Copy this blank worksheet to a private workspace outside the repository, then fill it with facts for the thesis currently under review. Do not modify this public template. Treat entries as navigation aids, not authoritative evidence. Verify every important claim against the current thesis, frozen protocol, source results, and implementation records. Leave unknown fields blank or mark them `NOT_CHECKED`; do not guess. Keep this project-specific worksheet out of public releases unless its owner has approved disclosure.

## 1. Thesis map

- Working title:
- Discipline / degree type (academic or professional; for professional degrees add the thesis type, e.g. applied research):
- Research domain:
- Current version and date:
- Chapter structure:
- Main research question:
- Subquestions and corresponding chapters:
- Methods / components:
- System or engineering work:

## 2. Claim and evidence map

| Claim ID | Thesis claim | Location | Evidence source | Evaluation protocol | Status | Allowed conclusion |
|---|---|---|---|---|---|---|
| C1 |  |  |  |  | NOT_CHECKED |  |

Suggested status values: `SUPPORTED`, `SUPPORTED_WITH_BOUNDARY`, `INSUFFICIENT_EVIDENCE`, `CONTRADICTED`, `NOT_CHECKED`.

## 3. Evaluation protocol

Adapt the fields to the thesis paradigm. The retrieval-specific line only applies to search and ranking theses.

- Datasets and versions:
- Splits and sample / query counts, including any grouping used to prevent leakage:
- Task units and evaluation scope (for retrieval: candidate pool(s)):
- Labels / qrels, annotation protocol and coverage:
- Metrics, averaging and denominator definitions:
- Seeds, repeated runs and model versions:
- Baselines and training conditions:
- Statistical tests and confidence intervals:
- Frozen reports / source files:

## 4. Results and limitations to verify

| Result or limitation | Source file / table | Protocol and version | Verification status | Notes |
|---|---|---|---|---|
|  |  |  | NOT_CHECKED |  |

## 5. System implementation map

| Capability | Claimed status | Code / runtime / test evidence | Verified status | Notes |
|---|---|---|---|---|
|  |  |  | NOT_CHECKED |  |

Use `IMPLEMENTED_VERIFIED`, `PARTIALLY_IMPLEMENTED`, `DESIGN_ONLY`, `NOT_IMPLEMENTED`, or `NOT_VERIFIABLE` where applicable.

## 6. Source priority

1. Current thesis and its explicit version information.
2. Frozen evaluation protocols, source results, and authoritative reports.
3. Claim registry or contribution-evidence ledger.
4. Source code, configurations, runtime logs, and acceptance records.
5. Historical drafts and discussions, for tracing only.

Record conflicts and their sources. Do not silently choose the most favorable value.
