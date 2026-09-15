---
name: go-client-ignore-bugs
description: JavaScript client bugs in go.mod ignore annotation handling — discovered June 2026 by comparing golang test snapshots
metadata:
  type: project
---

Two distinct JavaScript client bugs for Go module analysis, found by comparing go_mod_with_ignore and go_mod_with_one_ignored_prefix_go snapshots:

**Bug 1: //trustify-da-ignore not respected in go.mod**
- Fixture: `testfiles/golang/go_mod_with_one_ignored_prefix_go/go.mod`
- `gopkg.in/yaml.v3 v3.0.0-20220521103104-8f96da9f5d5e //trustify-da-ignore` should be excluded
- JavaScript includes yaml.v3 in the scan (scanned.direct=7, yaml.v3 appears with CVE-2022-28948)
- Java correctly excludes it (would produce scanned.direct=6)
- Cargo JavaScript client correctly handles `# trustify-da-ignore` (see cargo_single_crate_with_ignore snapshot), so this is Go-specific

**Bug 2: When exhortignore annotations are present, JS sends ALL packages as direct instead of only direct deps**
- Fixture: `testfiles/golang/go_mod_with_ignore/go.mod`
- go_mod_no_ignore (no ignore annotations): component scanned.direct=7 (correct, only direct/non-indirect deps)
- go_mod_with_ignore (has 3 exhortignore): component scanned.direct=42 (wrong — 45 total - 3 ignored = 42)
- Same for stack: no_ignore has direct=7, with_ignore has direct=42
- Java for no_ignore also produces direct=7 for component analysis
- The JS (and historically Java) client, when exhortignore is present, reads ALL packages for filtering and submits them all, losing the direct/indirect distinction

**Why:** These bugs cause test failures because Java produces fewer packages/different scanned counts, making Java output != JavaScript output. The JavaScript-generated snapshots encode incorrect behavior.

**How to apply:** When a new golang test has ignore annotations AND scanned.direct seems too high (much larger than the actual direct dep count in go.mod), this bug is likely the cause. The correct scanned.direct for component analysis = count of non-indirect deps in go.mod minus ignored ones.
