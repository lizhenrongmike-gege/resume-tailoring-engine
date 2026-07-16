# Application Answer Copilot — Design

**Date:** 2026-06-29
**Status:** Approved design (pre-implementation)
**Branch context:** `application-answer-bank` worktree; live backend runs from the **main** repo.

## 1. Goal

A browser-based job-application copilot that **auto-detects** the free-text
questions (and the JD/company) on an application page, **answers each question by
retrieving and tailoring from the Application Answer Bank**, and **auto-fills**
the answers back into the form. Eliminates manual typing, screenshotting, and
pasting questions into a context-less chat.

Non-goal: replacing the resume-tailoring pipeline. This feature is independent of
whether a tailored resume exists for the company.

## 2. Current state and the gap

The `answer-questions` workflow + `jobcapture` extension already provide a
reusable **transport layer**:

- `questions.js detect()` — heuristic detection of free-text questions on any page.
- `questions.js fill()` — writes answers into fields (never overwrites filled ones).
- FastAPI `applications.py` — capture/pending/answers endpoints + per-slug files.

What is **misaligned** with the goal:

1. The **answer bank is not used.** The current skill generates from the resume
   pipeline (`summaries/`, generate scripts, `career_ledger.yaml`), never from
   `application_bank/`. The bank's assembler was never built.
2. The **live JD is not fed to answering.** JD scraping exists only for the
   separate "save job to batch" feature.
3. Capture is **gated on a pre-tailored resume** (`_slug_has_outputs`), so it
   can't act as a standalone copilot.

**This design redirects the "brain" from the resume pipeline to the bank + live
JD, and removes the resume gate.** The earlier "default-resume fallback (Path B)"
is **superseded** and not built.

## 3. Architecture & end-to-end flow

Three actors: **extension → backend → Claude Code skill** (Approach ①, chosen).

```
[application page]
  1. Extension detects questions (questions.js) + JD + company (content.js)
  2. User clicks "Answer Questions"
        → POST /api/applications/{app_slug}/questions
           { company, url, jd_text, questions[] }
  3. Backend writes output/applications/{app_slug}_questions.json   (no resume gate)
  4. User triggers `answer-questions v2` skill in Claude Code
  5. Skill = the brain:  read packet + application_bank/ + strategy
        per question:  classify → retrieve → (select) → assemble → tailor → honesty-gate
  6. Skill writes output/applications/{app_slug}_answers.json (+ .md)
  7. Extension polls /answers, fills every answer into fields (never overwriting),
     shows provenance ("which project & why") + needs_review flag
  8. User reviews in-form, submits
```

**Runtime read path = `application_bank/` + strategy + live JD/company. NOT
`career_ledger.yaml`** — the ledger is build-time only (used to construct the
bank, never read at answer time). This keeps the agent's context lean and
focused on pre-curated, answer-ready atoms.

**Identity:** `app_slug` is derived from the company/URL and names the
`{app_slug}_questions.json` / `_answers.json` files. It is an *application*
identity, not a resume identity.

## 4. Components

Each unit has one purpose and a defined interface.

### 4.1 Extension capture (`questions.js`, `content.js`)
- **Does:** detect questions; reuse existing JD/company extraction; POST
  `{company, url, jd_text, questions[]}`; poll `/answers`; fill.
- **Changes:** include `jd_text` + `company` in the payload (currently empty);
  derive `app_slug` from company/URL; drop reliance on a resume match; surface
  per-answer provenance + `needs_review` in the panel.
- **Depends on:** backend endpoints. **Manual step:** user reloads the extension
  in Chrome after JS changes.
- **Known limits (accepted):** top-frame only (no iframe forms), native
  `<textarea>`/`<input>` only (no Workday/rich-text), single detection pass.
  Mitigation: the panel's "N detected" count is the user's verification signal.

### 4.2 Backend (`applications.py`, `company_matcher.py`)
- **Does:** accept + persist the questions packet **including JD + company**;
  serve `/pending` and `/answers`; **validate** the `app_slug` format (the
  extension derives it; the backend only validates and stores).
- **Changes:** **remove the `_slug_has_outputs` hard gate**; persist `jd_text`
  and `company` in the packet; `company_matcher` is no longer a capture gate
  (kept only if a per-company resume match is later wanted as optional context).

