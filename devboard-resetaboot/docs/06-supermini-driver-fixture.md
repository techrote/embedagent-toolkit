# SuperMini driver-only electrical reference — one target, two drivers
**DRAFT / HOLD.** This is a reference circuit for unloaded bench qualification, not an approved assignment for the owner's unidentified boards. Do not attach a target; no physical PASS. Read [USB-only commissioning](05-supermini-usb-only.md) and [owner checklist](07-supermini-driver-handoff.md) first.

## Board envelope

Espressif's [C3 hardware checklist](https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32c3/schematic-checklist.html) shows GPIO0/1 high-Z after reset and not in its documented typical glitch list, but they are also the 32 kHz crystal pins. Verify that the exact supervisor PCB has neither crystal nor other circuitry on them. Typical reset states are not a proof of absence of ROM, bootloader, debugger, brownout or USB update transients. Scope them. The [NuttX Tenstar Robot V1601 reference](https://nuttx.apache.org/docs/latest/platforms/risc-v/esp32c3/boards/esp32c3-supermini/index.html) shows GPIO0/1 on headers; the actual two SuperMinis' manufacturer/revision is unknown. No exact schematic identified. Do not assume header numbering or PCB pad position. GPIO0 candidate RESET gate, GPIO1 candidate BOOT gate. Reserve GPIO2/8/9 straps, GPIO18/19 USB, GPIO20/21 UART, flash and any other occupied pins. No expansion.

