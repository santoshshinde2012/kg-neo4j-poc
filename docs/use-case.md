# The use case

This page explains the problem the proof of concept solves, why it uses a graph and documents together, the invented
data, every demo question, the release story, and how the same shape fits real domains. Every number below comes from
a real run (`results/sample-demo-output.txt`), and every command is one you can run with `./run.sh`.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/use-case-dark.svg">
    <img src="images/use-case-light.svg" alt="Top: a question goes to graph facts, then manual text, then an evidence check, then a cited answer, with side exits for missing context, an ambiguous name and nothing found. Bottom: a new manual becomes a candidate, passes six gates, goes live and can be rolled back; a failed candidate is kept out." width="900">
  </picture>
</p>

The figure is drawn by `scripts/render_diagrams.py`. Top row: how a question is answered. Bottom row: how new manuals
reach the people asking. The dashed line from the live release to the evidence check means every answer is read from
the one release that is live when the question starts.

> [!TIP]
> For the same story at the smallest size, one appliance and one short manual followed through every command, see the
> [walkthrough](walkthrough.md).

## 1. The problem

A company sells many products. Each product has manuals, and people ask questions such as:

> Which appliances can cook chicken wings in convection mode, and at what temperature?

The correct answer is rarely one number, because it depends on context:

- **Model.** Two ovens list different temperatures for the same food and mode.
- **Region.** Manuals are written per region (power supply, accessories, safety rules).
- **Accessory.** The same oven lists one temperature on the wire rack and another on the baking tray.
- **Mode.** Convection, bake and grill each have their own row.
- **Conditions.** A footnote such as "Preheat the oven for 10 minutes first" belongs to that row only.
- **Version.** Manuals are revised. If a new version changes 200 °C to 190 °C, the old number must stop being served,
  and if the new version turns out to be wrong, the old one must come back quickly.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/question-context-dark.svg">
    <img src="images/question-context-light.svg" alt="One question can have several answers, because the model, region, accessory, mode, footnote and manual version each change it. The result is one cited answer." width="900">
  </picture>
</p>

Three failure modes follow, and each one is dangerous because it looks like a normal answer:

1. **A confident answer without proof.** A system returns a number and a passage that merely sounds related.
2. **A guess when context is missing.** It picks a region or an accessory instead of asking.
3. **A stale answer.** The published facts drift from the current manual and nothing notices.

The goal is an assistant that answers only what it can prove, says exactly what is missing when it cannot, and
publishes new manual versions safely.

## 2. Why a graph plus documents

Two kinds of question hide inside one sentence.

| Question type | Example | Best home |
|---|---|---|
| **Which** things are connected | Which appliances list Chicken wings in Convection mode? | A **graph**: appliance, food, mode, manual and version are nodes, and the links between them are explicit and checkable |
| **What does it say** | What does the Home Oven 600 manual say about cleaning? | **Passages**: the exact text, page and section of the manual |

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/graph-plus-documents-dark.svg">
    <img src="images/graph-plus-documents-light.svg" alt="Which things are connected is answered by the graph. What does it say is answered by manual passages. A support check compares both before one cited answer is given." width="900">
  </picture>
</p>

The graph says what is connected. The passages say what the manual states. Neither is enough alone:

- Search over passages alone can return a paragraph that sounds relevant without proving that this appliance lists this
  food in this mode, or that the paragraph comes from the current manual version.
- A graph alone loses the wording, the unit, the footnote and the page that make an answer trustworthy.

So each published fact (a **use instruction**) holds the food, mode, temperature, unit, cook time, accessory, region and
footnotes together, as one scoped unit, and points to the exact passage that states it. At answer time the graph picks
the facts, the passage store finds the supporting text, and a **support check** compares them. A fact whose passage does
not state its temperature is withheld, not shown.

## 3. The invented data

Everything is made up. No real brand or product is used, and nothing here is cooking advice. Dataset `v1` holds four
appliances, each chosen to show one situation.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/sample-data-dark.svg">
    <img src="images/sample-data-light.svg" alt="Four invented appliances, each chosen to show one situation. Home Oven 600: a Markdown manual with footnotes and versions. Compact Oven 450: a PDF whose table continues across pages. Air Fryer 300: three rows held for review. Steam Oven 700: a scanned image that is reported as unsupported." width="900">
  </picture>
</p>