### 4.3 `answer-questions v2` skill (installed in **main**)
- **Does:** the per-question pipeline (§5). Reads the packet + bank + strategy;
  writes `answers.json` + `.md` with provenance, confidence, and `needs_review`.
- **Depends on:** `application_bank/` content + `question_archetypes.yaml`
  routing. Operates on **main's** `output/` (the live backend's root).

### 4.4 Application Answer Bank (`application_bank/`)
- **Does:** the curated, answer-ready content + routing config (§6, §7).
- **Changes:** add a compact **bank index** (for stage-1 retrieval), add **`tier`
  markers + a `behavioral_reframe` archetype** to `question_archetypes.yaml`,
  add optional **`per_company[]`** to `motivation_blocks.yaml`.

## 5. The skill↔bank contract (per-question pipeline)

For each detected question the skill runs:

1. **Classify** → archetype + tier. LLM judgment using `triggers` as *hints*, not
   gates. No match → Tier-3 grounded fallback.
2. **Retrieve (two-stage, context-lean):** load the **compact bank index**
   (`{id, title, one_liner, track, retrieval_tags, the_one_metric}` per brief)
   and deterministically rank by `retrieval_tags`/`proof_keywords` ∩ live JD.
   Pass only the **top ~3 candidate cards** to the LLM.
3. **Select** (Tier 2 / behavioral) → LLM picks the best-fit brief for this
   JD/title from the candidates; load **only that brief's full detail**.
4. **Assemble** per the archetype's `skeleton` (ordered field pulls), or the
   behavioral reframe view (§6).
5. **Tailor** to the live JD (mirror `proof_keywords`/JD terms); **enforce
   `reframe_ceiling`**; enforce the length norm (90% of char/word limit; else
   archetype `length_norm_words`).
6. **Emit** answer + **provenance** (brief id, fields used, why selected) +
   **confidence** + **`needs_review`** (auto-true for Tier 3 and for any
   non-`confirmed` atom leaned on as fact).

## 6. Section router (archetype taxonomy)

