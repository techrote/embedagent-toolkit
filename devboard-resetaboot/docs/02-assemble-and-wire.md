# 2 — Assemble and connect

**Preliminary; use only after #2 electrical design review and verified board pin profiles.** Work on one target initially. Disconnect all USB/power and other peripherals when assembling or changing wiring. Keep a means of quickly disconnecting each control lead.

## Step 1 — Assemble the two drivers with target disconnected

![Single driver](diagrams/open-drain.svg)

For each channel (RESET, BOOT):
1. Identify gate, drain and source from the exact MOSFET datasheet and breakout markings.
2. Connect source to supervisor ground.
3. Connect gate to its assigned supervisor GPIO through 220 Ω.
4. Connect 100 kΩ from the gate node to ground (after the series resistor).
5. Leave drain disconnected from the target. Label it RESET or BOOT.
6. Repeat with a distinct GPIO and second MOSFET. Check for accidental cross-connections.

## Step 2 — Unpowered inspection

With all power removed, verify component orientation, ground continuity, correct gate resistor and pulldown connections and no shorts between signal nets and supply rails. A MOSFET body diode may conduct in one multimeter polarity; compare to datasheet rather than treating any reading as a short. Check breadboard rail breaks and that GND is not mistaken for 5 V. Do not measure resistance on energized hardware.

## Step 3 — Driver-only powered test

With target still disconnected, fit a temporary 10 kΩ pullup from each drain under test to the supervisor's verified 3.3 V rail (test fixture only). Connect supervisor USB; use the reviewed firmware and local diagnostic operation when available. Confirm gate low/off and drain near 3.3 V when released; gate high and drain near ground while asserted. Verify both channels individually, no cross-channel transitions and automatic release after bounded pulses. A meter may miss transient glitches: use scope/logic analyzer for startup, reboot and reset timing if available; otherwise record transient checks as NOT_RUN.

Disconnect USB and remove temporary test pullups before attaching a target. The target's own pullup is the only intended pullup in normal operation.

## Step 4 — Connect one verified target

![Two-channel physical wiring](diagrams/one-target.svg)

With both boards unpowered:
1. Connect verified GND to common ground.
2. Connect RESET driver drain to verified target EN/RESET button signal.
3. Connect BOOT driver drain to verified target BOOT strap/button signal.
4. Check all connections against reviewed profile; do not join power rails or connect unknown pins.
5. Connect supervisor USB first and check released state. Then connect target's own USB data cable. If any line is unexpectedly low or USB disconnects, remove power and inspect; do not try repeated reset cycles.

Existing target buttons should still operate normally. Existing USB-UART auto-reset circuitry may interact with control signals. Review the schematic, check idle state and use one reset mechanism per session. Do not bypass original circuitry without design review.

## Step 5 — Confirm idle and recovery

Measure target-side idle EN and BOOT against expected values. Observe supervisor reset/startup with target safely connected only after driver-only tests pass. Target must not be left in reset or bootloader due to an unpowered or restarted supervisor. Test manual buttons. Record measurements and wiring photo/diagram in the [commissioning record](commissioning-record.md). If uncertain, disconnect and stop.

Next: [host setup and first target](03-host-and-first-target.md).