On a target, verify GPIO9 BOOT continuity with both USB cables and peripherals removed; trace the other button to EN. A button normally shorts its signal to GND when pressed. Establish which switch pads belong to each side, verify ground on one side and the non-ground side against the exact schematic or identifiable EN pin/test point; measure resistance released vs pressed. In-circuit RC networks can confuse continuity; do not identify EN merely from a non-ground pad or photo. If EN cannot be positively identified without risky probing, stop. Confirm GPIO8 high for joint download and vendor-recommended GPIO2 high. Review target application GPIO9 usage; if it is a push-pull high output do not sink it. No soldering until owner review. Read [C3 ROM boot straps](https://docs.espressif.com/projects/esptool/en/latest/esp32c3/advanced-topics/boot-mode-selection.html).

## Exact candidate BOM (one logical target)

| Qty | Component | Specification |
|---:|---|---|
| 2 | Q1/Q2 | Alpha & Omega Semiconductor AO3400A, SOT-23, genuine traceable part |
| 2 | Rg | 220 ohm, 1%, >= 0.125 W |
| 2 | Rpd | 100 kilohm, 1%, >= 0.125 W |
| 2 | Rtest | 10 kilohm, 1%, >= 0.125 W, temporary fixture only |
| 2 | breakout | Bare SOT-23-to-2.54 mm adapter, no additional onboard circuitry; verify G/S/D by continuity |
| 1 | bench hardware | Breadboard or soldered fixture, individually removable signal leads, insulated wires, labeled test points |
| 2 | USB cables | Data-capable, independent supervisor/target paths |
| 1 each | instruments | DMM and oscilloscope (two channels minimum, preferably four; scope ground at verified common GND only) |

[AO3400A manufacturer datasheet Rev 3.1](https://www.aosmd.com/sites/default/files/res/datasheets/AO3400A.pdf), pp. 1–2: N-channel 30 V, ±12 V gate absolute maximum, specified maximum 48 milliohm at VGS=2.5 V, ID=3 A, TJ=25 C. This is a much stronger basis than threshold voltage alone for 3.3 V drive, not an on-resistance guarantee at every temperature. Gate leakage max 100 nA under stated test; drain leakage 1 µA at 25 C and 5 µA at 55 C under stated 30 V test. Typical input capacitance 630 pF, Qg typical 6 nC at 4.5 V. Pin orientation: datasheet top view, single terminal is drain, dot-side terminal of paired leads is gate, other paired lead is source; check part marking, exact package and adapter continuity, never assume breakout order. Intrinsic diode anode source, cathode drain. No substitute part approved. BSS138/2N7002 require manufacturer-specific 2.5–3.3 V guarantee and package review.

Rg limits initial gate charging current (ideal 3.3 V / 220 ohm = 15 mA before output resistance); Rpd sets external default-off and draws about 33 µA high, with nominal DC divider Vgate ~3.29 V. Scope gate drive; require >=2.5 V when on. 100 kΩ x typical 630 pF ~63 µs is a rough high-Z discharge time constant, not a maximum, not a pulse-width safety bound. Test drain nominal current 0.33 mA at 3.3 V/10 kΩ; simple nominal on-drop estimate is tiny but actual board EN capacitive inrush, leakage, pad loading, ground offsets and transients must be measured. No test of a resistor-load circuit proves compatibility with a real target.

## Stage A — fixture ONLY

![Two independent driver load circuits](diagrams/supermini-driver-fixture.svg)

With BOTH boards unpowered and all peripherals disconnected, fit 220 Ω from each candidate GPIO to gate, 100 kΩ gate to source/GND, source to supervisor GND; temporary 10 kΩ from each drain to verified supervisor 3.3 V. Two separate drains, no connection whatsoever to the target. Label all nodes and confirm wiring, body diode direction, unpowered continuity and no shorts; verify MOSFET orientation, actual regulator rail and scope ground. Never inject 5 V. Do not substitute direct GPIO wiring.

Record actual supervisor VDD; acceptable preliminary unloaded fixture observations: released gate <=0.2 V and drain >=0.9 x VDD; active gate >=2.5 V and <=VDD+0.1 V, drain <=0.1 V; no sustained or transient unintended drain assertion on either channel (capture both), no overshoot outside verified device limits. Pulses commanded at 100 ms; initial acceptance band 95–110 ms under nominal load, abort if >150 ms or never released. These are proposed bench criteria, not vendor thresholds. For each line measure gate and drain referenced to GND; trigger on falling drain and high gate; repeat while measuring the other drain to prove isolation. Use a scope with suitable sampling/pretrigger for short startup transients, not a DMM alone. DMM only is acceptable for static checks, timing/glitch gates NOT_RUN.

Order: no firmware/USB connection assumptions; inspect unpowered; USB-only diagnostic first; verify idle after driver fixture flash with target absent; scope cold start, plug/replug, manual RESET, ROM boot and firmware update paths, normal and forced watchdog/brownout only via separately reviewed safe bench procedure (do not short rails or intentionally undervolt an unreviewed board); perform one individually authorized pulse each, measure; repeat at least 10 isolated pulses each only after initial review; verify no effects on invalid/wrong-token/stale commands, unplug/host exit mid-pulse and reconnect; verify any fault returns to released within measured bounds or stop. USB disconnect may not be detectable; software continues bounded pulse and releases at scheduled tick if running. Do not assert an instantaneous disconnect response. Record full scope captures and measured timings privately.

STOP on incorrect pinout, component uncertainty, unexpected voltage or glitch, failed release, cross-channel effects, short/heat, unstable supply, identity/profile discrepancy or missing authorization. Remove power (both USBs if applicable), disconnect leads, investigate; no blind retry.

## Stage B — eventual harness, NOT AUTHORIZED

![Two-board eventual wiring](diagrams/supermini-target-hold.svg)

Remove both temporary 10 kΩ fixture pullups with all power disconnected. Target's own verified pullups/EN RC network set levels. Each drain only sinks its respective active-low target net; shared signal ground only, never connect the power rails. Independently powered target must remain released when supervisor unpowered; verify leakage/backfeed and both power-up orders only under later approved physical procedure. Review actual target schematic and application, manual switches, existing USB-UART DTR/RTS auto-reset transistors and other controllers. No competing reset controller or active-high drive. Target EN low criterion per vendor <=0.25 x target VDD; use GPIO9 datasheet thresholds and measure strap timing (minimum hold after EN rises 3 ms per vendor). A 100 ms settle phase is a conservative candidate only. No live target authorization by this PR.

## Fault containment and interlock decision

| Case | Mitigation and remaining gate |
|---|---|
| Supervisor high-Z/unpowered | External Rpd; inspect body diode and measure target-to-supervisor leakage/backfeed with later approved fixture. |
| ROM, startup, USB update, reset, brownout | Safe output latch before GPIO output enable, external Rpd. Scope required; an actively high pin defeats Rpd. |
| Hard CPU stall, debugger halt, stuck-high GPIO, MOSFET short | Software timeouts and TWDT cannot ensure release. Removable disconnected drain links are the current physical isolation. No unattended attached control. |
| Serial loss, partial frame, backpressure | Single task, bounded frame and pulse; zero-wait USB calls, abort and stop on send failure; no cable-presence claim. |
| Manual switch/auto-reset and GPIO9 application | Review actual circuit and software; prohibit competing drivers, check target-owned pullups and strap timing. |
| Wrong rail/ground, hot rewiring | Both boards and peripherals unpowered when changing any wiring, common verified GND only, never join rails. |

Proposed later independent interlock: a hardware default-low enable window gating BOTH MOSFET gate signals through logic with external pulldowns. A non-retriggerable one-shot started by independent arm edge, designed to inhibit retrigger until arm returns low and explicit new transaction, must close after a measured worst-case <500 ms (nominal window above 300 ms including margin). A separate normally-open removable enable link provides operator isolation. Review logic supply sequencing, input/output off-state leakage, brownout reset, stuck-high arm, output stuck-high, gate short and component failure; a watchdog pulse train alone or retriggerable timer does not solve a stuck-high trigger. Select exact parts and verify worst-case tolerance and failure behavior in a separate design/measurement; not implemented here. Until this is reviewed and physically qualified, **unattended target actuation is blocked**, not merely a software toggle.
