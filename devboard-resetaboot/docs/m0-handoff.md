# M0 initial implementation handoff

Draft / HOLD, 2026-11-29. This tranche is deliberately limited to reviewed-reference candidates and a host-buildable model. No target wiring or live actuation authorized.

- #2: candidate S3 and C3 reference profiles, fault analysis, links and BOM. Exact owner's devboard variants unknown; check schematic, startup and actual electrical behavior. C3 generic boards remain unidentified/disabled.
- #3: draft bounded protocol grammar, state/receipt semantics, replay policy and portable C++ model + tests. Serial framing, session nonce and receipt schema/adapter remain open.
- #4: portable sequencer foundation only; real firmware adapter, build and watchdog review pending.
- #5: host worker can implement fake transport against protocol; no production CLI yet.
- #8: native model CI configured for Linux/Windows. Hosted CI does not touch hardware. Record actual results by exact head; do not treat a queued run as a pass.

Owner can inventory boards while this is developed. Useful details: front/back photos and markings of C3/S3, USB connector and bridge, visible BOOT/RST pads, any known PCB revision; quantity of MOSFETs/resistors/breadboards and whether a scope is available. Do not connect live targets before #2/#10.
