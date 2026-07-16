# Application Answer Bank — Content Authoring Guide

You write the **facts**; the skill selects, tailors, and fills them at runtime.
This guide gives the **schema** for every section and **how to fill it**. Each
file is a *horizontal section* serving one question type — the skill routes each
detected question to the right section. Fill sections independently.

---

## Cross-cutting rules (apply to every section)

1. **First person, your voice.** Write as you'd actually answer. The skill trims
   and mirrors JD terms; it does not rewrite your meaning.
2. **Truth + ceilings.** Every claim must be literally true. Each project brief
   has a `reframe_ceiling` that caps what may be claimed — never write content
   that exceeds it. When unsure, write the smaller, defensible claim.
3. **Status convention.** Any field carrying `_status: draft_needs_confirmation`
   (or a sibling `*_status` key) is an unverified draft. After you verify the
   facts, change it to `confirmed`. **The skill flags any answer that leans on a
   non-`confirmed` field as `needs_review`** — so confirming is what makes an
   answer safe to auto-fill without a second look.
4. **Metrics.** Project/technical answers should carry **one defensible metric**
   (the `the_one_metric` field). Workflow and motivation answers need no metric.
   Never invent a number — if you don't have one, omit it.
5. **Keep atoms compact.** These are *assembled*, not pasted whole. Write tight
   sentences; the skill composes them per the archetype skeleton and length norm.
6. **Don't edit `_status` to `confirmed` in bulk.** Confirm field-by-field as you
   verify — that's the whole safety mechanism.

---

## Section 1 — Project Briefs → `narrative_bank.yaml`
**Answers:** "Tell me about a project / its architecture / what would break / how you'd 10× it." · **Strategy:** Tier 2 (skill SELECTS the best-fit brief for the JD, then frames it).

**Status:** 7 briefs already drafted (`cilo_agent`, `resume_engine`,
`networking_pipeline`, `ecloud_extraction`, `autismgpt_growth`, `marketplace_roi`,
`ant_risk_analysis`). **Your job here is mostly to CONFIRM, not write.**

### Schema (per brief)
| Field | Req | Meaning / how to fill |
|---|---|---|
| `id` | ✓ | stable slug, e.g. `cilo_agent`. Don't rename once referenced. |
| `title` | ✓ | human-readable project name. |
| `track` | ✓ | list; soft hint only (`ai_engineer`/`gtm`/`analytical`). A brief may list several. Not a hard filter — the skill reasons about fit. |
| `ledger_refs` | ✓ | achievement ids in `career_ledger.yaml` this brief is built from (traceability). |
| `one_liner` | ✓ | 1 sentence: what it is + the headline. |
| `user_and_problem` | ✓ | who it's for + the problem. Carries `user_and_problem_status`. |
| `why_i_built_it` | ✓ | your motivation/decision. Carries `why_i_built_it_status`. |
| `architecture_decisions[]` | ✓ | 2–4 items, each `choice` / `reason` / `tradeoff_accepted` / `_status`. The Tier-2 backbone and a STAR "Action" source. |
| `scale_failure_modes[]` | ✓ | 1–2 items, each `bottleneck` / `why` / `what_id_change` / `_status`. Shows judgment; STAR "what I'd do differently" source. |
| `the_one_metric` | ✓ | one defensible, attributable number/result. |
| `proof_keywords[]` | ✓ | terms to mirror when this brief is used (for ATS/keyword echo). |
| `retrieval_tags[]` | ✓ | lowercase tags the skill ranks against the live JD to shortlist this brief. Be generous and specific. |
| `reframe_ceiling` | ✓ | the honesty cap — what must NOT be claimed. The single most important honesty rail. |
| `usage` | ✓ | `default` (eligible) — leave as is unless retiring a brief. |

### What to do
- **Confirm each `*_status` / `_status`** field: read the draft, verify it's true and within ceiling, flip to `confirmed`. (Task #2)
- **Treat `scale_failure_modes` and `architecture_decisions` as double-duty**: they also power behavioral answers ("what broke," "hardest tradeoff" — see §4). Confirm them so they read as real stories, not just spec notes.
- **Fix `networking_pipeline.reconciliation`:** the brief reflects the older
  provider-heavy iteration; replace with your current four-stage deterministic
  architecture in `architecture_decisions`, then confirm. Until then it stays
  `draft_needs_confirmation` and the skill flags it.
- **Done when:** every field on the briefs you want usable is `confirmed`, and
  the networking reconciliation is resolved.

---

## Section 2 — Workflow Narrative → `workflow_narrative.yaml`
**Answers:** "How do you use AI in your work / your dev workflow / AI best practices." · **Strategy:** Tier 1 (REUSE — assembled near-verbatim, light tailoring). This is a **dedicated answer** — never derived from your projects.

### Schema (single `workflow:` object)
| Field | Req | Meaning / how to fill |
|---|---|---|
| `stack_and_loop` | ✓ | your tools + the loop you run (inspect → bounded change → test → iterate). 1–2 sentences. |
| `trust_boundaries` | ✓ | what the agent does vs. what you verify. 1 sentence. |
| `review_discipline_anecdote` | ✓ | **a real story** — sub-fields `situation` / `what_the_agent_produced` / `how_i_caught_it` / `correction_and_result`. Currently all `TODO`. |
| `best_practice_developed` | ✓ | one practice you've standardized. 1 sentence. |
| `cost_discipline` | ✓ | how you keep model cost/usage disciplined. 1 sentence. |

