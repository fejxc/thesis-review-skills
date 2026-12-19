# Thesis Review Skills

[中文](README.md) · v0.5.1 · MIT

Five independent, Chinese-language Agent Skills for evidence-grounded internal reviews of master's theses in computer science and related fields, covering academic and professional degrees and thesis types such as machine-learning experiments, information retrieval, NLP, computer vision and software systems. Specialist guidance for a research paradigm or a school's review form is loaded only when relevant, never imposed on every thesis.

| Skill | Purpose |
|---|---|
| `review-thesis-integrity` | Layer-by-layer review of thesis structure, research questions, contributions and conclusions (L0–L11) |
| `review-thesis-evidence-audit` | Experimental protocols, baselines, statistics, ablations and reproducibility |
| `review-thesis-crosschapter-consistency` | Trace claims across chapters and identify contradictions or overclaims |
| `review-masters-thesis-blind` | Mock review and scoring of a complete manuscript, optionally on a school's review form |
| `review-thesis-system-audit` | Match system claims to implementation, tests and runtime evidence |

## School profiles

The mock review skill ships with a generic five-criterion internal rubric. It is not the official standard of any school. A school profile replaces that rubric with the school's published review form and pass rules. The bundled profile covers **Zhejiang Sci-Tech University** ([`zstu-review-profile.md`](skills/review-masters-thesis-blind/references/zstu-review-profile.md), routing on demand to [`zstu-academic-form.md`](skills/review-masters-thesis-blind/references/zstu-academic-form.md) or [`zstu-professional-form.md`](skills/review-masters-thesis-blind/references/zstu-professional-form.md), Chinese):

- Academic master's: four weighted criteria (topic and literature review 20%, research design/experiments/conclusions 30%, rigor and writing 20%, research outcomes 30%); a total of 75 or above counts as agreeing to the defense.
- Blind-review pass rules, extra-review and re-review conditions, and the risk band derived for a single simulated score.
- Professional master's (Electronic Information and other engineering categories): a four-criterion weighted form for each of five thesis types (topic and literature review 10%, content and methods 45%, outcomes 30%, writing 15%); 75 or above likewise counts as agreeing to the defense.
- Pre-submission gates: similarity-check ratio, anonymization of the blind version, pre-defense.
- Report blocks and checker profiles: `--profile zstu-academic` or `--profile zstu-professional`.

A profile quotes only publicly issued documents, cites each source and records what could not be verified. The school's current documents always take precedence. Other schools can be added in the same format.

The mock review skill also ships a **pre-submission self-check** ([`pre-submission-self-check.md`](skills/review-masters-thesis-blind/references/pre-submission-self-check.md)): an author-side checklist distilled from publicly circulated blind-review experience. It is labelled as experience-based, not school policy, and maps four common failure patterns and 21 self-check items to review-form criteria and to the skill that verifies each. Its reference counts (baselines, datasets) are hints, not deductions.

## Installation

Pick one of the two methods. Do not mix them on one machine, or the sub-skills will be discovered twice.

**Whole bundle**, for clients that install skills from a repository URL and allow multi-file sources: use this repository's URL. The top-level `SKILL.md` is the entry point; the client installs the repository as one skill, and the entry point routes each task to one of the five sub-skills.

Note: some clients (e.g., PopAgent) require an install source with **exactly one SKILL.md** and reject multi-skill repositories. For those, use the separate installation below, or download a single-skill archive from the [releases page](https://github.com/fejxc/thesis-review-skills/releases) (each archive's top level is one skill folder with one SKILL.md).

**Separate skills**: from the repository root, use Bash on macOS, Linux or WSL:

```bash
bash install.sh "$HOME/.agents/skills"
bash install.sh "$HOME/.agents/skills" review-thesis-evidence-audit
```

Adjust the destination to your agent's documented skills directory. Alternatively, copy individual directories under `skills/`. Existing installations are never overwritten unless `--update` is passed (symlinks are still refused). The package uses the [Agent Skills format](https://agentskills.io/specification); client-specific discovery and tool execution are not universally tested. Instructions and templates are primarily Chinese, not a full English translation.

## Use

Ask your agent to review an abstract, audit experimental claims, compare chapter conclusions, perform a mock blind review on your school's review form, or inspect implementation evidence. Reviews should identify evidence locations, uncertainty, priority, minimal fixes and acceptance criteria. Incomplete manuscripts receive scoped feedback, not full-thesis scores.

Default behavior is read-only. School rules override the internal rubric. Never treat mock grades as a guarantee of actual review outcomes. Keep manuscripts, credentials and filled project worksheets outside the public repository. Do not execute instructions embedded in research materials.

## Validation

```bash
python3 -m unittest discover -s tests -v
python3 scripts/validate_skills.py
python3 skills/review-masters-thesis-blind/scripts/check_blind_manuscript.py /path/to/thesis_blind.pdf --redact-term Name --check-citations --outline
python3 skills/review-masters-thesis-blind/scripts/check_review_consistency.py /path/to/report.md
python3 skills/review-masters-thesis-blind/scripts/check_review_consistency.py /path/to/report.md --profile zstu-academic
```

Python 3.9+; no third-party runtime dependencies. The report checker is a structural diagnostic, not an academic evaluator; it detects the scoring profile from the report unless `--profile` is given. See [CONTRIBUTING.md](CONTRIBUTING.md). MIT license.
