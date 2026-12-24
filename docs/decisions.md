# Decisions

## Peak minute tie rule

- Context: the brief states the peak minute of tests/fixtures/small/a.log as both 10:01 and 10:00. Minutes 10:00, 10:01, 10:02 and 10:03 each hold 2 lines.
- Decision: peak is the maximum count, ties go to the earliest minute, so 10:00 with 2 lines.
- Consequence: tests assert 10:00.

## DROP classification in Example 3

- Context: the brief says both "DROP: none" and that the INFO login template is a DROP.
- Decision: the rule is authoritative. Share 0.3333 to 0.1667 gives ratio 0.5 with count_A 3, which is a DROP.
- Consequence: diff a.log b.log gives NEW 1, SPIKE 1, GONE 2, DROP 1, STABLE 0. tools/independent_check.py computes the same result without importing the package.

## Scope of v0.1.0 in this repository

- Context: this first push contains the P0 core only.
- Decision: HTML reports, SVG charts, per-template pages, sample services, composite action and generated docs are not included yet.
- Consequence: the `--format` option supports text, md, json and csv.
