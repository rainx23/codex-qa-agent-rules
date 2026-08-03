# Migrated failed real run

This fixture is data only. The former Python files use `.py.txt` and must never
be imported or executed.

It preserves the minimum evidence for the 2026-07-25 failure:

- an ad-hoc builder and an ad-hoc XMind generator;
- two competing XMind workbooks;
- a Manifest targeting the incomplete workbook;
- a success Summary written despite invalid artifacts;
- a skipped Confirmation without a registered user-confirmation source;
- non-contiguous depth-first TC order;
- Formal-only files emitted by an ordinary generation run.

`inventory.json` records original paths, sizes, and SHA-256 hashes.
