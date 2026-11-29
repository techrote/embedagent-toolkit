# Agent instructions — devboard-resetaboot

Read README.md, docs/architecture.md and the relevant live issue before starting. Discover existing branches/PRs; do not duplicate work. Use issue-specific branches and draft PRs, exact-head tests, small independently reviewable changes and explicit handover. Keep source and docs here; repository-level CI additions only where needed.

## Implementation contracts

- Prefer ESP32-S3 and USB serial, then C3 reduced profile; do not guess GPIO mapping for unknown revisions. Firmware must implement bounded sequences, default-off driver outputs, watchdog/abort release, disabled uncommissioned channels and no arbitrary GPIO access.
- Implement CLI discovery, explicit logical aliases and identity confirmation, machine-readable receipts, dry-run, deadlines, target leases and safe cleanup. No guessing COM/tty. Local config must be outside git or ignored; never store tokens.
- Host workflow must distinguish mock, electrical measurement, ROM sync, flash verification and application evidence. No physical PASS claims without actual evidence. No unattended operation until owner commissions a board and grants narrow permissions.
- Codex/local agent uses an approved boardctl install and aliases, not unrestricted serial/GPIO/shell access. Never ask owner to weaken sandbox or system security wholesale; request narrow permission if required. Never expose a public control endpoint.
- Flash only approved artifacts and offsets on a positively identified target. No erase-all, eFuse, security-state changes or power switching by default. Stop on identity ambiguity, unexpected line state, failure to release, unknown wiring, authorization gap or repeated failure.
- Ordinary CI uses mock transport; hardware evaluator is opt-in, local, explicitly bound to commissioned targets. Record HUMAN_REQUIRED / NOT_RUN when access is missing.

## Handoff

Report issue/PR, exact source SHA, toolchain versions, tests and artifacts, evidence class and failures, physical prerequisites, remaining gates and precise next command. Independent review before implementation merge. Owner approval is necessary for physical commissioning and optional remote/power features. Maintain the setup diagrams as the implementation changes; conceptual diagrams are not board pinout photographs.