### What to do (Task #3)
- The four one-liners are drafted — **read and confirm** (flip `*_status`).
- **Write `review_discipline_anecdote`** — the one concrete time you caught the
  agent doing something wrong and corrected it. This is what makes the answer
  credible instead of generic. Template:
  ```yaml
  review_discipline_anecdote:
    situation: "What you were building / the task."
    what_the_agent_produced: "The specific wrong/risky output."
    how_i_caught_it: "Test, review, or check that surfaced it."
    correction_and_result: "What you changed and the outcome."
    _status: confirmed
  ```
- **Done when:** all five fields `confirmed` and the anecdote is real and specific.

---

## Section 3 — Motivation Blocks → `motivation_blocks.yaml`
**Answers:** "Why this company / why this role / trajectory / availability / residency." · **Strategy:** Tier 3 (GENERATE from these blocks + the live company/JD).

### Schema (single `motivation:` object)
| Field | Req | Meaning / how to fill |
|---|---|---|
| `ownership_statement` | ✓ | your stable "what drives me" line. Confirm. |
| `trajectory` | ✓ | where you're headed (founder/IC/etc.). Confirm. |
| `availability` | ✓ | replace `{availability_date}` and `{residency_timing_or_duration}` with **real values** (start date, work-authorization/visa timing). |
| `why_company_template` | ✓ | the generic skeleton the skill fills from the live page. Leave the `{company}` / `{specific_thing_about_them}` placeholders — they're filled at runtime. |
| `per_company[]` | optional | **pre-written hooks for companies you care about** (overrides live generation). Schema below. |

### `per_company[]` item schema (new — optional override)
```yaml
per_company:
  - company: "Acme AI"
    why_hook: "1–2 sentences: the specific, true reason you want them."
    source_url: "where you learned it (optional)"
    _status: confirmed
```
If a captured application matches a `per_company.company`, the skill uses your
hook; otherwise it generates from `why_company_template` + the live JD and marks
the answer `needs_review` (because company facts must be verified).

### What to do (Task #4)
- Fill `availability` with real date + work-auth timing; confirm
  `ownership_statement` and `trajectory`.
- Optionally add `per_company` hooks for your top targets.
- **Done when:** availability/work-auth are real and confirmed. `per_company` is
  optional — empty is fine (live generation handles the rest).

---

## Section 4 — Behavioral questions → **reframed from project briefs** (no separate STAR bank to fill)
**Answers:** "Tell me about a time you [failed / faced a hard tradeoff / had ambiguity / took ownership / learned fast / handled pushback]." · **Strategy:** select the best-fit project (same Tier-2 selection as §1) and assemble it through a **STAR-reframe view** tuned to the question's angle.

**Why no separate bank:** in technical roles these questions are usually about
your *work*, and the project briefs already contain the raw material. So
behavioral answers are **derived from §1 content** — you do **not** hand-write a
parallel set of STARs.

### How the reframe maps the question angle → brief fields
| "Tell me about a time…" | Foreground these brief fields | STAR shape |
|---|---|---|
| failed / what broke / what you'd change | `scale_failure_modes` (bottleneck / why / what_id_change) | situation←`user_and_problem`, action←the build, **result←`what_id_change`** |
| hard decision / tradeoff | `architecture_decisions` (choice / reason / **tradeoff_accepted**) | the decision *is* the story |
| ownership / initiative | `why_i_built_it` + `the_one_metric` | you drove it end-to-end |
| ambiguity / learned fast | `user_and_problem` + `architecture_decisions` | messy start → decisions |
| conflict / pushback / communication | the brief's **stakeholder dimension** (the client/agency/founder you worked with) | the interaction → resolution |

`reframe_ceiling` from the selected brief still caps every behavioral answer.

### What this means for *your* writing
- **Nothing new to write here** — behavioral coverage comes free once §1 briefs
  are confirmed. This is why §1's `scale_failure_modes` and
  `architecture_decisions` matter extra: they double as your "what broke" and
  "hard decision" stories. Confirm them with that lens.
- **Edge case (rare):** a purely interpersonal question with *zero* project fit.
  The skill won't fabricate — it flags `needs_review` and leaves it to you.
- **Optional escape hatch:** `behavioral_bank.yaml` stays in the repo as an
  *optional* place to drop a genuinely non-project story (e.g., a personal
  conflict) **only if** you keep hitting one projects can't cover. Default:
  leave it empty. Schema if you ever use it: `id`, `question_pattern[]`,
  `star{situation,task,action,result}`, `source_brief: standalone`.

---

## Section 5 — Archetype router + tiers → `question_archetypes.yaml`  *(I own this — not your content)*

I will: (a) add a **`behavioral_reframe` archetype** that sources `narrative_bank`
(the project briefs) with the reframe map above — *not* a separate behavioral
source; (b) keep `behavioral_bank.yaml` only as the optional standalone fallback;
and (c) add an explicit **`tier`** marker to each archetype (`reuse` / `select` /
`generate`) so routing is declarative. You don't fill this — it's skill config.

---

## Section 6 — Rubric → `rubric.yaml`  *(optional — defer)*

A 7-axis self-scoring scaffold (all `TODO`). The skill can run without it. Skip
for now; fill later only if you want automated answer self-grading.

---

## Suggested fill order (fastest path to a usable skill)

1. **Confirm project briefs** (Section 1) — covers project deep-dives **and**
   behavioral questions (via reframe); the highest-leverage work. Mostly review.
2. **Motivation availability/work-auth** (Section 3) — quick, unblocks "why this company/role."
3. **Workflow anecdote** (Section 2) — one story, unblocks "how do you use AI."

That's it for required content — behavioral coverage falls out of step 1.
`per_company` hooks, the optional `behavioral_bank` fallback, and the rubric are
all optional polish.

`per_company` hooks and the rubric are optional polish.
