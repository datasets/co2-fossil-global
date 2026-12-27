The world emitted 39 billion tonnes of CO₂ from fossil fuels and cement in 2025, 20 times the 1900 level; coal is still the largest source at 16 billion tonnes. Global fossil CO2 emissions annually since 1750, from the latest published Global Carbon Project (GCP) fossil emissions release. The last year is a full year, not GCP's projection for the year in progress, but it is partly an estimate: GCP extends the last year or two from growth in energy use, so expect it to be revised.

## What stands out

In 2025, global fossil CO2 emissions were about 39 billion tonnes, up 0.9% from 2024 in GCP’s 2026v11 release. This is fossil CO2, including cement and other industrial sources; it excludes land-use change and other greenhouse gases.

## Data

- [data/global.csv](https://datahub.io/core/co2-fossil-global/_r/-/data/global.csv): the existing wide series in million metric tonnes of carbon (MtC), preserving its column names and whole-MtC rounding. Per-capita values are tonnes of carbon per person, rounded to two decimals. Total includes the source’s Other category, which is not a separate column in this legacy file; the listed components therefore do not sum exactly to Total.
- [data/fuel-breakdown.csv](https://datahub.io/core/co2-fossil-global/_r/-/data/fuel-breakdown.csv): the source categories in million metric tonnes of CO2 (MtCO2), rounded to one decimal. The wide file converts these units using 12/44; do not compare MtC directly with MtCO2.

These totals are slightly higher than the headline in GCP's yearly [Global Carbon Budget](https://essd.copernicus.org/preprints/essd-2026-895), which subtracts the CO2 that cement takes back from the air (0.2 billion tonnes of carbon in 2025).

Source revisions can change earlier observations. `archive/global-source.csv` preserves the full-precision Global rows used in this build. `archive/source.json` records the release DOI, version, publication date, licence, source URL and download fingerprints. Country-level source rows are not republished here.

## Source and licence

Andrew, R. M., and Peters, G. P., *The Global Carbon Project’s fossil CO2 emissions dataset*. [Zenodo concept record](https://doi.org/10.5281/zenodo.5569234). The precise release citation is in `datapackage.json` and the archived source metadata. [GCP](https://www.globalcarbonproject.org/) publishes the primary dataset.

The archived metadata records each release’s licence. Upstream GCP data for the 2026v11 release are [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/); retain attribution to the authors and source. The existing PDDL label covers the maintainers’ compilation only and does not remove upstream attribution requirements.

## Updating

The dataset is updated annually after the GCP release. The updater resolves the stable Zenodo concept record to its latest published version; it checks the file’s declared checksum and complete Global history before replacing data. A failed fetch, checksum mismatch or malformed source stops the run. There is no fallback to another source.

```bash
python3 scripts/update.py
python3 -m unittest discover -s tests -v
```

To reproduce the checked-in snapshot without network access:

```bash
python3 scripts/update.py --offline
```

The refresh workflow runs the shared DataPressr data gate before committing data, snapshot and release metadata to main. The monthly keepalive re-enables workflows disabled for inactivity; manually disabled workflows stay disabled.