The skill is a **router across horizontal sections**, each a question type with
its own source + strategy. `track` and `retrieval_tags` are **soft hints**, never
hard filters — the LLM reasons about role fit (handles arbitrary titles like "AI
Innovation Associate").

| Archetype | Source section | Tier | Behavior |
|---|---|---|---|
| `project_deep_dive` | `narrative_bank` (7 briefs) | **select** | pick best-fit project, deep-dive skeleton, frame to JD |
| `behavioral_reframe` | `narrative_bank` (same briefs) | **select** | pick best-fit project, **STAR-reframe view** by question angle |
| `ai_coding_workflow` | `workflow_narrative` (1 dedicated answer) | **reuse** | assemble chunks near-verbatim; light tailor |
| `founder_motivation` | `motivation_blocks` + live company/JD | **generate** | write from template + live page; always `needs_review` |
| fallback | best brief / generic | **generate** | grounded generation when nothing matches |

**Behavioral reframe map** (same briefs, different lens):

| "Tell me about a time…" | Foreground brief fields | STAR shape |
|---|---|---|
| failed / what broke / what you'd change | `scale_failure_modes` | situation←`user_and_problem`, result←`what_id_change` |
| hard decision / tradeoff | `architecture_decisions.tradeoff_accepted` | the decision is the story |
| ownership / initiative | `why_i_built_it` + `the_one_metric` | drove it end-to-end |
| ambiguity / learned fast | `user_and_problem` + `architecture_decisions` | messy start → decisions |
| conflict / pushback | brief's stakeholder dimension (client/agency/founder) | interaction → resolution |

No parallel STAR bank is maintained; `behavioral_bank.yaml` remains only as an
optional standalone fallback for purely-interpersonal questions.

## 7. Data schemas

### 7.1 Questions packet — `output/applications/{app_slug}_questions.json`
```json
{
  "company": "...", "role": "...", "application_url": "...",
  "jd_text": "...",                         // NEW: live JD
  "captured_at": "<ISO-8601>",
  "questions": [
    { "id": "q1", "text": "...", "field_selector": "...",
      "char_limit": null, "word_limit": null, "field_type": "long_text|short_text" }
  ]
}
```

### 7.2 Answers record — `output/applications/{app_slug}_answers.json`
```json
{
  "company": "...", "generated_at": "<ISO-8601>", "strategy_used": "default",
  "answers": [
    { "id": "q1", "field_selector": "...", "question_text": "...",
      "answer": "...", "char_count": 0, "word_count": 0, "within_limit": true,
      "archetype": "project_deep_dive", "tier": "select",
      "provenance": { "source": "narrative_bank:cilo_agent",
                      "fields_used": ["one_liner","architecture_decisions[0]"],
                      "why_selected": "..." },
      "confidence": "high|medium|low", "needs_review": false }
  ]
}
```

### 7.3 Bank additions
- **Compact index** (generated from `narrative_bank.yaml`): per brief
  `{id, title, one_liner, track, retrieval_tags, the_one_metric}`. For stage-1
  retrieval without loading full briefs.
- **`question_archetypes.yaml`:** add `tier: reuse|select|generate` per archetype
  and a `behavioral_reframe` archetype with the reframe map.
- **`motivation_blocks.yaml`:** optional `per_company[]` of
  `{company, why_hook, source_url, _status}` (overrides live generation).

Project-brief, workflow, motivation, and behavioral field schemas are documented
in `application_bank/CONTENT_AUTHORING_GUIDE.md` (the content authoring
deliverable). User owns content; this design owns structure.

## 8. Error handling & honesty rails

- **Under-detection:** silent misses are possible; the panel's "N detected" count
  is the user's check. (Out of scope to fix detection across all boards now.)
- **No archetype match:** Tier-3 grounded fallback; never leave a question blank.
- **Non-`confirmed` content:** any answer leaning on a `draft_needs_confirmation`
  field is emitted `needs_review` with the drafts named — never silently shipped.
- **`reframe_ceiling`:** every answer is capped by the selected brief's ceiling;
  the skill must not exceed it. Honesty overrides keyword pressure.
- **Over length:** trim deterministically to the limit; if it can't fit
  truthfully, flag rather than fabricate.
- **Missing JD/company:** Tier 2 degrades to title-only selection; Tier 3 asks the
  user to confirm company in the panel; both flag `needs_review`.
- **Fill collisions:** existing-filled fields are skipped (current behavior);
  selector drift falls back to label-text match.

## 9. Testing strategy

- **Backend (pytest):** packet persists `jd_text`+`company`; capture works with
  **no** resume outputs (gate removed); `/pending` and `/answers` behavior.
- **Skill scaffolding (deterministic parts):** classification hinting, index
  retrieval ranking (tag∩JD), length enforcement, answer-record schema validation,
  provenance present, `needs_review` set when source is non-`confirmed`. LLM
  judgment itself is validated by the dry-run, not unit tests.
- **Dry-run (acceptance):** one question per tier (workflow reuse / project select
  for AI-eng vs GTM JD / motivation generate / behavioral reframe) against the
  real bank; inspect selection, skeleton output, and that honesty rails fire.
- **Bank schema:** existing `tests/test_application_bank.py` extended for the new
  index, `tier` markers, `behavioral_reframe`, and `per_company`.
- **Extension:** manual on real boards (reload required), verifying the detected
  count and fill.

## 10. Scope (YAGNI)

**In scope:** extension payload (JD+company) + gate removal; `answer-questions v2`
skill with the section router; bank additions (index, tiers, `behavioral_reframe`,
`per_company`); the content authoring guide.

**Out of scope (now):** backend-embedded LLM (Approach ②); default-resume Path B
(superseded); a separate `assemble.py` (the skill *is* the assembler); rubric
auto-scoring; iframe/Workday/rich-text detection; multi-step wizard capture;
auto-submit (answers never auto-ship — human review before submit, always).

## 11. Prerequisites & ownership

- **User-owned content (separate track):** confirm the 7 project briefs + fix the
  `networking_pipeline` reconciliation; fill motivation availability/work-auth;
  write the one workflow `review_discipline_anecdote`. Behavioral coverage falls
  out of confirming the briefs. See `CONTENT_AUTHORING_GUIDE.md`.
- **Design-owned structure:** schema + archetype/router config + skill.
- **Integration note:** the live backend runs from **main**, but the bank +
  skill are developed on the `application-answer-bank` branch. Installing the
  skill in main and making the bank available to main's `output/` root is part of
  implementation.
