# Capture Path Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Let the extension capture an application page's free-text questions **plus the live JD and company** to a packet file on *any* page, with no pre-tailored resume required.

**Architecture:** Remove the backend's resume-output gate so `POST /questions` accepts any valid slug; add `jd_text` to the packet; teach the extension to derive an application slug from the company name (no resume match needed) and include the page's JD + company in the payload. This is Plan A of two; Plan B (the answer engine + bank) follows.

**Tech Stack:** FastAPI + Pydantic (Python 3.13), pytest, Chrome MV3 content scripts (vanilla JS).

## Global Constraints

- **Repo/branch:** work in the `application-answer-bank` worktree at `/Users/lizhenrong/Downloads/resume_tailoring_skill/.worktrees/application-answer-bank`. Backend paths are under `jobcapture/backend`, extension under `jobcapture/extension`.
- **Slug format:** application slugs must match `^[a-z0-9_-]+$` (enforced by `applications._validate_slug`). The extension must derive slugs that satisfy this.
- **Commits:** the repo owner commits **only on explicit request**. Where a task says "Commit," stage the files and propose the message, then commit only with the owner's go-ahead.
- **Live cutover is manual:** the running uvicorn backend serves from the **main** repo; extension JS changes require a manual Chrome reload. Neither is automatic — see Task 6.
- **No JS test harness exists** for the extension; extension tasks are implement + manual-verify with exact code. Backend tasks are TDD with pytest.

---

### Task 1: Backend — remove the resume-output gate

**Files:**
- Modify: `jobcapture/backend/app/routers/applications.py`
- Test: `jobcapture/backend/tests/test_applications.py`

**Interfaces:**
- Consumes: existing `client` and `temp_output_dirs` pytest fixtures.
- Produces: `POST /api/applications/{slug}/questions` returns `201` for any valid slug whose outputs do **not** exist; still `400` for malformed slugs. `_slug_has_outputs` is removed.

- [ ] **Step 1: Replace the rejection test with an acceptance test**

In `jobcapture/backend/tests/test_applications.py`, delete `test_post_questions_rejects_unknown_company_slug` and add:

```python
def test_post_questions_accepts_company_without_resume_outputs(client, temp_output_dirs):
    payload = {
        "company": "Mystery",
        "role": "Engineer",
        "application_url": "https://example.com/apply",
        "questions": [
            {
                "id": "q1",
                "text": "Why this role?",
                "field_selector": "#q1",
                "char_limit": None,
                "word_limit": None,
                "field_type": "long_text",
            },
        ],
    }
    resp = client.post("/api/applications/mystery/questions", json=payload)
    assert resp.status_code == 201
    written = temp_output_dirs / "applications" / "mystery_questions.json"
    assert written.exists()
    data = json.loads(written.read_text())
    assert data["company"] == "Mystery"
    assert data["company_match"] is None
```

- [ ] **Step 2: Run the new test to verify it fails**

Run: `cd jobcapture/backend && python -m pytest tests/test_applications.py::test_post_questions_accepts_company_without_resume_outputs -v`
Expected: FAIL — currently returns `404` (gate) and the payload requires `company_match`.

- [ ] **Step 3: Make `company_match` optional and drop the gate**

In `jobcapture/backend/app/routers/applications.py`:

Make the model fields tolerant (replace the `CompanyMatch` and `QuestionsPayload` classes):

```python
class CompanyMatch(BaseModel):
    method: str
    summary_file: str | None = None
    jd_file: str | None = None
    script_file: str | None = None


class QuestionItem(BaseModel):
    id: str
    text: str
    field_selector: str
    char_limit: int | None = None
    word_limit: int | None = None
    field_type: str


class QuestionsPayload(BaseModel):
    company: str
    role: str = ""
    application_url: str
    company_match: CompanyMatch | None = None
    questions: list[QuestionItem]
```

Delete the `_slug_has_outputs` function entirely, and replace `post_questions` with:

