# Starter issues to open on GitHub

Open each of these as a separate issue with the `good first issue` label (and
`help wanted` for the larger ones). Small, clearly scoped issues are what bring
in outside contributors.

1. **Add an Agile PLM export preset.** Map Agile headers (`Item Number`, `Rev`, `Find Num`, `Qty`, `Lifecycle Phase`) in `PRESETS`, add an anonymised sample under `examples/`, and add a `detect_preset` test.
2. **Add an Arena PLM export preset.** Same as above for Arena BOM CSV exports.
3. **Add a 3DEXPERIENCE / ENOVIA export preset.**
4. **Rule EBOM030 `fractional-each`:** flag a fractional quantity (e.g. `2.5`) when the UoM is `EA`/`PC`.
5. **Rule EBOM031 `level-jump`:** in indented exports, flag a line whose level is more than one deeper than the line before it (e.g. 1 → 3).
6. **Rule EBOM032 `whitespace-in-part-number`:** flag leading/trailing/inner spaces or non-printable characters in part numbers.
7. **Rule EBOM033 `phantom-with-quantity`:** flag phantom assemblies that carry a quantity other than 1 (needs a configurable phantom column).
8. **Config file support:** read options from `[tool.ebom-validator]` in `pyproject.toml` or an `ebom-validator.toml`.
9. **HTML report output:** add `-f html` producing a single self-contained page.
10. **BOM compare:** `ebom-validator diff old.csv new.csv` listing added/removed/changed lines (great for ECO reviews).
11. **Missing frontend Dockerfile:** `docker-compose.yml` builds `./frontend`, but there is no Dockerfile there yet.
12. **Docs:** add a "Validating a Teamcenter Structure Manager export step by step" guide with screenshots.
13. **Performance test:** add a benchmark for a 200,000-line BOM and make sure every rule is O(n).
14. **i18n status names:** add default released/obsolete status names in German, French and Spanish (e.g. `Freigegeben`, `Obsolet`).