| Appliance | Manual | Format | What is special in it |
|---|---|---|---|
| Home Oven 600 (`HO-600`) | `MAN-600` version 2, supersedes version 1 | Markdown, 3 pages | Footnote **F1** ("Preheat the oven for 10 minutes first") and **F2** (a tray for drips). Chicken wings in Convection is **200 °C** on the wire rack. A cleaning section answers "what does it say" questions |
| Compact Oven 450 (`CO-450`) | `MAN-450` version 1 | PDF with a text layer | The cooking guide is a **table that continues across pages**: the header repeats on page 2, and footnote F1 ("Preheat the oven for 5 minutes first") is printed at the end. Two accessories give two different Chicken wings in Convection settings (210 °C wire rack, 200 °C baking tray) |
| Air Fryer 300 (`AF-300`) | `MAN-300` version 1 | Markdown | The manual says "AirFryer 300" while the catalog says "Air Fryer 300" (a warning, the catalog wins). Three rows **fail the contract** and are held for review: 400 **°F** (unit), a cited footnote **F2** with no text, and an unknown mode **Dehydrate**. A "Recipes in testing" section says Whole chicken in Rotisserie mode is **still being tested** and gives no setting |
| Steam Oven 700 (`SO-700`) | `MAN-700` version 1 | Scanned **PNG** | No reader exists for scans, so the file is **reported as unsupported**, not silently skipped and never counted as read |

What a build of `v1` produces: 3 documents read, 1 unsupported file, 7 published instructions, 3 rows held for review,
14 entities and 22 passages. Dataset `v2` is the same except that `MAN-600` is **version 3**, where Chicken wings in
Convection changes from 200 °C to **190 °C**. That one line drives the release story in section 5.

## 4. The demo questions and what each one proves

`./run.sh demo` asks these seven questions in order (`./run.sh ask "..."` asks any of them on its own).

| # | Question | Result | What it demonstrates |
|---|---|---|---|
| 1 | Which appliances can cook Chicken wings in Convection mode? | `answered`: Compact Oven 450 (two accessories) and Home Oven 600, each with a citation such as `MAN-600@2 p.2 (Cooking guide, row 1)` | The **graph answers "which"**, and every line is tied to a manual, version, page, section and row |
| 2 | The same question plus "and at what temperature?" with no region or accessory | `needs_context`: the conditional manual entries are shown, and the missing region and accessory are named. **No temperature is stated** | **Missing context is asked for, not guessed.** The Compact Oven 450 has separate entries for the baking tray and the wire rack, so one number would be wrong |
| 3 | The same question with `--region EU --accessory "Wire rack"` | `answered`: Compact Oven 450 at 210 °C and Home Oven 600 at 200 °C, with the F1 footnote "Preheat the oven for 10 minutes first." | **Graph and passage joined**: the temperature is accepted only because the cited row states it, and the footnote travels with the row |
| 4 | What does the Home Oven 600 manual say about cleaning? | `answered` with a quoted passage from `MAN-600@2 p.1 (Cleaning)` | The **documents answer "what does it say"**, scoped to the one manual version the graph selects |
| 5 | Which appliances can cook Toast in Grill mode, and at what temperature? (region EU) | `answered`: Compact Oven 450, 230 °C, F1 from the page-2 footnote, cited as `MAN-450@1 p.2 (1. Cooking guide, row 3)` | A **table that crosses pages** is merged correctly, and the footnote printed elsewhere stays attached |
| 6 | Which appliances can cook Whole chicken in Rotisserie mode? | `no_extracted_assertion`, with the "Recipes in testing" passage as a lead | **Missing evidence is not a "no".** The graph has nothing, so the system says so and offers the text that mentions it, labeled as a lead for review |
| 7 | Which appliances can cook Chicken in Convection mode? | `ambiguous_name`: "Chicken" matches Chicken wings and Whole chicken | **An ambiguous name stays visible** instead of being guessed |

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/answer-statuses-dark.svg">
    <img src="images/answer-statuses-light.svg" alt="The eight answer statuses. Answered is the only one that states a finding. Needs context, ambiguous name and unknown name ask for more. No extracted assertion, withheld and evidence unavailable say there is nothing to prove an answer. Unsupported question is out of scope." width="900">
  </picture>
</p>

Every answer ends with an `Unchecked:` line that says which documents were out of scope, so a reader never mistakes
silence for a clean bill of health. A question that is not one of the two supported forms returns
`unsupported_question`.