```python
@router.post("/{company_slug}/questions", status_code=201)
def post_questions(company_slug: str, payload: QuestionsPayload) -> dict:
    _validate_slug(company_slug)

    apps_dir: Path = settings.output_applications_dir
    apps_dir.mkdir(parents=True, exist_ok=True)

    record = payload.model_dump()
    record["captured_at"] = datetime.now(timezone.utc).isoformat()

    target = apps_dir / f"{company_slug}_questions.json"
    target.write_text(json.dumps(record, indent=2))
    return {"slug": company_slug, "path": str(target)}
```

- [ ] **Step 4: Run the full applications test module**

Run: `cd jobcapture/backend && python -m pytest tests/test_applications.py -v`
Expected: PASS, including `test_post_questions_writes_file` (now sends `company_match` but it is optional), `test_post_questions_rejects_invalid_slug` (slug `..evil` → 400), and the new acceptance test.

- [ ] **Step 5: Commit** (owner-gated — propose, don't auto-commit)

```bash
git add jobcapture/backend/app/routers/applications.py jobcapture/backend/tests/test_applications.py
git commit -m "feat(jobcapture): accept question capture without a tailored resume"
```

---

### Task 2: Backend — persist the live JD in the packet

**Files:**
- Modify: `jobcapture/backend/app/routers/applications.py:QuestionsPayload`
- Test: `jobcapture/backend/tests/test_applications.py`

**Interfaces:**
- Consumes: Task 1's gate-free `post_questions`.
- Produces: the questions packet JSON contains a top-level `jd_text` string (the live JD), defaulting to `null` when absent.

- [ ] **Step 1: Write the failing test**

Add to `jobcapture/backend/tests/test_applications.py`:

```python
def test_post_questions_persists_jd_text(client, temp_output_dirs):
    payload = {
        "company": "Acme AI",
        "role": "AI Engineer",
        "application_url": "https://example.com/apply",
        "jd_text": "We build LangGraph agents. You will own agent reliability.",
        "questions": [],
    }
    resp = client.post("/api/applications/acme_ai/questions", json=payload)
    assert resp.status_code == 201
    data = json.loads((temp_output_dirs / "applications" / "acme_ai_questions.json").read_text())
    assert data["jd_text"] == "We build LangGraph agents. You will own agent reliability."
```

- [ ] **Step 2: Run it to verify it fails**

Run: `cd jobcapture/backend && python -m pytest tests/test_applications.py::test_post_questions_persists_jd_text -v`
Expected: FAIL — `jd_text` is not a field, so Pydantic drops it and `data["jd_text"]` raises `KeyError`.

- [ ] **Step 3: Add `jd_text` to the payload model**

In `jobcapture/backend/app/routers/applications.py`, add one field to `QuestionsPayload` (place it after `application_url`):

```python
    jd_text: str | None = None
```

- [ ] **Step 4: Run it to verify it passes**

Run: `cd jobcapture/backend && python -m pytest tests/test_applications.py -v`
Expected: PASS (all tests).

- [ ] **Step 5: Commit** (owner-gated)

```bash
git add jobcapture/backend/app/routers/applications.py jobcapture/backend/tests/test_applications.py
git commit -m "feat(jobcapture): persist live JD text in the questions packet"
```

---

### Task 3: Extension — expose JD extraction to the questions module

**Files:**
- Modify: `jobcapture/extension/content.js` (end of the FIRST IIFE, the job-data extractor)

**Interfaces:**
- Consumes: the existing `extractJobData()` function defined in the first IIFE.
- Produces: `window.JC_JOBDATA.extract()` returns the job-data object `{ company, company_url, title, description, ... }` so the questions IIFE can read the page JD.

- [ ] **Step 1: Expose the extractor**

In `jobcapture/extension/content.js`, find the first IIFE's line:

```javascript
  function extractJobData() { return isLinkedIn ? extractLinkedIn() : extractGeneric(); }
```

Immediately after it, add:

```javascript
  // Expose to the questions module (separate IIFE) without coupling.
  window.JC_JOBDATA = { extract: extractJobData };
```

- [ ] **Step 2: Manual verify**

Reload the extension in Chrome (`chrome://extensions` → reload). Open any job posting, open DevTools console, run:

```javascript
window.JC_JOBDATA.extract()
```

Expected: an object with non-empty `company` and/or `description` on a real posting.

- [ ] **Step 3: Commit** (owner-gated)

```bash
git add jobcapture/extension/content.js
git commit -m "feat(extension): expose job-data extractor to the questions module"
```

---

### Task 4: Extension — derive a slug, enable capture without a resume, send company + JD

**Files:**
- Modify: `jobcapture/extension/content.js` (the SECOND IIFE — the questions panel: `tryMatch`, `init`, and the capture-click handler)

**Interfaces:**
- Consumes: `window.JC_JOBDATA.extract()` (Task 3); existing `state`, `$`, `setStatus`, `companyInput`, `captureBtn`.
- Produces: capture is enabled whenever a company name is present (no resume match required); the POST body includes `company`, `jd_text`, and no required `company_match`; `state.slug` is a normalized `^[a-z0-9_-]+$` slug.

- [ ] **Step 1: Add a slug normalizer**

In `jobcapture/extension/content.js`, inside the second IIFE near the top (after `function $(id) {...}`), add:

```javascript
  function normalizeSlug(name) {
    return (name || "")
      .toLowerCase()
      .replace(/[^a-z0-9]+/g, "_")
      .replace(/^_+|_+$/g, "");
  }
```

- [ ] **Step 2: Enable capture without a resume match**

In `tryMatch(name)`, replace the no-candidates branch:

```javascript
    if (!body.candidates || body.candidates.length === 0) {
      dropdown.style.display = "none";
      state.slug = null;
      captureBtn.disabled = true;
      setStatus(`No tailored resume for ${name}.`, "warn");
      return;
    }
```

with:

```javascript
    if (!body.candidates || body.candidates.length === 0) {
      dropdown.style.display = "none";
      state.slug = normalizeSlug(name);
      captureBtn.disabled = !state.slug;
      setStatus(
        state.slug ? `No tailored resume — will capture as "${state.slug}".` : "Enter a company name.",
        state.slug ? "ok" : "warn",
      );
      return;
    }
```

- [ ] **Step 3: Prefill the company field from page detection**

In `init()`, after `const companyInput = $("jcqCompany");`, add:

```javascript
    const detected = (window.JC_JOBDATA && window.JC_JOBDATA.extract && window.JC_JOBDATA.extract()) || {};
    if (detected.company && !companyInput.value) {
      companyInput.value = detected.company;
      tryMatch(detected.company.trim());
    }
```

- [ ] **Step 4: Include JD + company in the capture payload, drop required company_match**

In the `$("jcqCapture")` click handler, replace the `payload` object:

```javascript
      const payload = {
        company: companyInput.value.trim() || state.slug,
        role: "",
        application_url: window.location.href,
        company_match: { method: "auto", summary_file: "", script_file: "" },
        questions: state.questions,
      };
```

with:

```javascript
      const jobData = (window.JC_JOBDATA && window.JC_JOBDATA.extract && window.JC_JOBDATA.extract()) || {};
      const payload = {
        company: companyInput.value.trim() || state.slug,
        role: "",
        application_url: window.location.href,
        jd_text: jobData.description || "",
        questions: state.questions,
      };
```

Also, in the same handler, the POST URL already uses `state.slug` — confirm it reads `state.slug` (the normalized slug), which it does:

```javascript
        const resp = await fetch(`${API}/api/applications/${encodeURIComponent(state.slug)}/questions`, {
```

- [ ] **Step 5: Manual verify end to end**

1. Reload the extension. Start the backend (Task 6 covers the live one; for a local check run from the worktree: `cd jobcapture/backend && python -m uvicorn app.main:app --port 8001` and set the extension `JOBCAPTURE_CONFIG.API_BASE_URL` if needed, or just exercise against the running main backend).
2. Open a real application page with free-text questions. Confirm the panel shows "N questions detected" and the company field is prefilled.
3. Click **Answer Questions**. Expect status "Captured ✓".
4. Confirm the packet exists and carries the JD:

```bash
ls output/applications/*_questions.json
python -c "import json,glob; f=sorted(glob.glob('output/applications/*_questions.json'))[-1]; d=json.load(open(f)); print('slug file:', f); print('company:', d['company']); print('jd_text len:', len(d.get('jd_text') or '')); print('questions:', len(d['questions']))"
```

Expected: a `{slug}_questions.json` with the right company, a non-empty `jd_text` on a page that has a JD, and the detected questions.

- [ ] **Step 6: Commit** (owner-gated)

```bash
git add jobcapture/extension/content.js
git commit -m "feat(extension): gate-free capture with derived slug, company, and live JD"
```

---

### Task 5: Backend — regression guard for the full capture suite

**Files:**
- Test: `jobcapture/backend/tests/test_applications.py`

**Interfaces:**
- Consumes: Tasks 1–2 backend behavior.
- Produces: a green backend suite proving capture works with and without resume outputs and with/without JD.

- [ ] **Step 1: Run the full backend suite**

Run: `cd jobcapture/backend && python -m pytest tests/ -v`
Expected: PASS. Specifically verify these are green: `test_post_questions_writes_file`, `test_post_questions_accepts_company_without_resume_outputs`, `test_post_questions_persists_jd_text`, `test_post_questions_rejects_invalid_slug`, `test_pending_lists_questions_without_answers`, `test_get_answers_*`, `test_match_*`.

- [ ] **Step 2: If any fail, fix forward**

If `test_match_*` fail because `company_matcher` referenced removed code, confirm Task 1 only deleted `_slug_has_outputs` (not anything `company_matcher` imports). `company_matcher` is independent — it should be untouched.

- [ ] **Step 3: Commit only if you changed tests** (owner-gated)

```bash
git add jobcapture/backend/tests/test_applications.py
git commit -m "test(jobcapture): lock capture-path behavior"
```

---

### Task 6: Live cutover (manual, owner-gated)

**Files:** none (operational).

**Interfaces:**
- Consumes: a green backend suite + verified extension behavior in the worktree.
- Produces: the **running** backend (served from the main repo) and the loaded Chrome extension reflect the capture-path changes.

- [ ] **Step 1: Get the changes onto main**

The live uvicorn backend runs from the main repo (`/Users/lizhenrong/Downloads/resume_tailoring_skill/jobcapture/backend`). With the owner's go-ahead, integrate the branch — e.g. merge `application-answer-bank` into `main`, or cherry-pick the capture-path commits. Do **not** merge without explicit approval (see Global Constraints).

- [ ] **Step 2: Restart the backend**

Ask the owner to restart the running server so it picks up the new code (the process the owner runs):

```bash
# in the owner's terminal, from the main repo:
# stop the current uvicorn (Ctrl-C), then:
cd jobcapture/backend && python -m uvicorn app.main:app --reload --port 8000
```

`--reload` will hot-reload code changes if the files are already on main; a full restart guarantees it.

- [ ] **Step 3: Reload the extension**

Owner action: `chrome://extensions` → reload the JobCapture extension (content-script changes do not hot-reload).

- [ ] **Step 4: Smoke test on a real board**

Owner opens an application page, captures, and confirms `output/applications/{slug}_questions.json` appears under the **main** repo with the JD populated. This is also the moment to **observe capture determinism** across boards (the original concern): check that the "N detected" count matches the visible questions; note any board where it under-counts.

---

## Self-Review

**Spec coverage (vs. design §4.1, §4.2, §7.1):**
- §4.2 remove `_slug_has_outputs` gate → Task 1. ✓
- §4.2 persist JD + company → Task 2 (`jd_text`); company already persisted. ✓
- §4.1 extension payload carries JD+company → Task 4. ✓
- §4.1 derive app_slug, drop resume-match reliance → Task 4. ✓
- §7.1 packet schema includes `jd_text` → Task 2. ✓
- §4.1 surface provenance/needs_review in panel → **out of scope for Plan A** (depends on Plan B's answers record); deferred to Plan B. Noted, not a gap.
- Integration note (§11 main vs worktree) → Task 6. ✓

**Placeholder scan:** no TBD/TODO; all code blocks are concrete; manual-verify steps give exact commands. ✓

**Type/name consistency:** `jd_text` (snake_case) used identically in backend model, tests, and extension payload; `normalizeSlug` defined in Task 4 Step 1 and used in Step 2; `window.JC_JOBDATA.extract` defined in Task 3 and consumed in Tasks 3–4. `state.slug` reused from existing code. ✓

**Scope:** capture path only; the answer engine + bank changes are deliberately Plan B. ✓
