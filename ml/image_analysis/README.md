# Image analysis

The code lives in [backend/app/services/vision](../../backend/app/services/vision). This page explains what it does and what it cannot do.

## The task

A photo shows one view of the device, for example its hinges. For each view, the rule file lists the damage that such a photo can show at all. A model only has to answer: is any of this damage visible?

Laptops have eight damage types: cracked screen, hinge damage, casing damage, port damage, keyboard damage, corrosion, a bent body and battery swelling.

**A photo never shows** battery health, electrical faults or anything inside the device. Text that claims to see such things is withheld.

## Steps

1. Check the file, turn it upright and store it again without metadata.
2. With OpenCV: note blur, darkness, glare and small size, and resize the photo.
3. Ask the model about the damage types of this view.
4. Pass its words through the safety engine.
5. Show each finding with evidence, consequences, a next step and what is uncertain. The user confirms or rejects it.

"Possible" battery swelling shows a warning and asks the user to look. If the user confirms it, or a future model calls it "visible", it raises a critical safety alert.

## The model

FixIt includes one optional model, CLIP. It runs on your own computer, so photos never leave it. Every match is only "possible". It cannot say where in the photo the damage is.

FixIt shows no confidence figures, because the model's scores have not been calibrated for this task. The database and the interface have fields for a confidence and a location, should a better model be added.

### CLIP

[CLIP ViT-B/16](https://huggingface.co/Xenova/clip-vit-base-patch16) compares a photo with sentences. FixIt gives it sentences for damaged and for intact parts and checks which fit better. The sentences are in the rule file under `clip`. The model was never trained on damaged devices.

Known limits:

- **Its makers advise against real use without testing for the task.** The [model card](https://github.com/openai/CLIP/blob/main/model-card.md) puts any deployed use out of scope. That is why it is not active by default, why every match is only "possible", and why it should be measured on real photos before anyone relies on it.
- It looks at the middle of the photo as a whole at 224 × 224 pixels. Small damage gets lost, and it cannot say where something is.
- The threshold (0.85) was chosen by hand. It has not been tuned on labelled photos.

### Why no YOLO

A detector such as YOLO has to be trained on many labelled photos of each damage type. There is no such dataset here, and inventing one is not an option. If you collect one, a trained detector can replace the model above.

## Use another model

Write a class with `provider`, `model`, `confidence_note` and the method `analyse`, as described by `VisionProvider` in [base.py](../../backend/app/services/vision/base.py). Add it to [registry.py](../../backend/app/services/vision/registry.py). Nothing else changes. Then [measure it](../evaluation/README.md#image-models).