## 5. The release story

New manual versions must not break answers that already work. The unit of change is a **release**: a numbered, immutable
set of graph facts and passages, built beside the live one, checked, and only then made live by moving one pointer.
Run the steps yourself with `./run.sh reset`, `./run.sh up`, then:

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/release-story-dark.svg">
    <img src="images/release-story-light.svg" alt="Release story in four steps. The first release passes all six gates and goes live. A bad build fails the evidence alignment and golden questions gates and is kept out. A fixed build passes and goes live with the new value. A rollback makes the first release live again." width="900">
  </picture>
</p>

| Step | Command | What happens |
|---|---|---|
| 1 | `./run.sh seed v1` | Release **R0001** is built and passes all six gates (document coverage, review queue, graph integrity, evidence alignment, retrieval visibility, golden questions). It goes live. Home Oven 600 says **200 °C** |
| 2 | `./run.sh release build v2 --fault stale-temperature:HO-600:200` | Release **R0002** reads the revised manual (190 °C) but is built with a **stale graph fact** (200 °C). The passage does not state 200, so `evidence-alignment` fails (6 of 7 supported) and `golden-questions` fails (5 of 7). R0002 is marked `failed`, **never goes live**, and readers keep R0001. Asking with `--release R0002` shows the home oven line withheld: "passage does not state the temperature '200'" |
| 3 | `./run.sh release build v2 --switch` | Release **R0003** is built correctly from the revised manual. All six gates pass, the pointer moves in one transaction, and the same question now answers **190 °C** for the Home Oven 600, cited to `MAN-600@3` |
| 4 | `./run.sh release rollback` | The pointer moves back to R0001 in one write. The question answers **200 °C** again, from the old manual version, with its own citation |
| 5 | `./run.sh release list` and `./run.sh release history` | R0001 `active`, R0002 `failed`, R0003 `retired`, plus an append-only log of every registration, status change and activation |

Why it works: every query pins one release id for the whole answer, so a question that started on R0001 cannot mix in
R0003 facts. `./run.sh release discard R0002` removes the artifacts of a release you no longer need.

## 6. How this maps to real domains

The shape (many documents, answers that depend on context, versions that change, and a need to prove and to roll back)
appears wherever people ask questions of controlled documents. One example is the labeling of regulated consumer
products, where the same product carries different mandatory text, claims and warnings in each market.

| In this proof of concept | In a regulated product-labeling setting (illustrative) |
|---|---|
| Appliance | Product or SKU |
| Food | Ingredient, claim or hazard statement |
| Mode | Intended use or application |
| Region | Market or jurisdiction |
| Accessory | Pack size or format |
| Manual and version | Approved label or leaflet and its revision |
| Footnote | Condition, restriction or warning attached to one row |
| Scanned PNG reported as unsupported | Scanned artwork that needs review or OCR before it counts |
| Rows held for review | Entries that fail the rules (wrong unit, unknown term, missing condition) |
| Six release gates | Checks before a new label set may be used |
| Candidate, switch, rollback | Roll out a revised label set, and go back to the last approved one if it is wrong |
| `needs_context` | "Which market and pack size?" before stating a permitted claim |

The same mapping works for medical device instructions for use, industrial maintenance manuals by model and serial
range, and insurance policy wording by product version and state. This project does not implement any domain's rules,
and it claims no accuracy or compliance for them. It shows the pattern: facts that carry their conditions, answers
that carry their proof, and releases that can be undone.

## 7. What this does not claim

The appliance sample on this page is deliberately small: its extraction is rule based and handles only tables whose
header matches the contract, it reads no scanned pages, makes no model call and has no access lists. The document
corpus is where OCR, the optional local models and access control live (see [document types](document-types.md) and
[protection](protection.md)). Neither has been tested at scale. [Limits](reference.md#limits) in the project reference
and [production readiness](production-readiness.md) list what a real deployment still needs, and
[design-notes.md](design-notes.md) records the scope decisions.

## Where to go next

- One small example, every step with real output: [walkthrough.md](walkthrough.md)
- Run it: [Quick start](reference.md#quick-start)
- Why this example and what it covers: [design-notes.md](design-notes.md)
- Running it day to day: [operations.md](operations.md)
- Changing it: [CONTRIBUTING.md](../CONTRIBUTING.md)
