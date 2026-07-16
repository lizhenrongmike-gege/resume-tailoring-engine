---
name: answer_application_questions
description: "Generate answers to free-text job-application questions using the application answer bank (application_bank/), tailored to the specific job description and company. Classifies each question by archetype, selects the best-fit pre-written project or story from the bank, and assembles a JD-mirrored answer — reusing stable answers, selecting-and-framing the right project, or generating company-specific answers as each question requires. Writes structured answers for the JobCapture extension to auto-fill, plus a human-readable review copy. Use when the JobCapture extension has captured questions (output/applications/{slug}_questions.json), or the user asks to '/answer-questions', 'answer application questions', 'fill my application questions', 'draft my application essays', 'write my why-this-company answer', or pastes application questions together with a job description."
---

# Answer Application Questions

Generate answers to free-text application questions from the **application answer bank**, tailored to the live job description. The bank holds pre-written, ledger-grounded material. This skill's job is to **pick the right piece and frame it to the JD** — not to invent content.

## Golden rules (override everything)

- **Never fabricate.** Every factual claim, metric, and project detail must trace to `career_ledger.yaml` or an `application_bank` atom. If it is not there, do not say it.
- **Respect each brief's `reframe_ceiling`.** Never claim beyond it.
- **Drafts are not facts.** Any bank field marked `*_status: draft_needs_confirmation` is unconfirmed. It may be used, but do not state an unconfirmed specific as certain, and prefer confirmed atoms when a choice exists.
- **Never auto-submit.** Answers are drafts for human review before submission.

## Pre-flight — pick the application

1. Scan `output/applications/*_questions.json` whose companion `*_answers.json` does not exist.
2. Exactly one pending → select it. Several → ask the user which slug. None → stop and tell the user to capture questions from the extension first.

## Inputs — load once per run

Read, in this order:

1. `output/applications/{slug}_questions.json` — the questions (each has `id`, `text`, `field_selector`, `char_limit`, `word_limit`, `field_type`).
2. **Job description + company** — from the questions file's `company` / `application_url`, and its `company_match.jd_file` if present, else `output/jds/{slug}.txt`. If no JD is available, warn and continue with company name + question text only (tailoring quality drops).
3. `application_bank/question_archetypes.yaml` — question classification, per-archetype `skeleton`, `length_norm_words`, `pull_from`.
4. `application_bank/narrative_bank.yaml` — project briefs (the main evidence).
5. `application_bank/workflow_narrative.yaml` — AI-workflow answer chunks.
6. `application_bank/motivation_blocks.yaml` — motivation, why-company template, availability.
7. `application_bank/behavioral_bank.yaml` — STAR records for behavioral questions.
8. `career_ledger.yaml` — factual source of truth for verifying any claim.

Do **not** require a tailored resume (`summaries/`, generate script). This skill answers from the bank + JD + ledger.

## Per-question procedure

For **each** question, in order:

1. **Classify → archetype.** Match the question against `question_archetypes.yaml` triggers, but treat triggers as *hints, not gates* — use judgment. A question that fits no archetype is fine; send it to the Fallback tier.
2. **Pick the engagement tier** from the archetype (see below).
3. **Retrieve candidates** — gather the atoms the archetype's `pull_from` points to. For project questions, collect **all** project briefs as candidates; do not hard-filter by track.
4. **Select the best fit** — the core judgment (see *Selecting the right project*).
5. **Assemble** the answer following the archetype `skeleton`, ordered to answer the question directly, mirroring JD terminology.
6. **Enforce length + accuracy** (see below).
7. **Record** which atoms were used, the chosen project, a one-line *why*, and a confidence (`high` / `med` / `low`).

## The three tiers — how to approach each question

The archetype sets how much the model should engage:

**Tier 1 — Reuse (stable answers).** e.g. `ai_coding_workflow` ("how do you use AI in your work?"). The answer barely changes per company. Pull the `workflow_narrative` chunks in `skeleton` order, lightly edit for flow and the length limit, fill any placeholder. Do **not** regenerate from scratch. JD barely matters.

