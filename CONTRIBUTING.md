# Contributing to ebom-validator

Thanks for helping! Contributions from PLM engineers, BOM analysts and
developers are all welcome, including issues that just describe a BOM problem
you run into at work.

## Setup

```bash
git clone https://github.com/<you>/ebom-validator
cd ebom-validator
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
pytest
ruff check src tests
```

## Adding a rule

Rules live in `src/ebom_validator/rules.py`. A rule is one function:

```python
@rule("EBOM030", "zero-weight", Severity.WARNING,
      "Part has a zero or missing weight.", requires=("weight",))
def zero_weight(bom: BOM, cfg: Config) -> List[Issue]:
    return [
        _issue("EBOM030", ln, f"{ln.label} has no weight.", "Enter the part mass.")
        for ln in bom
        if not ln.extra.get("Weight")
    ]
```

* Pick the next free id in the right block: `EBOM00x` structure, `EBOM01x`
  line data, `EBOM02x` release/lifecycle, `EBOM03x` anything new.
* `requires` lists the canonical columns the rule needs; the rule is skipped
  when the export doesn't have them.
* Add tests in `tests/test_rules.py`: one that triggers the rule and one that
  doesn't.
* Add a row to the rules table in `README.md` and a line to `CHANGELOG.md`.

## Adding an export preset

Presets are header-alias lists in `PRESETS` in `src/ebom_validator/loaders.py`.
If your system's headers aren't recognised, add aliases, add an anonymised
sample under `examples/`, and add a `detect_preset` test.

**Never commit real company BOM data.** Replace part numbers and names.

## Pull requests

* Keep PRs small and focused: one rule, one preset or one fix.
* CI must pass (tests on Python 3.10 to 3.13, ruff, package build).
* Describe what BOM problem the change catches and how you tested it.

## Code of conduct

Be kind and constructive. Harassment of any kind is not tolerated.
