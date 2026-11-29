# HWLAB adapter proposal — boardtxn v1

**Proposed, mock-only.** #15 owns HWLAB integration. Inspected #20 `586fa5ed3ec67f1d8a671474314a2e7f18055c2c`: hwlab.py v0.1 has an application-only Windows binding (open-cdc/send-tts/capture-uac), immutable attempt receipts, and a private HWLAB lease keyed on usb_pnp_id. It does not authorize flash/reset. Its manual step cannot become PASS automatically. Existing independent measurement and owner listening gates are unchanged.

## Boundary

A single local transaction owns reservation, identity, boot, ROM sync, flash, verify, reset and application monitoring through cleanup. The caller passes a versioned registry binding, exact approved transaction manifest and private artifact directory, never a raw shell or arbitrary GPIO command. Commands are `boardtxn.py doctor|plan|run`; real use is blocked. No network, service, privileged process or separate firmware supervisor. The CLI emits a single summary JSON with exit code and attempt directory; full receipts are local and immutable. A subprocess caller can invoke with an argument vector, not shell=True.

The Python prototype is `execute(registry, manifest, artifacts, root, adapter=None, clock=time.monotonic) -> (attempt_path, receipt)`. `Mock.execute(stage, request_id, deadline) -> terminal receipt` is the typed adapter seam. A future live implementation must not subclass/mock its way around the evidence gate; introduce a separately qualified implementation with explicit owner grant, verified capability and physical profile. It must supply actual terminal identities/session and bounded transport I/O. `close()` must close owned monitor and transport before lease release; if release/line state is ambiguous require human recovery. The current implementation refuses any non-Mock adapter.

### Proposed compatibility mapping (not integration evidence)

| boardtxn v1 | HWLAB v0.1 |
| --- | --- |
| manifest/source/image tuple digests | campaign source + artifact inventory; verify both |
| canonical target lease across app/ROM | replace/coordinate current separate lease; do not nest conflicting leases |
| MOCK stage PASS | outcome PASS/evidence MOCK only for mock campaigns |
| recovery_required or nonzero exit | BLOCKED/FAIL; preserve attempt and stop dependent steps |
| physical_acceptance NOT_RUN | physical acceptance NOT_RUN; no substitution for installation attestation |
| application-specific witness | separate CDC/UAC capture and owner listening still required |
| terminal cleanup | release only after all monitors and capture workers close |

Do not copy a real registry into a campaign pack, do not pass private serials into public receipts. The common lease namespace and identity mapping must be agreed before live integration: current HWLAB keys are Windows PnP IDs and current Resetaboot keys are reviewed topology/device/serial. A shared target identity resolver is required; they do NOT mutually exclude today. A single campaign must retain reservation through its subsequent measurement stages; a future scoped lease handle or same-process adapter will be needed instead of handing off a released CLI transaction. Existing HWLAB manual installation path remains owner-assisted; leave #20 untouched. No compatibility PASS until #15 runs its independent tests with contention, authorization, timeout, disconnect and evidence fault injection.

### Firmware contract to resolve

#21 USB-only has profile=c3-supermini-usb-only, gpio_control=false, enabled_mask=0 and evidence=NONE. It must not satisfy a physical transaction. The physical driver lane must freeze exact enabled profile/build, channel mapping, HELLO high-water, session, terminal STARTED/COMPLETE/ABORTED correlation, line release/watchdog and error semantics. Host must prove ROM identity independent of command ACK, account for USB churn and native USB DTR/RTS side effects. No mapping from current synthetic supervisor receipt fields to GPIO verbs is authorized.
