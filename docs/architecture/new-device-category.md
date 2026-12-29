# Add a device category

A category is a folder with four YAML files. The API reads all folders at start-up, and the web app builds its forms from what the API reports. Neither needs new code.

1. Create `backend/app/diagnostic_rules/<name>/`, for example `printer`.
2. Write the four files below.
3. Run `python -m app.cli check-rules` in `backend`. It finds unknown references, causes that no question can test and unsafe instructions.
4. Restart the API. The category now appears when you add a device.
5. Write test cases in `ml/datasets/scenarios/<name>.yaml` and `ml/datasets/phrasings/<name>.yaml`, then run `python ../ml/evaluation/evaluate_rules.py`. It measures every category and needs both files. See [the datasets](../../ml/datasets/README.md).

The example below is complete. [A test](../../backend/tests/test_modularity.py) reads it from this page and runs a check with it, from adding the device to the report.

The safety rules apply to every category without any work. Two links are worth adding: a photo finding that means danger goes into `image_findings`, and an answer that means danger into `answers`, both in `common/safety.yaml`.

## category.yaml

```yaml
slug: printer
name: Printer
plural: Printers
specifications:            # fields of the device form: text, integer or choice
  - {key: technology, label: Printing technology, type: choice, options: [Inkjet, Laser]}
usage_profiles:
  - {key: home, label: Home use}
planning:                  # assumptions, shown as such
  weight_kg: 6
  service_life_years: 5
  new_device_life_years: 5
  note: FixIt planning assumption for a typical printer, not a measured figure.
image_views:               # which damage each photo can show
  - {key: front, label: Front, guidance: Whole printer in frame., damage: [paper_jam]}
damage_classes:
  - key: paper_jam
    label: Jammed paper
    look_for: Creased paper in the output slot.
    consequences: Printing stops.
    next_action: Switch the printer off and pull the paper out slowly.
    uncertainty: Paper further inside is not visible.
    faults: [paper_path]   # causes this damage speaks for
```

For the local image model, a damage class also needs a `clip` entry with sentences for damaged and intact parts. Without one, FixIt cannot find that damage in photos.

## faults.yaml

```yaml
faults:
  paper_path:
    name: Paper stuck in the feed
    confirm: user          # or technician, if it can only be confirmed inside
    cost: free             # or part, or service
    repair: Clear the paper from the outside slots.
  empty_ink:
    name: Empty cartridge
    confirm: user
    cost: part
    repair: Fit a new cartridge.
    self_checks: [Check the ink level in the printer's app.]
    ask_technician: ["Is the cartridge or the print head to blame?"]
```

`self_checks` must stay outside the case. The API does not start otherwise.

## questions.yaml

```yaml
questions:
  jam_light:
    topic: whether the jam light is on   # "Not known: whether the jam light is on."
    text: Is the paper jam light on?
    options:
      "yes": {label: "Yes", because: The jam light is on., supports_strong: [paper_path], weakens: [empty_ink]}
      "no": {label: "No", because: The jam light is off., weakens: [paper_path]}
  ink_level:
    topic: the ink level
    text: Is there ink left?
    help: Look in the printer's app.     # optional
    effort: 2                            # 1 look or remember, 2 quick check, 3 longer test
    options:
      "yes": {label: "Yes", because: There is ink left., rules_out: [empty_ink]}
      "no": {label: "No", because: The cartridge is empty., supports_strong: [empty_ink]}
```

- `because` is the sentence shown as evidence.
- Effects: `supports`, `supports_strong`, `weakens`, `weakens_strong` and `rules_out`.
- `accident: true` marks an answer that means accidental damage, which many warranties exclude.
- "Not sure" is added to every question.
- `prefill` can answer a question from the description or from the device's specifications. The user can still change the answer.

## problems.yaml

```yaml
groups: {printing: Printing}
problems:
  blank_pages:
    group: printing
    title: Printer does not print
    patterns: ['\b(?:blank|not print|does not print)\b']
    faults: [paper_path, empty_ink]
    questions: [jam_light, ink_level]
```

- `patterns` are regular expressions that recognise the problem in a description. Write them in lower case and without short forms: FixIt turns "It won't print" into "it will not print" first.
- The first question in the list always opens.
- Every cause needs at least one question that can affect it.

## Optional: a drawing

The results page can mark causes in a drawing of the device. Add a component to `frontend/src/components/diagram/index.tsx` and give each cause a `part`. Without a drawing, the page shows the list alone.
