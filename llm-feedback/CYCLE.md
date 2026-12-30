# The rest of the cycle: ERDT models, complete chain, and declared logic

Design, written before running the experiments.

## Experiment 4: from a description to the services
- **Scenarios** (`scenarios.py`): the literal task that the 24 participants of the experiments of the IST article received, and five
  new ones in other domains, written in the language of the business. The text gives the names of the entities and attributes, but
  not the constructs: the LLM must decide what is historical or derived, what can be consulted, what updates the twin, what the
  twin sends, and the cardinalities. Some data must not be accessible, and some of the text is irrelevant.
- **Task:** the LLM writes the ERDT model in a textual form of the metamodel. `erdt_check.py` validates it, the transformation of the method
  generates the Thing Models, and these are validated against the schema of the W3C.
- **Conditions**, from the same first attempt: `none` and `errors` (up to 3 repairs).
- **Measures:** *valid*; elements of the reference model that are present, missing, and extra, by construct; *perfect* (no difference).
- **Complete chain** (five new scenarios): on its own final model, the LLM writes the views for three needs. The services are
  generated and executed on 200 simulated entities. A service is right if it returns exactly the expected entities.

## Experiment 5: completing the declared logic
- **Tasks:** the conditions of the outgoing events and the computations of the derived attributes of the five reference models.
- **Task of the LLM:** one Python function for each, from the text that the model declares and the entity.
- **Feedback:** checks derived from the model alone (type of the result and behaviour when values are missing), up to 3 repairs.
- **Measure:** same result as the reference function in 400 random cases, which the LLM never sees.

Three models and three repetitions in both experiments. The review by domain experts is not simulated: it needs people.

## Corrections of the bench after the first run
The three models gave the same "wrong" answer in three places, and in all of them the defect was in the material:
- The second need of the wind farm asks for names that *start* with '90', which the language cannot express. Declining it is the right answer.
- The computation of `total_power` does not say what happens when the power of a turbine is missing. Unknown is also accepted.
- The number of a bed can be a String or a Number. Its type is not assessed.

The stored answers were assessed again. They were not requested again, because the LLM had not received any error in these cases.

## Experiment 6: descriptions with gaps
Designed after Experiment 4 and before running it. With complete descriptions the models hardly fail, so Experiment 4 says little about
what the review of the expert is for.
- **Material:** the five new scenarios with one gap each time (`GAPS`, 15 in total): 5 missing rules (such as the threshold of an event),
  6 missing decisions (such as a cardinality or who can consult a value), and 4 contradictions.
- **Conditions:** `plain`, the prompt of Experiment 4; `questions`, the same prompt and the possibility of adding questions for the expert.
  The complete descriptions are also used in `questions`, as a control.
- **Measures:** gaps for which there is a question on the affected element and decision; other questions, in the texts with a gap and in
  the control ones. In `plain`, whether a missing threshold or rule is invented (figures that are not in the text).

## Results
Obtained with `cycle_report.py` (`cycle.txt`) and `gaps_report.py` (`gaps.txt`; with `--read` it prints all the questions).

- **Models.** All of them (54) are valid at the first attempt. The task of the participants is complete in the 9 trials. In the new
  scenarios, 43 of 45 models are identical to the reference; the other two (Haiku) add an event or an interface that nobody asked for.
- **Complete chain.** 132 of 135 needs are right, and 41 of 45 chains do not have any error. Haiku had to repair 14 views. The errors
  that remain are of Haiku: a need that it declined without reason, and "more than one heart rate" read as "more than one reading" (twice).
- **Logic.** 105 of 108 functions are right, all of them without contract errors. The other three are the same one, by Haiku: it looks for
  the turbines with the name of the entity and not with that of the relationship, so the total is always unknown or zero. The checks
  derived from the model do not detect it, because unknown is an acceptable answer.
- **Gaps.** With the possibility of asking, there is a question for 123 of the 135 gaps: all the missing rules (45) and contradictions (36),
  and 42 of the 54 missing decisions. Without it, the model warns in 27 of 135, never about a missing decision. All the 135 models
  are valid. When the text does not say who can obtain the name of a patient, 4 of 9 models make it accessible without warning.
- 7 of the 12 gaps without a question are the same: nothing says how a painting changes room.

The first automatic count gave 110 of 135. All the questions were read, and 13 of the 25 misses did ask about the gap with
another label (for example, `event` instead of `update`) or element. `GAPS` was extended with those labels. The hits were also read.

Limits: one reference per scenario, prepared with an LLM of the same family; the names of entities and attributes are in the text; the
gaps are planted and there is only one each time; and the LLM knows that a person will read its questions, but nobody answers them.
