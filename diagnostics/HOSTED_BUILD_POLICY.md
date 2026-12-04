# Hosted build and deliverable policy — 2026-12-04

The maintainer explicitly elects to keep this build repository public and compile here. Hosted compilation on the exact repository is permitted regardless of visibility. Retain immutable source revision, archive SHA256, SDK/Mesa pin, toolchain and ARM64 entry checks. Existing path names, workflow filename and historical artifact names are retained for compatibility; a name containing "private" does not make a public artifact private.

## Mandatory NRO contract

Every successful game build, whether triggered by a push or manual dispatch, must produce and upload a valid, nonempty NRO. No optional publication checkbox or visibility-based artifact skip. Retain a matching ELF, symbols, build variant, source revision and NRO hash for profiling and crash investigation. Both artifact uploads are required and CI fails if either is missing or lacks an artifact ID/URL. Show direct artifact links in the Actions job summary. Both artifacts retain for 14 days. A failed or cancelled compilation cannot guarantee a valid NRO; it must not be presented as a testable green build. Game-free compile-only SDK checks are distinct from game build workflows.

Public GitHub Actions artifacts are publicly accessible. The maintainer is responsible for ensuring redistribution rights to existing inputs and compiled outputs. Do not upload raw runtime logs or new input archives as artifacts. Historical private disassembly steps remain gated. The stock-clock native optimization charter is unchanged. The 008B artifact-less successful run 47405989447 is superseded by a fresh build with required uploads. No game runtime changes in this policy commit.
