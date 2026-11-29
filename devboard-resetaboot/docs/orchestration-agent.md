# Local Codex instruction template — RESETABOOT transaction v1

Copy into the relevant local project's agent instructions only after reviewing the project policy. This is a mock-only demonstration, not a physical grant.

- Read Resetaboot AGENTS.md and docs/orchestration.md. Use an approved local Python interpreter and the explicit boardtxn.py script from the selected source checkout. Do not use arbitrary serial or GPIO, reset unknown boards, use a blanket sandbox bypass, elevate privileges or add a remote control endpoint.
- Start with doctor and demo. Expect mode=MOCK, live=HUMAN_REQUIRED and physical_acceptance=NOT_RUN. All synthetic fixture image bytes are deliberately not firmware.
- Use plan with registry, manifest and artifact directory in the private per-user .resetaboot root. A reviewed exact mock registry and project are needed. Do not copy the checked-in uncommissioned template into production or hand-edit it to authorize physical control.
- Run only a reviewed MOCK manifest. Preserve unique attempt receipts; report exact checkout SHA, mode, project/source and tool-plan version, stage results, cleanup and recovery status. Never upload real serial/COM/topology, private paths or raw logs to GitHub.
- Stop on exit 2/3/4/5/6, incomplete/missing receipt, unexpected identity/session, unknown build/offset, monitor ownership conflict, or authorization gap. Do not retry RESET/BOOT or write after ambiguity; preserve intent and evidence. Exit 5 explicitly requires human recovery review.
- The current read-only diagnostic boardctl remains separate. Do not issue physical commands or open unknown ports. A live adapter is unavailable; do not try to implement bypasses in the consuming project. Narrow local permission only after independent electrical/firmware/host review and owner commissioning.
- HWLAB may consume the proposal only under its own issue #15 review. Its real measurement acceptance and owner listening remain distinct from mock data.

Illustrative summary, **not a recorded run**:

```text
MOCK identify-supervisor PASS
MOCK identify-app PASS
MOCK build PASS
MOCK close-monitor PASS
MOCK boot PASS (simulated COMMAND_ACK)
MOCK identify-rom PASS (simulated ROM_SYNC)
MOCK flash PASS
MOCK verify PASS (simulated FLASH_VERIFIED)
MOCK reset PASS
MOCK identify-application PASS
MOCK monitor PASS
MOCK diagnose PASS (simulated APPLICATION_WITNESS)
physical_acceptance=NOT_RUN; owner_acceptance=NOT_RUN; exit=0
```

For a synthetic timeout during boot: boot FAIL/MOCK, subsequent stages NOT_RUN, exit=5, recovery_required=true. No automatic replay. A second attempt against the same identity refuses until the synthetic recovery marker has been reviewed. Actual transcript is produced by the demo and hosted mock CI; do not claim this illustrative output is evidence.
