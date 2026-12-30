# Control: code on a common layer

Design, written before running it.

- **Reason:** in the experiments 2 and 3, each Python service is independent and repeats the access to the data and the check of the permissions.
  A good team would put that in a shared module. Without this control, the advantage of the method (few lines, one place, permissions always
  checked) could come from having something in common and not from the models.
- **Layer:** `layer/common.py`, written by hand, once. It has what the generator also provides: permissions, format of the platform, values not received,
  distance, and zones. It has a single entry point, so that a change that affects all the services can be made in one place.
- **Comparison:** the 20 needs of experiment 2, with a new approach, `code-layer`. The LLM receives the source of the layer. Same LLMs, repetitions,
  feedback, and assessment.
- **Changes:** the four changes of experiment 3 on the 12 services that Opus writes on the layer in its first repetition (as in the original system).
  The wording is the same, except for the function that receives the new parameter in `audit`.
- **Expected:** `platform` and `audit` need about as few lines as with the generator. If so, the thesis cannot attribute that advantage to the
  models: it comes from centralising, which the method provides already done. The result will be reported whatever it is.
- **Limit:** the layer was written by the author of the bench, who knew the four changes.
