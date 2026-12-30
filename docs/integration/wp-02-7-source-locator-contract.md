# WP-02.7 — Source Locator Contract

**Status:** implementation foundation  
**Scope:** typed source-location metadata only. No parser integration, persistence, tax execution, or document-authenticity claim.

## Objective

A source locator identifies where a value was observed. It must remain distinct from the internal `observation_id`. A locator must not imply greater precision than the extraction method can support.

## Locator kinds

The initial typed model in `engine/locator.py` supports:

| Kind | Required information | Stability |
|---|---|---|
| `structured_path` | Structured path value | Stable relative to the source structure |
| `pdf_page` | 1-based page number | Page-level only |
| `table_row` | Table ID and source row ID | Stable only if the source row ID is stable |
| `positional_row` | 1-based page, table ID, row position | Explicitly positional |
| `human_review` | Human-readable description | Review aid, not machine-verifiable precision |

Optional metadata is retained when supplied. Page and row positions are positive, one-based integers. Boolean values are rejected as integers.

## Rules

1. Never derive source row identity from amount, date, or deductor name alone.
2. Preserve source row IDs separately from observation IDs.
3. Use `positional_row` only when no stable source row ID exists; it must declare positional stability.
4. Do not invent page, table, row, or bounding-box precision.
5. Existing string locators on `EvidenceObservation` remain supported for backward compatibility. This milestone does not silently reinterpret or migrate them.
6. A locator is not proof of source authenticity, extraction accuracy, completeness, or legal correctness.

## Tests and limits

Synthetic tests cover supported locator shapes, one-based numbering, invalid shapes, positional stability, and separation from observation identity.

This milestone does not yet attach typed locators to `EvidenceObservation`, add extraction-run linkage, parse PDF coordinates, validate page-boundary continuation, or integrate with Form 26AS parsing. Those require separate changes and regression tests.

## Next integration gate

Before typed locators become the default observation representation:
- define a versioned observation schema that can retain legacy string locators;
- attach extraction-run identity without changing existing observation IDs unexpectedly;
- validate locators against private source pages and continued tables;
- test serialization and backward compatibility across existing fixtures;
- keep real taxpayer documents and derived data outside the public repository.
