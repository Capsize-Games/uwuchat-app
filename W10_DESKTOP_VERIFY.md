# Wave 10 desktop verify — airunnerdesktop services suite on new stack

Repo: /home/joe/Projects/airunnerdesktop, branch
release/linux-v1-services-stack @ d5cff3f44406b7b904e0b1bb54335b1c036e626c,
clean before and after (git status empty). Installed: fastapi 0.141.1,
starlette 1.6.0 (`.venv/bin/python -c` import check). No AGENTS.md at
repo root. No repo file edited; logs under /tmp only.

HEAD commit d5cff3f44 touches exactly 4 files (git show --stat):
package/constraints-linux-nvidia-cu129.txt,
release-planning/linux-v1/licenses.md, services/setup.py,
services/tests/test_service_bootstrap.py. No failing test or code path
below is in that diff.

## Run 1 — full suite (verbatim)

Command:
`.venv/bin/python -m pytest services/tests -q -m 'not slow' --ignore=services/tests/test_fp8_scaled_mm.py`
(log /tmp/w10_desktop_full.log, 23979 lines)

- Exit 1. collected 1592 items / 39 deselected / 1 skipped /
  1553 selected.
- FAILURES section (log:23842) names exactly 2 failures (below).
- Anomalie: the final `= N passed ... =` count line is absent from the
  log (grep for `passed` = 0 hits; file ends inside warnings summary,
  no trailing newline). Passed total asserted by derivation + rerun
  below: **1548 passed** = 1553 selected − 2 failed − 3 skipped −
  0 errors (no ERRORS section; FAILURES printed ⇒ test phase ran to
  completion).

### Run 1 passed-total resolution (Wave 10 gap, closed)

Rerun verbatim plus `--junitxml=/tmp/w10_run1_rerun.xml`
(log /tmp/w10_desktop_full_rerun.log, 24130 lines, PYTEST_EXIT=1,
same HEAD d5cff3f44, repo clean before/after):

- The rerun log ALSO ends mid-warnings-summary (mid-word, no trailing
  newline) with no final count line — the stdout truncation at exit
  reproduces deterministically; the junit file (flushed separately)
  is complete and is the count source.
- Junit: tests=1554 (1553 selected + 1 collection-skip pseudo-case
  `::services.tests.test_complexity_report_parity`), failures=4,
  errors=0, skipped=4 ⇒ **1546 passed** in the rerun.
- Rerun failures = the same 2 as Run 1 (scipy env, ollama pull stub)
  plus 2 pytest-timeout flakes, both
  `Failed: Timeout (>30.0s) from pytest-timeout` inside trivial
  filesystem ops (rglob scandir in
  test_no_remaining_imports_of_the_deleted_mixin; /proc cmdline read
  in test_live_paths_finds_this_very_process). Both pass alone:
  `2 passed in 0.15s`. Load flake, not logic; in Run 1 both files
  show all-dot progress (log:23725, 23732).
- The 3 in-run skips are env-deterministic, identical in both runs:
  test_real_falconsai_classifies_synthetic_image (weights not
  cached), test_real_guard_evaluates_neutral_request (weights not
  cached), test_pdf_unreadable_raises_value_error (pypdf not
  installed) — skip guards at test_falconsai_loader.py:172,
  test_qwen_guard_loader.py:229, test_wave2_art_data_fixes.py:598.
  Run-1 log shows the matching `s` outcome markers at exactly those
  files (`....s` after log:3509, `...s` after 5276, `s` in the
  wave2 progress after 23805).
- Therefore Run 1: **1548 passed, 2 failed, 3 skipped** of
  1553 selected (rerun 1546/4/3 differs only by the 2 timeout
  flakes).

## Run 2 — fp8 alone (verbatim)

`.venv/bin/python -m pytest services/tests/test_fp8_scaled_mm.py -q`
(/tmp/w10_fp8.log) — **3 passed in 5.00s**, exit 0. The in-suite fp8
segfault flake named in the d5cff3f44 commit message did not occur in
run 1 either (run 1 completed; fp8 file was excluded by command).

## Run 3 — slow set

Collect: `.venv/bin/python -m pytest services/tests -q -m 'slow' --co -q`
(/tmp/w10_slow_co.log) — 39/1595 collected (1556 deselected).

