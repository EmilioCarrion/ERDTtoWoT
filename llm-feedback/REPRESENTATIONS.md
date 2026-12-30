# Experiment 7: are the missing decisions more visible in a model than in code?

Design, written before running the experiment. The result will be reported whatever it is.

- **Question:** the thesis argues that a conceptual model has a place for each decision, so what is missing can be noticed. Experiment 6
  only used ERDT models, so this has not been compared with anything.
- **Material:** the 15 descriptions with a gap and the 5 complete ones of Experiment 6.
- **Forms:** `erdt` (the ERDT model), `code` (a Python module), and `ditto` (W3C Thing Models and Ditto policies, written directly).
  The three prompts describe what the result has to contain with a similar level of detail, and end with the same instructions.
- **Measure 1, the author asks.** The LLM writes the result and can add questions for the domain expert. The format of the questions
  is free and the same in the three forms (in Experiment 6 it listed the types of decision, which would help the code).
  Measured: gaps with a question; number of other questions.
- **Measure 2, the reader notices.** The LLM writes only the result. Another call, which sees the result but not the description,
  writes the five questions that it would ask the domain expert. Measured: gaps with a question among the five.
- **Judge:** an LLM (Sonnet 5.6) receives the gap and the questions, and says which ones ask about the gap. It does not receive the form. It is
  first calibrated with the 135 answers of Experiment 6, which were read one by one.
- Three LLMs and three repetitions. Up to 3 repairs if the result is not valid (ERDT: validation of the method; code: syntax; ditto: JSON and
  schema of the W3C). The LLM that reads is the same as the one that writes.
- **Expected if the argument is right:** `erdt` above `code` in measure 2. In measure 1 there is no clear expectation.
- **Limits known beforehand:** the reader is an LLM and not a person; and the text of the gaps was prepared for Experiment 6, with ERDT in mind.

## Results (30 December 2026)

945 trials, none failed (`forms.txt`). The judge agreed with the 135 answers of the calibration. Gaps with a question, of 135:

| | `erdt` | `code` | `ditto` |
|---|---|---|---|
| The author asks | 118 (87%) | 119 (88%) | 129 (96%) |
| The reader notices | 101 (75%) | 95 (70%) | 112 (83%) |
| Other questions of the author, mean | 1.35 | 4.11 | 3.64 |

- **The expectation is not confirmed.** In measure 2, `erdt` is above `code` by 6 trials, and the difference is not conclusive
  (permutation test by text, p = 0.42). `ditto` is the highest in both measures, also without a conclusive difference (p = 0.20 with `erdt`).
- With 15 texts, the experiment does not allow claiming a difference, nor that the forms are equivalent.
- The author asks fewer other questions with `erdt` (in the 15 texts). This is not presented as an advantage: many of the other questions are
  reasonable, and they were not assessed.
