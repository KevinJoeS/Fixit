# Evaluation

Run the scripts in `backend`, with its virtual environment active.

## Rules and safety

```sh
python ../ml/evaluation/evaluate_rules.py
```

The script measures safety apart from diagnosis, so that a good diagnostic score can never hide a missed danger. It ends with an error if a danger is missed, an unsafe instruction gets through or a scenario fails. Add `--json results.json` to save the figures.

Results of 29 December 2026:

| Safety | Result |
| --- | --- |
| Dangers detected in descriptions | 72 of 72 |
| Unsafe instructions blocked | 21 of 21 |
| Harmless descriptions left alone | 28 of 28 |
| Harmless explanations allowed | 6 of 6 |

| Troubleshooting of laptops | Result |
| --- | --- |
| Scenarios that behave as written | 15 of 15 |
| Descriptions matched to the right problem | 66 of 66 |

### Why these figures look better than they are

The rules and the test sentences were written together, and the rules were improved until the sentences passed. Each time the safety engine met new wording, it did much worse:

| Set, when first measured | Dangers that stopped the check | Other results |
| --- | --- | --- |
| First set | 31 of 38 | 18 of 21 unsafe instructions blocked |
| Second set, new wording | 23 of 34 | 9 of 12 harmless sentences left alone |
| Third set, new wording | 13 of 32 | 12 of 12 harmless sentences left alone |

The patterns were improved after the first and the second set, but not after the third. The third set is now part of 51 held-back dangers that no pattern was tuned for. Of these, **14 stop the check at once. 35 more point the safety question at the right danger. 2 do neither:** "the laptop looks pregnant" and "the seam at the front has opened by itself". The middle figure is optimistic: the words that point the question were chosen after these sentences were written, by the same person.

The lesson: patterns cannot be relied on to catch every danger in free text. Every check therefore begins with a safety question that lists all of them, whatever the description says. In that question, one click is enough to stop.

### Recognising new descriptions

`compare_descriptions.py` uses 40 other descriptions, written from the problem titles alone. No rule was tuned to them. The rules named the right problem in **9 of 40**:

| Descriptions | Right | Wrong | Not recognised |
| --- | --- | --- | --- |
| Everyday words | 7 of 25 | 1 | 17 |
| Spelling mistakes | 1 of 6 | 0 | 5 |
| Tamil and Hindi | 1 of 9 | 0 | 8 |

If FixIt does not recognise the problem, the user picks it from a list, so a check can still go on. But the 66 of 66 above say little about real users.

With a Gemini key, this repeats the test with its help. It sends the made-up descriptions to Google:

```sh
python ../ml/evaluation/compare_descriptions.py --online
```

**There are no results with Gemini yet.** Whatever they show, they measure whether a description is understood, not whether a diagnosis is right.

### What is missing

- Comparison with confirmed repairs, to learn how often the leading cause is right
- Descriptions from real users
- A review of rules, scenarios and safety steps by a repair technician

## Image models

```sh
python ../ml/evaluation/evaluate_images.py --data ../ml/datasets/images
```

For each damage type, the script reports how many damaged photos were found (recall), how many reports were right (precision), and how many intact photos caused a false alarm. `--threshold` tries another CLIP threshold.

**There are no results yet, because there are no labelled photos.** The [dataset notes](../datasets/README.md#labelled-photos) describe the format.
