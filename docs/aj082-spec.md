# AJ-082 · Release review and regression specification

English · [简体中文](aj082-spec.zh-CN.md)

**Hold public release.** Reopen G07, G08 and G20. Sixteen gates passed within offline coverage. G13 is deferred by decision. Do not request a real key or call a live model provider. Passing the other gates cannot establish live service availability.

[PR #3](https://github.com/NotMyFault8/AccurateJob/pull/3) · [AJ-081 baseline](https://github.com/NotMyFault8/AccurateJob/commit/f94c44fe4de226576dad2adb2e0cd2a2a7f7d712) · [AJ-038 gate definitions](https://github.com/NotMyFault8/AccurateJob/blob/890dd65189b06c29b4a85b43e1b944f5e0ad7071/docs/aj038-spec.md#L1125-L1166)

AJ-086 records the AJ-082 findings as of 2026-12-25. Paths and lines refer to the PR at `f94c44f`, following `d51d003`. The separate specification branch is based on `main`. Run tests against the PR source. The existing offline suite passed 1,807 tests and skipped three optional DSPy cases. All 14 additional regression cases in the appendix failed on `f94c44f` for the reasons below. These runs used temporary workspaces, synthetic data and simulated providers. They establish behavior under those conditions. No real disclosure or external delivery was observed.

## 1. P0 privacy failures

### P0-01 · A local signature enters cloud retries

`src/accuratejob/tailoring/rewriter.py:207–214,296–316` · `src/accuratejob/tailoring/letters.py:175–181,219–235` · `tests/test_cloud_scope.py:99–113`

Put `MARKFIRST` and `MARKLAST` only in `profile.basics`. Leave the approved base letter unsigned. Supply a long synthetic reply ending in a standalone `[Your Name]` line. Inspect each serialized request from `Wire` in both services. The first request is clean. `sign()` substitutes the profile name before the next prompt embeds the draft. The same happens when shortening a letter based on resume facts. The old fixture put a name in the base or reply and never tested a profile-only name.

| Provider | Original letter, name present by attempt | Resume facts, name present by attempt |
|---|---|---|
| OpenAI | no, yes, yes | no, yes |
| Anthropic | no, yes, yes | no, yes |

**Fix and acceptance.** Keep drafts unsigned through retries, escalation, feedback and shortening. Personalize only after the last possible outbound call. Bind the delivery record to the final local text. All four cases must exercise a follow-up call with zero profile-name markers across all payloads. Also test a valid final draft with one correct local signature, an already signed original, an empty name, a local fallback, and the actual DOCX/PDF output. Preserve the user's own approved wording.

### P0-02 · A customized local profile defeats the nightly cloud restriction

`src/accuratejob/model_profiles.py:61–87` · `src/accuratejob/nightly.py:39–49` · `src/accuratejob/llm.py:379–391` · `tests/test_nightly.py:38–44`

With `nightly.allow_cloud: false`, override `model_profiles.local.llm` with `writing_tier: cloud` and an OpenAI cloud backend. Use a dummy credential and a mocked `_post`, disable local availability and run `apply_profile → night_settings → LLMRouter.complete('rewrite', …)`. Starting with either `auto` or `local` gave one cloud call per case. Unmodified profiles gave zero. The local early return and the fallback to a user-overridable local profile both leave a cloud route available. This probe exercised the actual routing chain, without scheduling a job.

**Fix and acceptance.** Enforce the effective no-cloud decision after all overrides. Preserve the chosen local model. Test both providers with `auto`, `hybrid`, `cloud`, `local`, a custom name and legacy `offline`. Nightly runs without explicit cloud permission and interactive `local` runs must make zero cloud calls, including retries and unavailable-local fallback. Authorized, style-free cloud writing must still work with a fake provider. Include one full nightly run with synthetic materials and no scheduler installation.

## 2. Remaining findings and acceptance

Paths below are relative to `src/accuratejob/` unless otherwise shown. Priority reflects impact on this release. Some findings predate AJ-081.

### Cloud calls and settings

- **P1-06 · `llm.py:218–227`.** One call through the locked Anthropic SDK 2.25.0 with a mock HTTP transport returning 503 sent three identical bodies. `messages.create` mocks hide these attempts. Set the SDK retry budget to zero and let the application control fallback. Expect exactly one transport request on the first transient failure. Verify that subsequent local text and remarks never return to the service. A separate authorized draft retains its own scope. The three calls occurred before local fallback.

- **P1-07 · `ui/api.py:167–182,300–311,331–343,1564–1584`.** Put a dummy `api_key` field in a temporary settings file and switch either local or cloud models. Both dedicated paths accept it. Switching cloud service left the marker in two files, including the backup. The regular editor checks `has_secret`. Validate existing and proposed settings before making backups on every settings path. Reject the operation safely, leave the original unchanged, create no backup and echo no marker. A clean file must still support normal saves and atomic backups.

- **P1-05 · `cli.py:480–499,809–812`, `ui/api.py:300–311`.** In a temporary root, `--config other.yaml setup-cloud --use openai` updated `config/settings.yaml` and left `other.yaml` untouched. Carry the explicit file through read, save, backup, reload and display. Assert that the default file and its backup directory are unchanged. Test the equivalent local model command too.

- **P2-02 · `cli.py:492–500`, `ui/api.py:291–311`.** Saving OpenAI under `local` prints both `OpenAI writes in the cloud` and `Models now: —`. Distinguish saved preference from active routing. A local configuration must report cloud writing as inactive. Default `auto` must still display the new service immediately.

### macOS process lifecycle

- **P1-01 · `ui/api.py:260–277,401–410`, `ui/server.py:264–287,324–338`, `local_models.py:157–175`.** Delay the return of a simulated process after creation. Let shutdown run before batch registration. The stop saw zero processes and sent zero terminations. After launch returned, one owned process remained. Synchronize launch, registration and shutdown. Reject late starts once exiting, reap every owned child even after forceful termination and avoid fresh model probes while quitting. Keep normal stop and restart usable. Test concurrent shutdown twice, two configured addresses and a pre-existing user service that must remain alive.

- **P1-02 · `scripts/check_app.py:63–103,115–148`, `.github/workflows/app.yml`, `tests/test_app_ends.py`.** The SIGTERM test passed. Earlier app runs failed at [quit](https://github.com/NotMyFault8/AccurateJob/actions/runs/51702249176) and [stand-in startup](https://github.com/NotMyFault8/AccurateJob/actions/runs/51702891500). The `d51d003` run was cancelled. The `f94c44f` Mac jobs were pending at AJ-082 review time. Recheck the current head. Require successful Linux and Mac CI plus a complete app run with build, signature check, visible window, four demo jobs, both exports, graceful quit, preserved settings and queue, SIGTERM and no remaining stand-in after either exit. Cleanup in `finally` cannot count as a pass. Record keyboard Cmd+Q, window close, cancel during a task, owned descendants and listener release separately. CI uses `NSRunningApplication.terminate()` and a stand-in. Gatekeeper on a downloaded app and a real Ollama process tree remain separate observations.

### Fetching and release documentation

- **P1-03 · `ats.py:74–91,115–133`, `identity.py:192–194`, `tests/test_outside_requests.py`.** Direct file URLs, covered non-public literals and the redirect callback passed. The code explicitly checks only the written host. DNS destinations and agreement between normalization and connection handling remain unproven. Apply the same public-destination policy to every hop and actual connection. Test with isolated resolution and transport fakes, including public controls, mixed address families, ambiguous encodings and multi-hop redirects. Assert zero disallowed connections. No live target testing was performed.

- **P1-04 · `docs/network*.md:9–17`, `model_profiles.py:78–85`, `cli.py:149–153,542–548`, `ui/api.py:1244–1246,1297–1314`.** Setting only `llm.local.backend` to `none` still yielded Ollama for chat and embeddings under `auto`. `ats.enabled` and `queue.check_open` do not suppress explicit tests and manual checks. Document effective controls for each profile, automatic work, manual requests and status probes in both languages. Assert actual calls with fakes for each documented off state.

- **P2-01 · `CHANGELOG*.md:34–45`, `README*.md:270`, `docs/network*.md:17–23`, `docs/handoff.md`.** Qualify DNS and credential claims until verified. State that failure locks one draft and its subsequent edits. A new independent draft may still use its authorized service. Remove the stale instruction to request credentials from the working handoff when updating it. Preserve the G13 disclosure in the public documents.

### Scoring

**P1-08 · `config.py:94–107`, `skill_evidence.py:382–396`, `config/settings.yaml:53`.** `matching.skill_priority_weights` accepts `{must: 0, nice: 1}`. A posting with only required SQL, Python and Excel triggers division by zero. A negative weight also loads. Validate keys, finite numeric types and range. Either reject a zero-only active group clearly or define a bounded fallback. Exercise only required, only optional, mixed, empty, negative, zero, nonnumeric and nonfinite inputs. Acceptable coverage stays in [0, 1], final score in [1, 5].

## 3. Gate decisions

| Gate | Decision | Scope and evidence |
|---|---|---|
| G01 | Pass | Full style profile stays local, `test_release_gate.py` |
| G02 | Pass | Partial style data, `test_cloud_scope.py`, `config.usable_style` |
| G03 | Pass | Unrelated example answers excluded, `rewriter.py:196–202` |
| G04 | Pass | Personal writing stays local, `test_personal_writing.py` |
| G05 | Pass | Local task backend and identity checks, `test_model_identity.py`, `test_local_gate.py`. P0-02 concerns cloud routing policy under G20. |
| G06 | Pass | Embedding isolation, `test_two_ollamas.py`, `test_local_only.py` |
| G07 | **Reopen** | P0-01 and P1-06. Verify every retry payload and transport count. |
| G08 | **Reopen** | P1-07. Include dedicated saves and backups with a pre-existing dummy secret. |
| G09 | Pass | Credential handling in logs, reports and UI, `test_privacy.py` |
| G10 | Pass | Process environment filtering, `local_models._child_env` and privacy tests |
| G11 | Pass | OpenAI refusal, blank and incomplete responses, `test_cloud_writing.py` |
| G12 | Pass | Claude refusal, blank and truncated responses, same suite |
| G13 | **Deferred** | No real key or live validation. Do not ask for one. |
| G14 | Pass | Scoring cannot authorize a writing claim, `checks/facts.py:101`, `test_relations.py` |
| G15 | Pass | Negation, attribution, numbers and actions on existing fixtures, `test_invented_experience.py`, `test_sentence_verifier.py` |
| G16 | Pass | Failed checks withhold unsupported drafts, `checks/finalize.py`, `test_fact_delivery.py` |
| G17 | Pass | No initial reply keeps the original, `rewriter.py:296–303` |
| G18 | Pass | Unsafe exhausted retries fall back, `rewriter.py:319–332`. Style-only warnings may keep verified text. |
| G19 | Pass | Both provider clients have offline baseline coverage, `test_cloud_writing.py` |
| G20 | **Reopen** | P0-01 and P0-02. Extend the seven scenarios in `test_release_gate.py` with both providers, nightly policy, signatures, errors, final files, logs and exports. |

## 4. Passed checks and B1 boundaries

- AJ-081 changed 13 files. The default `setup-cloud` display, bilingual command syntax, expected missing-model error handling at night and removal of unused code passed review. Package metadata, lockfile, build and ATS version are 0.1.0. Both release drafts and changelogs agree on 241 companies and the unverified live services.

- Directory dry runs on `ae79c59`, `baf56e5` and `c79c01e` reproduced exactly the 241 shipped entries. The last two snapshots have 556 rows, 298 confirmed and 258 pending. Of 247 confirmed rows labeled with supported platforms, Magna lacks a readable board. Lightspeed, Solace, Super.com, Fable and Ritual have namesake boards. The remaining 241 match all fields, with 64 large, 64 medium and 113 small. Zero additions to the shipped list. Without an approved set the mixed batch is rejected. No live revalidation of all boards.

- The full AJ-012 B1 text was unavailable. Freeze current `MatchReport` outputs before changing weights. Reuse `skill_evidence.py:151–152,172–278,321–396` for max-per-skill evidence, tiers and priority. Keep `matching.py:459–557,630–714` as the requirement deduplication and score path. Check repeated evidence across skill and checklist components, no-evidence and experience ceilings, model fallback and ranking changes. Preserve the independent `skill_permission` check. Coordinate `routing.py:150–235`, `pipeline.py:109–165`, caches, historical calibration, UI and reports. These are review recommendations, not approval of a new scoring formula.

## 5. Implementation order and proof

1. P0-01, then P0-02. Verify both providers and negative controls before changing the gate report.
2. P1-06 and P1-07. Count transport attempts and audit all settings writes.
3. P1-03. Validate the actual fetch destinations using offline fakes.
4. P1-01 and P1-02. Resolve the startup race and check the latest packaged app run.
5. P1-05 and P2-02. Persist the correct file and distinguish effective routing from saved preferences.
6. P1-04 and P2-01. Reconcile both languages and effective network controls.
7. P1-08 and the B1 baseline. Test ranking and the writing-permission boundary before expanding scoring.

**Regression rule.** Run every new defect test unchanged against the old and repaired implementations. Record the two SHAs, exact test IDs, expected assertion failures, subsequent passes and full-suite skips. Import errors, unavailable dependencies, unrelated timeouts, collection failures, skips and xfails do not prove a defect. Keep passing controls separately. If the implementation interface changes, use a common adapter that preserves observable assertions. Report CI run IDs and attempts for the same head. Do not merge, publish, enable schedules or use live credentials as part of this specification.

## Appendix

The following stand-alone pytest module is documentation. Extract this Python block to a temporary `test_aj082.py` outside the checkout. In the PR source root with Python 3.12 and locked dev, ui and cloud dependencies, run `PYTHONPATH="$PWD/src:$PWD/tests" .venv/bin/python -m pytest -q -p no:cacheprovider /path/to/test_aj082.py`. The module imports existing test fixtures. Only synthetic data is used. It blocks DNS and socket connections. The 14 cases cover signatures (4), nightly policy (2), SDK calls (1), secret-bearing settings (2), shutdown (1), CLI behavior (2) and weights (2). The other acceptance checks above still need their own evidence.

```python
"""AJ-082 regression checks. Run with dev, ui and cloud dependencies from uv.lock."""
from concurrent.futures import ThreadPoolExecutor
from threading import Event
from unittest.mock import Mock, patch

import anthropic
import httpx2
import pytest
import yaml

from accuratejob import cli, config, local_models
from accuratejob.llm import AnthropicBackend, LLMRouter, OpenAIBackend
from accuratejob.model_profiles import apply_profile
from accuratejob.nightly import night_settings
from accuratejob.skill_evidence import coverage_score
from accuratejob.ui.api import ApiError, App
from test_cloud_scope import JOB, Wire, cover_letter_from_facts, person


@pytest.fixture(autouse=True)
def isolated(monkeypatch):
    monkeypatch.setattr(config, "_load_dotenv", lambda *_: None)
    for key in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY"):
        monkeypatch.delenv(key, raising=False)

    def unexpected(*args, **kwargs):
        pytest.fail("No real network connections in this suite")

    monkeypatch.setattr("socket.getaddrinfo", unexpected)
    monkeypatch.setattr("socket.socket.connect", unexpected)


@pytest.mark.parametrize("provider", ["openai", "anthropic"])
@pytest.mark.parametrize("kind", ["cover_letter", "facts"])
def test_signature_stays_local(provider, kind, monkeypatch, tmp_path):
    draft = ("Dear Hiring Team,\n\n" +
             "I built a weekly sales report in SQL for 12 store managers. " * 30 +
             "\n\nBest regards,\n[Your Name]")
    wire = Wire(provider, monkeypatch, tmp_path, replies=[draft] * 3, local="unused")
    pd = person()
    pd.profile["basics"] = {"first_name": "MARKFIRST", "last_name": "MARKLAST"}
    rw = wire.rewriter(pd)
    hook = "careful checks of every number"
    if kind == "facts":
        cover_letter_from_facts(JOB, wire.settings, pd, wire.llm, wire.bank, [], hook=hook)
    else:
        pd.answers.append({"id": "l", "question": "Cover letter", "question_type": kind,
                           "approved": True, "answer": "Dear Hiring Team,\nI build reports. MARKBASE\nBest regards,"})
        rw.bank.answers = pd.answers
        rw.tailor("Cover letter", kind, JOB, hook)
    assert len(wire.sent) >= 2
    hit = [any(mark in body for mark in ("MARKFIRST", "MARKLAST")) for body in wire.sent]
    assert not any(hit), hit


@pytest.mark.parametrize("profile", ["auto", "local"])
def test_night_forbids_cloud(profile, monkeypatch, tmp_path):
    monkeypatch.setenv("OPENAI_API_KEY", "synthetic")
    cfg = {"active_model_profile": profile, "nightly": {"allow_cloud": False},
           "model_profiles": {"local": {"llm": {"cloud": {"backend": "openai", "model": "dummy"},
                                                "writing_tier": "cloud"}}}}
    path = tmp_path / "other.yaml"
    path.write_text(yaml.safe_dump(cfg), encoding="utf-8")
    effective = night_settings(apply_profile(config.load_settings(path), None))
    router = LLMRouter(effective)
    monkeypatch.setattr(router.local, "available", lambda: False)
    reply = {"status": "completed", "output": [{"type": "message", "content": [{"type": "output_text", "text": "OK"}]}]}
    with patch.object(OpenAIBackend, "_post", return_value=reply) as post:
        router.complete("rewrite", "synthetic", "synthetic")
        assert post.call_count == 0


def test_sdk_one_attempt(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "synthetic")
    sent = []

    def respond(request):
        sent.append(request.content)
        return httpx2.Response(503, json={"error": {"type": "api_error", "message": "mock"}})

    real = anthropic.Anthropic
    with httpx2.Client(transport=httpx2.MockTransport(respond), trust_env=False) as client:
        def factory(**kwargs):
            return real(**{**kwargs, "http_client": client, "base_url": "https://provider.example"})

        monkeypatch.setattr(anthropic, "Anthropic", factory)
        with patch("time.sleep"), pytest.raises(anthropic.APIStatusError):
            AnthropicBackend("fake").complete("synthetic", "synthetic")
    assert len(sent) == 1


@pytest.mark.parametrize("target", ["cloud", "local"])
def test_no_backup_of_secret(target, tmp_path):
    path = tmp_path / "config/settings.yaml"
    path.parent.mkdir()
    original = "active_model_profile: auto\nllm:\n  cloud:\n    api_key: DUMMY-CANARY\n"
    path.write_text(original, encoding="utf-8")
    app = App(tmp_path, probe_ollama=False)
    try:
        with pytest.raises(ApiError) as error:
            if target == "cloud":
                app.use_cloud_model({"backend": "openai"})
            else:
                app.use_local_model({"backend": "ollama", "model": "qwen3:8b"})
        assert "DUMMY-CANARY" not in str(error.value)
        assert path.read_text(encoding="utf-8") == original
        assert not list((path.parent / ".backups").glob("*"))
    finally:
        app.tasks.close()


def test_shutdown_owns_inflight_launch(tmp_path, monkeypatch):
    app = App(tmp_path, probe_ollama=False)
    spawned, release, stopping = Event(), Event(), Event()
    child = Mock()
    child.poll.return_value = None

    def launch(*args):
        spawned.set()
        assert release.wait(5)
        return child

    def stop():
        stopping.set()
        app.stop_ollama()

    monkeypatch.setattr(local_models, "serve_ollama", launch)
    monkeypatch.setattr(app, "ollama_status", lambda: {
        "running": release.is_set(), "servers": [{"running": False, "host": "http://localhost:11434"}]})
    try:
        with ThreadPoolExecutor(max_workers=2) as pool:
            first = pool.submit(app.start_ollama)
            assert spawned.wait(5)
            last = pool.submit(stop)
            assert stopping.wait(5)
            try:
                last.result(timeout=0.5)
            except TimeoutError:
                pass  # A synchronized stop may wait for the launch to finish.
            finally:
                release.set()
            first.result(timeout=5)
            last.result(timeout=5)
        assert child.terminate.call_count == 1 and not app.ollama_procs
        child.wait.assert_called()
    finally:
        release.set()
        app.tasks.close()


@pytest.mark.parametrize("scenario", ["explicit_path", "local"])
def test_saved_choice_and_effective_profile(scenario, tmp_path, monkeypatch, capsys):
    main = tmp_path / "config/settings.yaml"
    main.parent.mkdir()
    other = tmp_path / "other.yaml"
    main.write_text("active_model_profile: local\n", encoding="utf-8")
    other.write_text("active_model_profile: auto\n", encoding="utf-8")
    original = main.read_bytes()
    monkeypatch.setattr(config, "ROOT", tmp_path)
    monkeypatch.setattr(cli, "_setup_logging", lambda *_: None)

    def read(path=None):
        settings = config.load_settings(path or main)
        settings.root = tmp_path
        return settings

    monkeypatch.setattr(cli, "load_settings", read)
    prefix = ["--config", str(other)] if scenario == "explicit_path" else []
    cli.main([*prefix, "setup-cloud", "--use", "openai"])
    out = capsys.readouterr().out
    if prefix:
        assert main.read_bytes() == original
        assert read(other).get("cloud_model.backend") == "openai"
        assert not list((main.parent / ".backups").glob("*"))
    else:
        assert read(main).get("cloud_model.backend") == "openai"
        assert "OpenAI writes in the cloud" not in out
        assert "local" in out.lower() and "openai" in out.lower()


@pytest.mark.parametrize("must,nice", [(0, 1), (-1, 1)])
def test_priority_weights(must, nice, tmp_path):
    path = tmp_path / "settings.yaml"
    path.write_text(yaml.safe_dump({"matching": {"skill_priority_weights": {"must": must, "nice": nice}}}),
                    encoding="utf-8")
    try:
        settings = config.load_settings(path)
    except ValueError as exc:
        assert "skill_priority_weights" in str(exc)
        return
    assert must >= 0, "A negative priority must fail validation"
    rows = [{"priority": "must", "coverage": 1.0}] * 3
    assert 0 <= coverage_score(rows, weights=settings.get("matching.skill_priority_weights")) <= 1
```
