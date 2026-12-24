# 004 False-positive measurement

## User story
- As a skeptical reader, I see how often the auditor is wrong on the samples, measured, not claimed.

## Acceptance criteria
- Every planted issue is marked `expect: <rule>` on its line; every deliberate look-alike is marked `trap: <rule>`; known blind spots are marked `missed: <rule>`.
- `scripts/measure.py` reports true positives, false positives, misses, precision and recall, and writes `docs/FALSE-POSITIVES.md`.
- The document states the limits of the measurement honestly (same author wrote samples and rules).
