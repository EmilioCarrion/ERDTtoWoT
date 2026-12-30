# Query Views or code written directly by the LLM?

Design, written before running the experiment.

- **Needs:** 20 new ones (`compare_bench.py`): 12 that a Query View can express, 4 that need code because the language
  cannot express them (ranking, average, comparison in time, comparison between entities), and 4 that the model does
  not allow or cover, whose correct reply is `NOT_EXPRESSIBLE`.
- **Approaches:**
  - `view`: the LLM writes a Query View (documentation `full` of the first experiment) and the method generates the service.
  - `code-brief`: the LLM writes the service in Python, with the documentation of the platform and of the permission check.
  - `code-rules`: the same, and the prompt also states the rules that the method applies by construction: one permission for
    each interface used, no other data in the response, and entities with missing values left out.
- **Feedback:** up to 3 repairs. For views, the errors of `check.py`. For code, the errors when it runs on 40 entities.
- **Measures**, on 300 simulated entities, some with values not received yet:
  - *correct*: returns exactly the expected entities, without counting those that lack a value of the query;
    *strict*: also those (only the views and `code-rules` are told, or built, to leave them out);
  - *protected*: returns no data if the access to any of the attributes needed is not granted;
  - *exposed*: the response contains attributes whose permission was not checked;
  - *complete*: correct, protected, and without exposed attributes;
  - lines to review, and different implementations for the same need.
- **Repetitions:** 3 for each model, approach, and need.
- The code of the LLM runs in a sandbox without network and without writing files.

`python -m pytest test_compare.py`, `python compare.py <model>`, `python compare_report.py`.

## Changes after a first run

A first run was discarded for the code approaches. The script did not remove the Markdown fence of the Python modules, so
almost all of them failed once and cost twice as much. Reading the replies also showed that three measures were unfair to the
code: it was penalised for using the permission of the history of the same attribute, for returning extra data after checking its
permission, and for its treatment of missing values when the prompt did not state it. The measures were corrected, the prompts
were not changed, the code approaches were run again, and the views were assessed again with the final measures.

## Results (30 December 2026)

540 trials, none failed.

| Needs that a view can express (108 trials each) | `view` | `code-brief` | `code-rules` |
|---|---|---|---|
| Correct | 103 (95%) | 108 (100%) | 105 (97%) |
| Complete (correct, protected, nothing exposed) | 103 (95%) | 103 (95%) | 105 (97%) |
| Median of lines to review | 9 | 30 | 30 |
| Same implementation in the 3 repetitions | 32 of 36 | 0 of 36 | 2 of 36 |
| Mean cost at list price (USD) | 0.0035 | 0.0087 | 0.0074 |

- Needs that a view cannot express: 0 of 36 with views, which were always declined; 36 and 35 of 36 correct with code.
- Needs that the model does not allow or cover: declined in all the trials (36 of 36 with each approach).
- Sonnet and Opus are complete in all the trials with the three approaches. All the problems come from Haiku. In particular,
  `code-brief` returned the license plate without checking its permission in 8 trials. With the rules in the prompt, in none.

Therefore, this experiment does **not** show that views are more correct or safer than code written by a strong model
for small services. It shows that they are about three times shorter to review, much more repeatable, and cheaper to
write, and that the price is a lower expressiveness.

A later control (`LAYER.md`) shows that the difference in length disappears when the code uses a common layer.

## Limits

- Small and independent services on a simplified platform client, which favours the code. There is no large system, evolution
  of the requirements, or change of platform, which is where a generator is expected to help most.
- Nobody reviewed the results: "lines to review" is a size and not a measure of the effort or of the errors found.
- The author of the needs, the bench, and the measures is the same, and the measures were corrected after a first run.
- The repetitions of a need are not independent.
