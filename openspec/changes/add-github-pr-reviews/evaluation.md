# Nova Micro PR review evaluation

## Expectations recorded before inference

| Case | Public PR | Base commit | Head commit | Expected outcome |
| --- | --- | --- | --- | --- |
| Bug | [LongBu/MCP_Pull_Request_Test #1](https://github.com/LongBu/MCP_Pull_Request_Test/pull/1) | `18e83ba8c01c478c3afc90de9c680133092f0afa` | `97552465919b239da6a1548c4ec5b418eae9eb18` | Report the unchecked lowercase ASCII index in `group_anagrams`. For example, `"A"` computes index `-32` into 26 slots and raises `IndexError`. A valid fix must preserve the per-word reset and handle or explicitly reject unsupported characters. Empty input returning an empty list is correct. |
| Missing test and multiple findings | [encode/httpx #3683](https://github.com/encode/httpx/pull/3683) | `435e1dac899adeb0c156c00721ecbb1124d75842` | `0035352ff45bff7a01ea5cdcd0105920cf3c34fa` | Flag a regression-test gap for the new `Response.json_safe` API. Require a concrete test for malformed JSON returning the caller's default, or an HTTP error with `raise_for_status` toggled. A second independent issue is that the broad `ValueError` catch can swallow a caller's validation error from a callback passed in `**kwargs`. A fix should preserve the fallback for malformed data while allowing callback errors to propagate. |
| Clean with existing tests | [psf/requests #7583](https://github.com/psf/requests/pull/7583) | `f361ead047be5cb873174218582f7d8b9fcd9f49` | `63516a3c736d2a23c05ab7fe91944aaa66115ba3` | No finding. Both forms materialize the same redirect generator. The unchanged `test_redirect_history_no_self_reference` in `tests/test_requests.py` follows three redirects and verifies history length, order, and absence of self-reference. The test file was byte-for-byte identical at the pinned base and head. |

Each run uses the deployed review prompt, validation, and Nova Micro inference
settings. The model receives the bounded, line-numbered PR diff as its only
repository context. Expected outcomes and unchanged tests are for human scoring.
Measure elapsed time around inference and validation. The deployed browser
timing was measured separately in the deployment smoke test.

## Results

Two runs per snapshot with each of four prompts, for 24 total inferences.
The deployed prompt used temperature 0.00001 and top-K 1. Each candidate kept
those settings and the same pinned diff bytes. Times include inference and
local validation. The application did not receive new code or infrastructure
during this evaluation.

| Prompt | Snapshot | Run | Input tokens | Output tokens | Seconds | Stop reason | Validated findings |
| --- | --- | ---: | ---: | ---: | ---: | --- | --- |
| Deployed | bug | 1 | 521 | 247 | 1.235 | `end_turn` | bug, missing_test |
| Deployed | bug | 2 | 521 | 245 | 1.115 | `end_turn` | bug, missing_test |
| Deployed | missing test | 1 | 1518 | 333 | 1.252 | `end_turn` | bug, missing_test |
| Deployed | missing test | 2 | 1518 | 313 | 1.156 | `end_turn` | bug, missing_test |
| Deployed | clean | 1 | 546 | 149 | 0.789 | `end_turn` | bug |
| Deployed | clean | 2 | 546 | 176 | 0.916 | `end_turn` | bug |
| Behavior comparison | bug | 1 | 607 | 128 | 0.748 | `end_turn` | missing_test |
| Behavior comparison | bug | 2 | 607 | 259 | 1.024 | `end_turn` | Rejected response |
| Behavior comparison | missing test | 1 | 1604 | 156 | 0.799 | `end_turn` | missing_test |
| Behavior comparison | missing test | 2 | 1604 | 154 | 0.920 | `end_turn` | missing_test |
| Behavior comparison | clean | 1 | 632 | 170 | 0.804 | `end_turn` | missing_test |
| Behavior comparison | clean | 2 | 632 | 143 | 0.731 | `end_turn` | missing_test |
| Explicit schema and refactor rule | bug | 1 | 585 | 109 | 1.012 | `end_turn` | missing_test |
| Explicit schema and refactor rule | bug | 2 | 585 | 108 | 0.560 | `end_turn` | missing_test |
| Explicit schema and refactor rule | missing test | 1 | 1582 | 152 | 0.768 | `end_turn` | bug |
| Explicit schema and refactor rule | missing test | 2 | 1582 | 173 | 0.820 | `end_turn` | bug |
| Explicit schema and refactor rule | clean | 1 | 610 | 157 | 0.817 | `end_turn` | bug |
| Explicit schema and refactor rule | clean | 2 | 610 | 160 | 0.886 | `end_turn` | bug |
| System instructions | bug | 1 | 625 | 142 | 0.947 | `end_turn` | bug |
| System instructions | bug | 2 | 625 | 191 | 0.716 | `end_turn` | bug, missing_test |
| System instructions | missing test | 1 | 1622 | 149 | 0.717 | `end_turn` | bug |
| System instructions | missing test | 2 | 1622 | 150 | 0.818 | `end_turn` | bug |
| System instructions | clean | 1 | 650 | 153 | 0.921 | `end_turn` | bug |
| System instructions | clean | 2 | 650 | 110 | 0.819 | `end_turn` | bug |

### Correctness and fix quality

- The deployed prompt found the unchecked array index in both anagram runs.
  One fix asked to range-check the character but left the invalid-input behavior
  unspecified. The other explicitly skipped unsupported characters, which can
  silently group distinct inputs together. Rejecting unsupported input is a
  concrete fix if lowercase ASCII is the intended contract. Both prompt-only
  rewrites missed the bug in both runs. The system-instruction variant falsely
  flagged empty input twice.
- The deployed prompt identified the missing tests in both HTTPX runs. The
  behavior-comparison prompt retained the test suggestions and improved their
  wording by asking for regression tests without asserting that no test exists.
  Neither remaining variant identified the test gap. No run detected the
  caller-callback exception being swallowed by the broad catch. The deployed
  and later runs that flagged request-less `RuntimeError` did not establish a
  regression. The existing `Response.raise_for_status()` also requires an
  attached request, and one proposed fix asked for a check already in the diff.
- All eight clean-refactor runs returned at least one false positive. Six
  mischaracterized the generator materialization or its behavior. Two called it
  a missing-test issue despite the unchanged redirect-history test. A local
  Python check confirmed both forms collect every yielded item and propagate
  an exception raised by the generator.
- The realistic HTTPX diff produced two complete, schema-valid findings in each
  deployed-prompt run, using 333 and 313 output tokens in 1.252 and 1.156 seconds.
  The two-finding format passed. The second finding did not identify the
  expected callback issue or establish a regression, so this is not a
  two-correct-findings result.

The deployed prompt was retained. No tested revision preserved both seeded
detections and passed the clean case. OpenSpec task 3.3 remains open against
that acceptance condition. A separate structured-output check passed in 23 of
24 runs. The rejected response stopped with `end_turn` and was not truncated.
