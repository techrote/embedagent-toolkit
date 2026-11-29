# Physical commissioning record — template

Copy locally; do not commit actual USB serial numbers, local paths, photographs with private data or secrets. This template is not evidence.

- Date/operator:
- Supervisor model/PCB revision, firmware/source hash:
- Host CLI version / toolchain:
- Target alias/model/PCB revision:
- Target USB transport identity and approved physical port (local only):
- Schematic / MOSFET datasheet reference:
- Profile version / reset and boot timings:
- Wiring diagram revision and photo reference:
- Approved operations (read-only probe/reset/approved flash):
- Stop conditions and recovery method:

| Check | Expected | Measured / observed | PASS / FAIL / NOT_RUN |
|---|---|---|---|
| Unpowered ground/orientation/short inspection | reviewed drawing | | |
| Driver-only idle/active | expected 3.3 V logic, low sink | | |
| Driver boot/restart/disconnect | release, no unexpected transitions | | |
| Target idle and asserted EN | per board schematic | | |
| Target idle and asserted BOOT | per board schematic | | |
| Manual buttons | normal behavior | | |
| 20 reset cycles | 20 application witnesses | | |
| 20 boot / ROM probe cycles | 20 ROM witnesses, normal recovery | | |
| Optional approved flash | image verification + runtime witness | | |
| Multi-target independence | no cross-target actuation | | |
| Contention / cancellation | refusal / safe release | | |

Record actual logs, timestamps, measurement instruments, probe/flash receipts, artifact hashes, failed attempts and limitations. Distinguish COMMAND_ACK from ROM_SYNC, FLASH_VERIFIED and APPLICATION_WITNESS. Record electrical measurement independently.

Owner authorization for specific alias and allowed actions: ______

Agent evidence review, exact SHA and issue: ______

Do not mark a gate passed if its evidence is missing.