**Tier 2 — Select + frame (choose the right story).** e.g. `project_deep_dive` ("tell us about a recent project", "walk me through something you built"). Multiple pre-written projects exist; the JD decides which. Retrieve all briefs, **select the best-fit project for this exact role**, then assemble `one_liner → why_i_built_it → 2–3 architecture_decisions (choice + reason + tradeoff) → 1–2 scale_failure_modes`, tailored to the JD. Front-load the part that directly answers the question.

**Tier 3 — Generate (company-specific).** e.g. `founder_motivation` ("why this company / role?"). Cannot be pre-written. Use `motivation_blocks` (`ownership_statement`, `trajectory`, `why_company_template`, `availability`) plus the live JD / company as grounding, and generate a specific answer. Fill `{company}` / `{specific_thing_about_them}` from the JD or company page. **Always flag Tier 3 answers for human review** — they assert company facts.

**Fallback (no archetype match).** Generate a grounded answer from the most relevant project brief(s) + `career_ledger.yaml`, obeying every accuracy rule. Never leave a question unanswered.

## Selecting the right project (the core judgment)

When a question needs a project (Tier 2 / Fallback), pick by reasoning about fit — **not** a fixed role→project table:

- **Read the JD / title on its merits.** Titles like "AI Innovation Associate" or "Forward-Deployed Engineer" will not fit neat buckets — judge what the role actually values.
- **Rank candidates by:** (a) overlap between the brief's `retrieval_tags` / `proof_keywords` and the JD's requirements and keywords; (b) `track` as a soft signal only; (c) how strongly `the_one_metric` proves what the role rewards.
- **Prefer the project that best proves the role's core need** — e.g. an agent-building role → the autonomous LangGraph agent (`cilo_agent`); a GTM role → the AI cold-email engine (`cold_email_engine`) or growth systems (`autismgpt_growth`); an analytical role → `marketplace_roi` or `ant_risk_analysis`; an AI-tooling / full-stack role → `resume_engine` or `ecloud_extraction`.
- **Vary evidence across the application.** When several questions want projects, do not reuse the same project for all of them.
- If two projects fit equally, pick the one with the stronger quantified `the_one_metric`.

## Length

- With a `char_limit`: stay under **90%**. With a `word_limit`: stay under **90%**.
- No limit: use the archetype's `length_norm_words` band.
- Trim at sentence boundaries — never truncate mid-sentence. If the best truthful answer cannot hit the limit, return the best version and set `within_limit: false`.

## Accuracy checks before finalizing each answer

- Every claim traces to a bank atom or the ledger.
- The chosen brief's `reframe_ceiling` is not exceeded.
- No unconfirmed `draft_needs_confirmation` specific is stated as certain.
- JD terminology mirrored, not swapped for generic synonyms.
- No placeholder (`{company}`, `TODO`) left in the output.

## Output

Write two files.

**`output/applications/{slug}_answers.json`** — for the extension auto-fill:

```json
{
  "company": "...",
  "generated_at": "<ISO-8601 UTC>",
  "answers": [
    {
      "id": "q1",
      "field_selector": "...",
      "question_text": "...",
      "answer": "...",
      "archetype": "project_deep_dive",
      "tier": "select_and_frame",
      "source": { "project": "cilo_agent", "atoms": ["cilo_1", "cilo_2"] },
      "why": "Agent-building role — the autonomous LangGraph agent is the strongest proof.",
      "confidence": "high",
      "char_count": 0,
      "word_count": 0,
      "within_limit": true
    }
  ]
}
```

Copy each question's `id`, `field_selector`, and `text` (into `question_text`) from the input file so auto-fill matches on either selector or label text. Compute `char_count` and `word_count` from the answer body. The `archetype`, `tier`, `source`, `why`, and `confidence` fields are metadata for review; the extension ignores them.

**`output/applications/{slug}_answers.md`** — human-readable review copy:

```markdown
# {Company} — {Role} Application

## {Question text}
_[{archetype} · {tier} · project: {chosen or "—"} · confidence: {level}] — {why}_

{Answer body}
```

## Completion

Report to the user:

- The slug answered and how many questions were answered.
- Any answers within 5% of the length limit.
- Any **Tier 3** or **low-confidence** answers that need review before use.
- Any answer that relied on a `draft_needs_confirmation` atom.
- The two output file paths.

Remind the user to review the drafts — especially "why this company" — and click **Fill Answers** in the extension. Never submit automatically.
