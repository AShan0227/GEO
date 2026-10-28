# GEO Product Governance Harness

This directory contains the development self-check mechanism for the GEO product.

Its job is to prevent three failure modes:

1. Building features that do not serve the north-star metrics.
2. Shipping diagnoses, scores, or action recommendations without evidence.
3. Letting implementation drift from the product plan into a generic SEO, content, or dashboard tool.

It also enforces the implementation rule:

```text
Every core product feature must have an implementation contract.
Every implementation contract must declare target files, test files, test plan,
release phase, release requirement status, and acceptance gate.
```

Run:

```bash
python3 governance/check_governance.py
```

The checker validates `registry.json`, which is the source of truth for:

- north-star metrics;
- scheme requirements;
- feature contracts;
- implementation contracts;
- metric contracts;
- evidence contract;
- review gates;
- traceability between product claims and development work.

Development rule:

```text
No contract, no development.
No implementation contract, no feature.
No evidence, no deterministic conclusion.
No metric formula, no dashboard/report metric.
No retest, no effectiveness claim.
No attribution level, no causal language.
```

Release mode:

```bash
python3 governance/check_governance.py --enforce-implemented
```

This fails if release-required features are not marked `implemented` with their planned files and test files present.
