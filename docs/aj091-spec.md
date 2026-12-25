# AJ-091 · Cloud writing and desktop shutdown review

English · [简体中文](aj091-spec.zh-CN.md)

**Hold the public release.** G07 and G20 remain open because an automatic signature survives reuse across applications. G08 still needs a duplicate-field test. G13 is deferred by decision. Do not ask for a key or call a real provider. All observations use fictional data and intercepted requests.

Review [PR #3](https://github.com/NotMyFault8/AccurateJob/pull/3) at [c5823ad](https://github.com/NotMyFault8/AccurateJob/commit/c5823addcc1ad387507c6645fc22e237a10146e2) and then [4e35c72](https://github.com/NotMyFault8/AccurateJob/commit/4e35c7239f47ad7451cabdc5d88c9ca2dd0be582). The latter arrived during review. Run the [AJ-082 appendix](https://github.com/NotMyFault8/AccurateJob/blob/31e5ea8c41cb33f7e2c853952d3d743e787854c2/docs/aj082-spec.md) against the PR source in a disposable directory. Use the locked dependencies, import the PR’s `src` and `tests`, unset both provider keys and disable dotenv. This branch contains documentation only. Paths below are relative to `src/accuratejob/` unless prefixed otherwise.

## 1. The original 14 cases

All 14 failed on `f94c44f`. **7 passed, 7 failed on `c5823ad`. All 14 passed on `4e35c72`.** The new cases below are counted separately.

| # | Case | c5823ad | 4e35c72 |
|---|---|---|---|
| 1 | P0-01 OpenAI · original letter | Pass, no name | Pass |
| 2 | P0-01 Anthropic · original letter | Pass, no name | Pass |
| 3 | P0-01 OpenAI · facts | Pass, no name | Pass |
| 4 | P0-01 Anthropic · facts | Pass, no name | Pass |
| 5 | P0-02 `auto` at night | Pass, zero calls | Pass |
| 6 | P0-02 `local` at night | Pass, zero calls | Pass |
| 7 | P1-06 Anthropic SDK HTTP 503 | Pass, one send | Pass |
| 8 | P1-07 cloud settings | Fail, accepted a file containing a test key | Pass |
| 9 | P1-07 local settings | Fail, accepted a file containing a test key | Pass |
| 10 | P1-01 stop during launch | Fail, terminate count 0 | Pass |
| 11 | P1-05 `--config other.yaml` | Fail, changed default file | Pass |
| 12 | P2-02 `local` status | Fail, claimed cloud active | Pass |
| 13 | P1-08 `must=0, nice=1` | Fail, division by zero on required skills only | Pass |
| 14 | P1-08 `must=-1, nice=1` | Fail, negative accepted | Pass |

**Passing paths.** `tailoring/rewriter.py:304–331` separates returned drafts from signed local text. `tailoring/letters.py:179–185,235–264` shortens the unsigned body. `tailoring/scope.py:38–50` filters remarks. `llm.py:224` disables SDK retries. Keep `tests/test_signature.py`, `tests/test_no_cloud.py` and `tests/test_release_gate.py` covering retries, escalation, local fallback, digest binding and export. The HTTP transport tests cover 408, 409, 429, 500, 503 and connection failure.

**Night policy passes.** `model_profiles.py:67–97` and `nightly.py:39–46` enforce local routing after overrides. Without explicit true, both providers stay off even with a custom local definition and a failed local model. Preserve the selected local model. Keep the whole-night positive control with an authorized cloud profile and no style profile.

## 2. P0 · A locally added signature reaches a later application (G07, G20)

**Observed on both commits.** With no style profile or original letter, use `tests/test_release_gate.py` and the fictional jobs. The profile alone contains `MARKFIRST MARKLAST`. Generate the Maple Freight Analytics letter from facts, add only a greeting, learn it, then confirm that entry in the answer bank. Run the remaining jobs. Kingfisher Bikeshare and Cedar Lane Health Data select the learned letter. The user approved reuse of the text and never typed the name. The automatic signature now appears in BASE on the very first request and again on retry.

Each provider independently recorded **0/7** signed requests on the first run and **4/16** after approval (two initial requests and two retries). With approval withheld the second run had **0/14**. No live transmission occurred. `docs/network.md:20` says names are included only when written there by the user. Scope is an approved learned letter chosen as a base, with cloud writing otherwise allowed.

`learn.py:65–103` stores the signed final verbatim with `approved=False`. `ui/api.py:839–869` preserves learned metadata on confirmation. `tailoring/retrieval.py:43–57` replaces employer and role only. `pipeline.py:188–195` selects a base. `tailoring/rewriter.py:194–212,268,304–321,345–357` interpolates the entire answer before any retry filter can help. `tests/test_release_gate.py:103–157` ends after one run and only requires a resume export. `tests/test_signature.py:67–71` checks an already signed input for duplicate output.

## 3. Rework order and acceptance for Claude

1. **P0, cross-application signature.** Keep the user's final and approval record intact. Carry the provenance of automatic signatures through learning and UI saves. Build a separate unsigned representation for reuse before constructing any cloud prompt. Handle legacy learned entries and profile name changes. If the origin cannot be established, keep that item local. Avoid global replacement of names in prose. Run the appendix before and after the fix. Exercise both providers, edited greetings, retries, escalation, a changed name, an old entry, an already handwritten name and local fallback. Check every serialized request and feedback, require a real reuse path and a clean cloud positive control. The final letter, digest, DOCX and PDF must agree with exactly one intended signature. Preserve manual edits.

2. **P1, G08.** `ui/api.py:173–182,190–213` and `privacy.py:32–42`. A single `api_key: DUMMY-CANARY` is now rejected. Append a second `api_key: null` in the same mapping or repeat the enclosing `llm` mapping with an empty value `{}`. Safe loading retains the last value. Raw backup still copies the earlier dummy marker. On `4e35c72`, all four `tests/test_settings_files.py` save paths accepted both fixtures (8/8). Reject ambiguous duplicate keys at every depth in the old and proposed document before any write. Require unchanged bytes, no backup or temporary copy and no marker in errors or logs. Verify an ordinary clean edit still backs up and saves.

3. **P1, process cleanup.** `ui/api.py:292–318,444–461`, `ui/server.py:272–295,332–346`, `local_models.py:187–206`. Send SIGTERM after a stand-in child starts and before launch returns. It outlived its parent 3/3 times on `c5823ad`, 0/3 on `4e35c72`. Normal registered cleanup passed. The lock, ending flag and wait after kill work. One remaining fault is that the list is cleared before the loop. A simulated `OSError` from the first terminate leaves the second terminate count at zero. Isolate each cleanup failure, keep unresolved handles for retry, bound waits, aggregate sanitized errors, and never stop a pre-existing server. Test two children, an error on the first, concurrent quit and SIGTERM, a late start and repeated cleanup. Assert actual PIDs and ports. `scripts/check_app.py:85–120,153–161` waits for readiness, so also exercise quit during startup.

4. **P1, profile semantics.** `model_profiles.py:67–87`, `tests/test_no_cloud.py:33–38`, `tests/test_model_default.py:61–85`, `CHANGELOG.md:41`. A legacy `offline` name falls back to local. Defining `model_profiles.offline` explicitly selects the custom profile instead. With a cloud backend and tier, two tasks × normal and escalated requests produced four mock calls per provider interactively and four at night with permission. Without night permission the count was zero. This is a reserved-name ambiguity, not a failure of the night switch. Preserve a custom local backend but forbid cloud for `offline`, or reject conflicting settings explicitly. Cover both explicit and implicit `offline` and align both languages.

5. **Keep the seven repaired cases green.** `cli.py:480–507`, `ui/api.py:335–385`, `config.py:94–105`, `skill_evidence.py:382–399`. Verify the named file alone changes, saved choices are distinguished from active routing and invalid weights are rejected. Test a posting with one priority only and score bounds. Do not introduce a second scoring function. Run the entire suite and all three CI checks at the same SHA. Every new regression test must fail on the affected snapshot for the stated reason before it passes on the fix.

## 4. Evidence and handoff

`c5823ad` · [CI](https://github.com/NotMyFault8/AccurateJob/actions/runs/51709988118) completed on Ubuntu (1,936 passed, 2 skipped) and macOS (1,935 passed, 3 skipped). [App check](https://github.com/NotMyFault8/AccurateJob/actions/runs/51709988143) passed. Local suite matched macOS.

`4e35c72` · Local suite 2,105 passed, 3 optional DSPy skips. [App check](https://github.com/NotMyFault8/AccurateJob/actions/runs/51711195603) passed launch, sample run, DOCX/PDF resume exports, restart persistence, native quit and SIGTERM, child and port checks with a model stand-in. [CI](https://github.com/NotMyFault8/AccurateJob/actions/runs/51711195601) Ubuntu 2,106 passed, 2 skipped. macOS tests were queued at this checkpoint. Require completed success on the target commit.

## Appendix · A two-run regression test

In an isolated PR snapshot, save this block as `tests/test_aj091.py` and run `python -m pytest -q tests/test_aj091.py`. Use the PR’s locked environment with both keys unset. On `4e35c72` the two approved cases fail at the last assertion and both unapproved controls pass. Keep the positive controls and the check that the learned entry was used. For a deliberate local-only fallback, additionally assert that this letter never went to a provider.

```python
"""AJ-091. Run in a disposable PR snapshot with the locked test dependencies."""
import json
import pytest
import yaml
from accuratejob import config
from accuratejob.learn import learn
from accuratejob.ui.api import App
from test_release_gate import NAME, ROOT, cloud, outside, run, workspace


@pytest.mark.parametrize("approved", [False, True])
def test_learned_letter_keeps_automatic_signature_local(tmp_path, monkeypatch, cloud, outside, approved):
    monkeypatch.setattr(config, "_load_dotenv", lambda *args: None)
    sent, state = cloud
    s = workspace(tmp_path, "http://127.0.0.1:9", None, state["provider"])
    s.raw["llm"]["local"] = {"backend": "none"}
    bank = s.data_dir / "answer_bank.yaml"
    answers = yaml.safe_load(bank.read_text())
    answers["answers"] = [a for a in answers["answers"]
                          if a["question_type"] not in ("cover_letter", "letter_opening")]
    bank.write_text(yaml.safe_dump(answers))
    jobs = json.loads((ROOT / "samples/jobs.json").read_text())
    sample = tmp_path / "input.json"
    sample.write_text(json.dumps(jobs[:1]))
    run(s, sample=sample)
    marks = NAME.split()
    assert sent and not any(m in r for r in sent for m in marks)
    letter = next(s.output_dir.rglob("cover_letter.md"))
    original = letter.read_text()
    assert original.count(NAME) == 1
    letter.write_text("Dear Recruiting Team,\n\n" + original)
    assert learn(s, letter.parent)["added_to_bank"] == 1
    answers = yaml.safe_load(bank.read_text())
    item = answers["answers"][-1]
    assert item["approved"] is False and item["learned_job_id"]
    item["approved"] = approved
    app = App(tmp_path, probe_ollama=False)
    try:
        monkeypatch.setattr(app, "settings", lambda: s)
        app.save_answers(answers)
    finally:
        app.tasks.close()
    sent.clear()
    sample.write_text(json.dumps(jobs[1:]))
    run(s, sample=sample)
    packages = [json.loads(p.read_text()) for p in s.output_dir.rglob("package.json")]
    used = [p for p in packages if (p.get("cover_letter") or {}).get("base_answer_id") == item["id"]]
    assert bool(used) is approved and sent and not outside
    assert not [(i, m) for i, r in enumerate(sent) for m in marks if m in r]
```