Excluded precisely (pip dry-run resolution; network/yanked-package
dependent per d5cff3f44 message: yanked airunner-common /
airunner-tts-vendor) — all 33 params of
`services/tests/test_extras_resolve.py::test_extra_resolves_with_pip_dry_run[...]`: 
all, all_dev, all_dev_native, all_native, art, art-python,
computer-use, computer_use, core, desktop, dev, development,
gruut_support, headless, huggingface, linux, llm, llm-native,
llm-weather, llm_weather, melotts, nvidia, openvoice, openvoice_cn,
openvoice_jp, openvoice_kr, openvoice_tw, rag, search, stt-native,
tts, tts-python, windows.

Run: `.venv/bin/python -m pytest services/tests -q -m 'slow' --ignore=services/tests/test_extras_resolve.py`
(/tmp/w10_slow.log) — **1 failed, 6 skipped, 1554 deselected in
23.55s**, exit 1 (6 selected: 2x test_llm_functional, 2x
test_llm_tts_functional, test_stt_transcribe_functional,
test_tts_synthesize_functional; skips include the 1 collection skip).

## Failure classification

| Test | Error (exact) | Class | Evidence |
| --- | --- | --- | --- |
| test_release_p05_data.py::test_hidden_imports_and_collect_parents_exist | ModuleNotFoundError: No module named 'scipy' (find_spec 'scipy._external.array_api_compat.numpy', test:118) | (c) environment | Direct probe: `.venv/bin/python -c "import scipy"` -> same ModuleNotFoundError. d5cff3f44 message already names scipy env failure pre-existing. No fastapi/starlette frame. |
| test_ollama_client_parity.py::test_pull_stream_ends_in_success | ollama ResponseError {"detail":"Not implemented"} 501 on POST /api/pull | (b) pre-existing logic | Route is an intentional stub: legacy_ollama_compat.py:825-828 raises HTTPException(501) ("daemon serves one local model only"). File untouched by d5cff3f44 (4-file diff above). Test landed 1e5fbdb61 (2026-10-27). HTTP layer transports 501 correctly; no 1.x semantics implicated. |
| test_ollama_client_parity.py::test_show_model_parses — PASSED in run 1, FAILED alone (2 failed, 8 passed, /tmp/w10_ollama.log) | assert 'FROM qwen3.5-9b:latest' in 'FROM airunner:latest...' | (c) environment/config | Alone, listed_model='qwen3.5-9b:latest' (local model config) vs in-suite 'airunner:latest' (run-1 log) which matches modelfile (legacy_ollama_compat.py:171 `FROM {model_name}`). Same code, different ambient config; order/state-dependent, not stack-caused. Explains task's "2 ollama parity failures": both reproduce alone, one in-suite. |
| test_llm_functional.py::test_llm_end_to_end_without_gui[qwen3.5-9b] (slow; rerun alone: 1 failed in 16.97s, deterministic 2/2) | AssertionError digits '' != '7'; payload {'message':'','tools':[],'tool_calls':[]} with HTTP 200 (test:43) | (b/c) pre-existing-or-env, NOT (a) | No fastapi/starlette frame; daemon returns well-formed 200 JSON — emptiness is generation content. LLM path untouched by d5cff3f44. Real-9B-model e2e on this box (RTX 5080, 1017/16303 MiB at check). Sub-classification b-vs-c not provable without the forbidden downgrade/old-box run; (a) excluded by traceback shape. |

No failure classifies as (a) new fastapi/starlette 1.x breakage: every
traceback terminates in a missing module, an intentional 501 stub, a
config-dependent string, or an empty generation payload — none in
routing, serialization, TestClient, or ASGI semantics. (The anyio
BlockingPortal DeprecationWarning at starlette/testclient.py:53
appears as warning only, as the commit message records.)

## Verdict

**Suite green modulo named pre-existing/env failures** — for the
not-slow set: 1553 selected, 1548 passed, 2 failures (scipy env,
ollama pull stub), 3 env skips, 0 new-stack regressions found.
(Rerun with junit: 1546 passed; delta = 2 pytest-timeout load
flakes that pass alone in 0.15s.) fp8 alone 3 passed. Slow set: 33
pip-resolve tests excluded by name (yanked packages), of the 6
functional tests 1 deterministic empty-generation failure (b/c,
unresolved sub-cause) and the rest skipped. The Wave 9 conditional
settles: no evidence the fastapi 0.141.1 / starlette 1.6.0 stack
breaks the services suite.

Logs: /tmp/w10_desktop_full.log, /tmp/w10_fp8.log, /tmp/w10_slow_co.log,
/tmp/w10_slow.log, /tmp/w10_slow_rerun.log, /tmp/w10_ollama.log,
/tmp/w10_desktop_full_rerun.log + /tmp/w10_run1_rerun.xml (passed-total
resolution).
