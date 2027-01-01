# How FixIt decides

Everything on this page is calculated by plain code from the rule files. No model takes part, and the same answers always give the same result. The optional online model can only suggest which problem a description means.

- [Causes and evidence](#causes-and-evidence)
- [The next question](#the-next-question)
- [Repair or replace](#repair-or-replace)
- [E-waste](#e-waste)

## Causes and evidence

Each problem has a list of possible causes. Each answer can speak for a cause, against it, or rule it out:

| Evidence | Strength |
| --- | --- |
| A hint, such as "the problem began after a fall" | 1 |
| A direct observation, such as "another charger works" | 2 |
| Visible damage in a photo, or damage the user confirms | 2 |
| Possible damage in a photo | 1 |
| A test that rules the cause out | decides alone, unless something strong speaks for the cause |

"Not sure" is never evidence. Several photos of the same damage count once. Rejected findings do not count.

The status follows from the sum for and the sum against:

| Status | When |
| --- | --- |
| Supported | More speaks for it than against it, with at least one strong piece of evidence or a lead of 2 |
| Requires professional inspection | The same, but the fault sits inside the device, so only a technician can confirm it |
| Possible | Something speaks for it, but not enough |
| Less likely | More speaks against it than for it |
| Ruled out | A test excludes it |
| Unknown | The check is finished and nothing was found either way |

FixIt shows no probabilities, because it has no data from real repairs to calculate them from. The strengths above only sort the evidence. They are not shown as a score.

A photo can also show damage that does not explain the reported problem. FixIt lists it separately, and it does not influence the questions.

## The next question

After each answer, FixIt looks at the causes that are still open. For every remaining question it adds up how strongly the answers could affect those causes and divides that by the effort: 1 for looking or remembering, 2 for a quick check, 3 for a test that needs time or another item. The highest value wins. Each problem has one fixed opening question.

The questions end when

- no remaining question can change an open cause,
- one cause is supported with a lead of at least 3 over every other open cause,
- the user asks for the result, or
- the safety engine stops the check.

## Repair or replace

### Step 1: does the evidence allow a recommendation?

| Situation | Result |
| --- | --- |
| A critical safety alert is open | Professional inspection required, whatever the costs |
| The evidence points inside the device, or to nothing in particular | Professional inspection required, unless a technician has already given a quote |
| At least one cause is supported, or there is a technician's quote | Continue with step 2 |

A recommendation never rests on photos alone. Damage that nobody has confirmed does not count here.

### Step 2: what speaks for each option?

```text
Repair cost ratio = estimated repair cost / price of a comparable device × 100
```

The ratio is compared with a limit. The limit starts at 50% and every other factor moves it by 10 points per weight, up for repair and down for replacement. It stays between 0% and 70%.

| Factor | Speaks for repair | Neutral | Speaks for replacement |
| --- | --- | --- | --- |
| Cost per year of use | repair is cheaper (1) | within 15% | new device is cheaper (1), or by a wide margin (2) |
| Age | up to half the planning life (1) | up to the planning life | beyond it (1) |
| Parts | available (1) | not checked | hard to find (1) |
| Warranty | active (2), or active after an accident (1) | none or unknown | |
| Performance after the repair | does everything needed (1) | not stated | only partly (1) |
| Earlier faults | none (1) | not stated | some (1), frequent (2) |

"By a wide margin" means that a year with the repaired device costs at least 1.5 times as much.

Two answers decide against a repair at any price: the parts are not available, or the repaired device would not do what the user needs.

### Step 3: the result

| Ratio | Result |
| --- | --- |
| More than 5 points below the limit | Repair recommended |
| Within 5 points of the limit | Repair recommended, because it keeps the device in use. FixIt says that both options are close. |
| More than 5 points above the limit | Replacement may be more economical |
| A cost is missing, but the fix is free or the warranty is active | Repair recommended: try that first |
| A cost is missing otherwise | Professional inspection required: get a quote |

The page also shows the repair cost at which the answer changes, all else being equal.

### Where the numbers come from

**The limit, the steps and the weights are FixIt's own rule of thumb.** They are not measured and not taken from a study. They stand together at the top of [the replacement engine](../../backend/app/services/replacement/engine.py). Changing one there changes it everywhere.

**Costs come from the user**, who marks each as a quote, a price they saw or an estimate. FixIt never fills in a missing amount and does not convert currencies.

**Planning values** for laptops are 2.0 kg, 6 years of service life and 5 years for a new device. They are assumptions, marked as such in the app, and the user can replace them. They stand in [category.yaml](../../backend/app/diagnostic_rules/laptop/category.yaml).

## E-waste

| | Counted when | Mass |
| --- | --- | --- |
| Potential | A repair is recommended, or done but not yet confirmed as lasting | the weight of the device |
| Confirmed | The user has recorded the repair and later confirms that the device is still in use | the weight of the device |
| Extra years | As above | the user's own estimate |

A recommendation alone never counts as avoided waste. The figures cover the device's own weight only, not emissions from manufacturing. And a repaired device still becomes waste one day: a repair delays that.
