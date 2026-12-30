# What has to be redone when something changes?

Design, written before running the experiment.

- **Initial system:** the 12 services of the second experiment that a view can express, all complete, in two versions: 12 Query
  Views (107 lines) and 12 Python modules (373 lines). Both were written by Opus in the first repetition (`code-rules` for the modules).
- **Changes:**
  1. `platform`: the platform changes the format of the entities and of the history. *Expected to favour the generator.*
  2. `audit`: each access must be recorded. *Expected to favour the generator.*
  3. `business`: trucks out of service must not appear in any result. *Neutral: the views have to be edited too.*
  4. `closest`: two services must return only the 10 closest entities. *Expected to favour the code: a view cannot express it.*
- **Who makes the change:** the LLM receives the whole system and the change, and returns the files or views to modify. It may create
  shared modules. In `platform` and `audit`, the views do not change: the templates of the generator are modified by hand, once, and the
  services are generated again (`evolution-templates.patch`).
- **Feedback:** up to 3 repairs with the errors of the validator (views) or of the execution on 40 entities (code).
- **Measures:** services that are right after the change, out of 12 (expected result, permissions, no exposure, and audit when required),
  and lines added and removed, which is what a person would have to review.
- **Repetitions:** 3 for each model and change.

## Results (30 December 2026)

54 trials, none failed, all accepted at the first attempt. Lines added and removed, and services that are right:

| Change | Method | Code (range of 9 trials) |
|---|---|---|
| `platform` | 6 lines of the generator, 12 of 12 | 53 to 81 lines, 12 of 12 |
| `audit` | 8 lines of the generator, 12 of 12 | 36 to 105 lines, 12 of 12 |
| `business` | 12 lines of 4 views, 12 of 12 | 47 to 64 lines, 12 of 12 |
| `closest` | declined for the 2 services affected | 48 to 73 lines, 12 of 12 |

The three models made all the changes correctly in the code. The difference is in the amount to review, and not in the correctness.

Limits: the templates were changed by hand, by the author of the bench, and a line of a template is harder to read than a line of
a service. The change of platform was run on a simulated client. The system is small, and the four changes were chosen by the author.
A first run of the code was discarded, because the script only kept the first file when the reply had several.

The services of this experiment do not share any code, which favours the method in `platform` and `audit`. A later control
(`LAYER.md`) shows that the difference in these two changes comes from centralising, and not from the models.
