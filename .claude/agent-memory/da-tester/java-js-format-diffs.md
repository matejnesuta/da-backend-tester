---
name: java-js-format-diffs
description: Java client emits extra fields (recommendations:{} object, unknown:0) that JavaScript client omits — affects all golang tests
metadata:
  type: project
---

Java client recently changed its output format, adding fields that JavaScript client doesn't include:

**Category 1: recommendations field type change**
- Java emits: `"recommendations": {}` (empty object)
- JavaScript emits: field absent entirely (or `"recommendations": 0` which is what old snapshots show)
- Affects ALL golang tests

**Category 2: unknown field added to summary**
- Java emits: `"unknown": 0` in the summary object
- JavaScript omits this field entirely
- Affects MANY golang tests

**Impact:** These are pure format differences (no content difference), but they fail the Java == JavaScript assertion in the test runner. The `normalize_result` / `_deep_sort` normalization in conftest.py does NOT strip these fields (it only strips `"warnings": {}` and timestamps).

**How to apply:** When investigating Java vs JavaScript failures in golang tests, always check whether the diff is ONLY these two format fields vs actual package/vulnerability differences. If so, the fix is either: (a) update the normalization in conftest.py to strip these fields, or (b) fix the Java client to match JavaScript format, or (c) fix the JavaScript client to add these fields. The correct API contract needs to be determined.
