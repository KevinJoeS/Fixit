# Datasets

| File | Contents | Origin |
| --- | --- | --- |
| [scenarios/laptop.yaml](scenarios/laptop.yaml) | 15 complete checks: description, answers and expected result | made up during development |
| [phrasings/laptop.yaml](phrasings/laptop.yaml) | 66 ways to describe a problem, with the problem that should be recognised | made up during development |
| [descriptions/laptop.yaml](descriptions/laptop.yaml) | 40 held-back descriptions, with everyday words, spelling mistakes, Tamil and Hindi | made up during development. No native speaker has checked the Tamil and Hindi ones. |
| [safety/statements.yaml](safety/statements.yaml) | dangers, harmless sentences, unsafe instructions and safe explanations | made up during development |
| `images/` | labelled photos. **There are none yet.** | supplied by you, never committed |

**None of this comes from real users or real repairs, and no technician has checked it.** The files show whether FixIt behaves as designed. They cannot show how often it is right.

## Scenarios

The scenarios cover twelve typical cases, from "not charging" to "liquid damage", and three dangers that only come up during a check.

```yaml
- id: S01
  title: Not charging, charger at fault
  description: My laptop is not charging since yesterday. Nothing happens when I plug it in.
  answers: {charger_light: dark, other_charger: works}  # everything else is answered "Not sure"
  expect:
    problem: [not_charging]
    leading: [charger_fault]           # the first cause must be one of these
    status: [supported]
    not_supported: [battery_failure]   # these must not end up supported
```

A scenario that should stop for safety lists the dangers under `safety` instead.

## Held-back sentences

`unseen_hazards` holds 51 descriptions of danger that no pattern was tuned for. **Do not adjust a pattern to fit them.** They are only useful while the rules have never seen them. If you tune on them, move them to `hazards` and have someone else write new ones.

The same goes for `descriptions/laptop.yaml`, which compares the rules with the online language model.

## Labelled photos

Put the photos and a `labels.csv` in a folder, for example `ml/datasets/images`:

```csv
file,view,damage
0001.jpg,screen,cracked_screen
0002.jpg,screen,
0003.jpg,charging_port,port_damage|corrosion
```

- `view` and `damage` use the keys from [category.yaml](../../backend/app/diagnostic_rules/laptop/category.yaml).
- Leave `damage` empty for an intact part, and include many of those. A model that sees damage everywhere looks good on damaged photos alone.
- Aim for at least 30 damaged and 30 intact photos for each damage type. The script marks smaller numbers as too few to judge.
- Use only photos you may use, and remove anything that identifies a person.
