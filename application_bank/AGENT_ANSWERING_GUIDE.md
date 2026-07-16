# Answering Application Questions from This Bank (manual / agent operating guide)

This is the runbook a coding agent (or you, by hand) follows to turn an
application question into a tailored, honest answer using `application_bank/`.
**No special skill or extension required** — point any agent at this folder and
give it the question. (This is the same logic the future `answer-questions`
skill automates; here it's just written out.)

> This guide is for *answering*. `CONTENT_AUTHORING_GUIDE.md` is the separate
> guide for *filling in* the bank's content.

## Inputs
- **Required:** the question text (and its char/word limit, if any).
- **Helpful:** the job description text + company name. Needed for `select` and
  `generate` tiers; a `reuse` answer barely uses them.

## Procedure (per question)

1. **Classify** the question to an archetype using `question_archetypes.yaml`.
   Treat `triggers` as *hints* and use judgment — real questions vary. No match →
   use the file's `fallback`.
2. **Route by the archetype's `tier`:**

   | Archetype | Tier | Source file | What to do |
   |---|---|---|---|
   | `ai_coding_workflow` ("how do you use AI") | **reuse** | `workflow_narrative.yaml` | Assemble the `skeleton` chunks near-verbatim; light trim to length. |
   | `project_deep_dive` ("tell me about a project / architecture") | **select** | `narrative_bank.yaml` | Rank briefs by `retrieval_tags`/`proof_keywords` overlap with the JD; pick the best fit; assemble the deep-dive `skeleton`. |
   | `behavioral_reframe` ("tell me about a time you…") | **select** | `narrative_bank.yaml` | Pick the best-fit brief; assemble a STAR answer using the archetype's `reframe_map` (question angle → which brief fields to foreground). |
   | `founder_motivation` ("why this company / role") | **generate** | `motivation_blocks.yaml` + live company/JD | Fill `why_company_template` from the live page; write it fresh. |
   | (no match) | **generate** | most relevant brief | Ground in bank facts; never leave blank. |

3. **Assemble** per the archetype's `skeleton` (ordered fields), tailoring
   vocabulary to the JD (mirror the brief's `proof_keywords`, not generic synonyms).
4. **Honesty rails (non-negotiable):**
   - Never exceed the selected brief's **`reframe_ceiling`**.
   - If you rely on any field marked **`draft_needs_confirmation`** or a `TODO`
     stub, **flag the answer `needs_review`** and name which field.
   - **Never fabricate** a metric or experience. `generate`-tier answers ("why this
     company") are always `needs_review` because they assert company-specific claims.
5. **Length:** if the question has a char/word limit, stay **≤90%** of it.
   Otherwise use the archetype's `length_norm_words`.
6. **Output:** the answer, plus a one-line **provenance** note — which
   section/brief it came from and why it was chosen — and the `needs_review` flag.

## Manual trigger (copy/paste to an agent in this repo)

```
Answer this application question using application_bank/ and its
AGENT_ANSWERING_GUIDE.md. Do not fabricate; respect each brief's reframe_ceiling
and flag needs_review if you lean on any draft/stub field.

Question: "<paste question>"
Char/word limit: <if any>
Company: <company>
JD: <paste JD text, or a link>
```

## Content-readiness (as of now)
- **Rich / usable:** `narrative_bank.yaml` (7 project briefs) — drives project
  deep-dives *and* behavioral answers.
- **Mostly drafted:** `workflow_narrative.yaml` (one stub: `review_discipline_anecdote`).
- **Template only:** `motivation_blocks.yaml` (fill availability/work-auth; add
  `per_company` hooks if wanted).
- **Optional/empty:** `behavioral_bank.yaml` (only for purely-interpersonal
  stories with no project fit), `rubric.yaml` (self-scoring, deferred).

Fields still marked `draft_needs_confirmation` will make their answers
`needs_review` until you confirm them — that's expected, not a bug.
