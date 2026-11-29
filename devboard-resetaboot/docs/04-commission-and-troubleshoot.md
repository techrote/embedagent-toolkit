# 4 — Commission, troubleshoot and expand

**No physical qualification has yet been performed.** Use the released evaluator from #8/#10, after electrical review and one-target assembly. Keep actual evidence local unless deliberately sanitized for publication.

## Stage A — Single-target acceptance

| Gate | Expected evidence |
|---|---|
| Hardware review | Exact schematic, pinout, compatible MOSFET, checked wiring, measured idle/active signals |
| Startup / disconnect | Released control lines, no unintended assertion, no persistent reset; transient measurements where available |
| Normal reset | 20/20 cycles with expected application witness |
| Boot / ROM probe | 20/20 cycles with identified ROM response and safe return to normal boot |
| Manual controls | Buttons remain usable; no unexpected interaction with auto-reset |
| Optional flash | Explicit owner approval; approved diagnostic image, hash, offsets, verification, application witness |

Use bounded repetitions only on commissioned boards with safe firmware/peripherals. Record failed iterations rather than silently retrying or dropping them. A simulated test, receipt or USB enumeration is insufficient for physical PASS. If scope measurements are not available, state which glitch/timing checks remain open.

## Stage B — Scale

![Bench overview](diagrams/bench.svg)

Add just one target after the first passes. Repeat the full identification, wiring, electrical and acceptance steps independently. Label each three-wire harness and USB lead with a logical alias. Confirm no operation on target A disturbs target B; test contention refusal and safe cleanup. Expand toward eight channels only with reviewed supervisor pin capacity, stable USB power budget, verified ground and independent physical evidence. Use a powered data hub if necessary; do not join target power rails. Add any GPIO expander only after separate default-off and bus-fault review.

## Troubleshooting

| Symptom | Action |
|---|---|
| Target held in reset | Stop; unplug supervisor and target USB, disconnect control leads, check gate pulldown, MOSFET orientation, EN and existing auto-reset circuitry |
| Boot command ACK but no ROM response | Verify actual BOOT/EN line sequence, correct strap GPIO, C3 GPIO8 / S3 GPIO46 state, target identity and transport |
| USB COM disappears | Re-enumeration may be normal; resolve approved ROM/app identity with deadline. Never select first new port |
| Wrong board or multiple matches | Refuse operation; unplug/re-identify devices; update explicit local registry only after owner confirmation |
| Manual buttons stop working | Power down, disconnect supervisor leads and compare board behavior; review circuitry before reconnecting |
| Repeated boot or reset on opening serial | Investigate DTR/RTS/driver behavior; exclusive serial ownership, reset overrides and tested transport configuration |
| Supervisor crash/connection loss | Stop active work, release if reachable, disconnect power/control harness if unsafe; inspect and requalify |
| Target still powered after supposed power-off | Backfeed may exist via USB/peripherals; core EN reset is not power switching. Disable power feature and review |

## Emergency recovery

1. Cancel agent workflow and close serial monitors. If reachable issue release; do not rely on software if electrical behavior is abnormal.
2. Disconnect USB/power from supervisor and affected targets, remove RESET/BOOT control leads, then restore target standalone power.
3. Test original manual reset/boot function, inspect wiring, record fault and require explicit recommissioning before agent access.
4. If target has connected powered peripherals, isolate all sources before changing wiring. No mains work.

## Later work

True power switching requires a qualified low-voltage load switch or controllable hub, current/inrush/backfeed analysis, and owner authorization. Remote bridge requires authentication, scoped commands, local policy and leases; no exposed public control port. Neither is required for the first useful release.

Complete [commissioning record](commissioning-record.md) and link sanitized evidence to #10.
