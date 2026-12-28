# Linking medication administration records to prescription orders

Can the drug name alone identify a single prescription within a hospital admission? This Python audit checks a name-based match against the recorded pharmacy order identifier in the MIMIC-IV Clinical Database Demo v2.2.

**Drug names identified just one candidate for 40.2% of the reference-linked events. Among those unique matches, 99.6% agreed with the recorded identifier.** Reporting the second percentage alone would hide how many records the method leaves unresolved.

## Cohort and matching results

The source tables contain 35,835 electronic medication administration record (eMAR) events and 18,087 prescription rows. The audit excluded 7,017 events with incomplete reference keys and 108 with a complete key but no matching prescription. The remaining **28,710 events came from 65 people and 157 admissions**. These counts describe records, which can include multiple events per person and order.

| Candidate pharmacy orders with the same normalised name | Events | Share of 28,710 |
| --- | ---: | ---: |
| Exactly one | 11,542 | 40.20% |
| Two or more | 15,601 | 54.34% |
| None | 1,567 | 5.46% |

Of the 11,542 unique matches, 11,498 agreed with the reference order and 44 did not. The [aggregate report](feasibility.json) includes counts for an alternative order identifier and for missing or ambiguous matches.

## How the audit works

1. Verify the checksums of the two compressed files before parsing them.
2. Group orders by patient and admission. Count distinct pharmacy order identifiers so repeated rows for one order cannot create spurious ambiguity.
3. Retain events with a matching reference identifier. Use the patient and admission to limit the candidate set.
4. Convert drug names to lower case and split punctuation into word boundaries. Select candidates by exact normalised name without using the reference order identifier in the name match.
5. Measure coverage across eligible events and agreement among events with a unique candidate.

### Reproduce the analysis

Use Python 3.10 or newer. Only the standard library is required. Download the original `hosp` files `emar.csv.gz` and `prescriptions.csv.gz` from the [PhysioNet demo](https://physionet.org/content/mimic-iv-demo/2.2/) into a local folder named `data`. Leave them compressed.

```sh
python check_feasibility.py --data-dir data
```

Compare the printed JSON with [feasibility.json](feasibility.json). The [offline tests](test_linkage.py) use invented records and require no download.

```sh
python -m unittest -v
```

## Interpretation and limitations

The reference is a database identifier, not independent clinical adjudication. The analysis measures agreement among records where that identifier already works. Records with missing identifiers may behave differently. The matching rule ignores dose, formulation, time and synonyms. It considers the full admission, including orders that may have been entered later. This is a retrospective data-quality study. It cannot establish a medication error, confirm that a dose was taken or guide treatment.

## Data and authorship

Portfolio project by **Venkatprabhu R**. Codex assisted with implementation, testing, reproducibility checks and documentation. The repository contains code, invented test cases and aggregate results. Obtain the source files directly from PhysioNet and follow the [Open Database License 1.0](https://opendatacommons.org/licenses/odbl/1-0/).

- Johnson A, Bulgarelli L, Pollard T, Horng S, Celi LA, Mark R (2023). [MIMIC-IV Clinical Database Demo, version 2.2](https://doi.org/10.13026/dp1f-ex47). PhysioNet.
- Goldberger AL et al. (2000). [PhysioBank, PhysioToolkit, and PhysioNet](https://doi.org/10.1161/01.CIR.101.23.e215). Circulation 101, e215-e220.
