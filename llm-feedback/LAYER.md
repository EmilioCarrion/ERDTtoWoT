# Control: code on a common layer

Design, written before running it.

- **Reason:** in the experiments 2 and 3, each Python service is independent and repeats the access to the data and the check of the permissions.
  A good team would put that in a shared module. Without this control, the advantage of the method (few lines, one place, permissions always
  checked) could come from having something in common and not from the models.
- **Layer:** `layer/common.py`, written once, before the experiment and not by the LLMs under test. It has what the generator also provides: permissions, format of the platform, values not received,
  distance, and zones. It has a single entry point, so that a change that affects all the services can be made in one place.
- **Comparison:** the 20 needs of experiment 2, with a new approach, `code-layer`. The LLM receives the source of the layer. Same LLMs, repetitions,
  feedback, and assessment.
- **Changes:** the four changes of experiment 3 on the 12 services that Opus writes on the layer in its first repetition (as in the original system).
  The wording is the same, except for the function that receives the new parameter in `audit`.
- **Expected:** `platform` and `audit` need about as few lines as with the generator. If so, the thesis cannot attribute that advantage to the
  models: it comes from centralising, which the method provides already done. The result will be reported whatever it is.
- **Limit:** the layer was written by the author of the bench, who knew the four changes.

## Results (30 December 2026)

216 trials, none failed: 180 of the needs (`comparison.txt`) and 36 of the changes (`evolution.txt`).

| | `view` | `code-brief` | `code-layer` |
|---|---|---|---|
| Needs that a view can express, complete | 103 of 108 | 103 of 108 | 104 of 108 |
| Attributes returned without checking the permission | 0 | 5 | 0 |
| Median of lines to review | 9 | 30 | 10 |
| Same implementation in the 3 repetitions | 32 of 36 | 0 of 36 | 7 of 36 |
| Needs that a view cannot express, complete | 0 of 36 | 33 of 36 | 36 of 36 |
| Needs to decline, declined | 36 of 36 | 36 of 36 | 36 of 36 |

| Change (lines, range of 9 trials) | Method | Independent code | Code on the layer |
|---|---|---|---|
| `platform` | 6 | 53 to 81 | 5 to 12 |
| `audit` | 8 | 36 to 105 | 21 to 70 |
| `business` | 12 | 47 to 64 | 20 to 36 |
| `closest` | not expressible | 48 to 73 | 13 to 23 |

- All the changes on the layer were right. `platform` was made in one file in the 9 trials. `audit` was made in one file by Sonnet and
  Opus, while Haiku modified the 13 files.
- **The expectation is confirmed.** The size of each service, the checked permissions, and the changes in one place come from having
  something in common, and not from the models. The layer is also more expressive than the views.
- What remains on the side of the method: the common part is already done, the views are more repeatable and are validated before
  running anything, and a new business rule needs fewer lines.
- The layer has 54 lines, written once, which are not counted in the medians. The changes of the generator belong to the material
  of the experiment, and those of the layer were made by the LLMs under test.
