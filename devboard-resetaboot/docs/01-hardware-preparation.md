# 1 — Parts and electrical preparation

**PRELIMINARY:** conceptual reference, not an approved board-specific build drawing. Complete #2 electrical review and identify your exact revisions before connecting a live target. Never assume a connector pinout from a marketing name.

## Step 1 — Gather components

| Item | One target | Eight targets (later) |
|---|---:|---:|
| ESP32-S3 devboard with independent USB data connection | 1 | 1 if enough qualified GPIOs |
| Logic-level low-side N-MOSFET, e.g. BSS138 or 2N7002 subject to datasheet/drive verification | 2 | 16 |
| 220 Ω gate series resistor (starting value) | 2 | 16 |
| 100 kΩ gate-to-ground pulldown | 2 | 16 |
| Breadboard, suitable breakout/adapters for SMD parts, labeled jumpers | 1 set | as required |
| USB data cables | 2 | 9 |
| Digital multimeter; oscilloscope/logic analyzer useful | 1 | 1 |
| Optional driver-only test pullup (10 kΩ to verified 3.3 V) | 1–2 | reusable |

Do not substitute a MOSFET solely by name; check its pinout, gate-voltage operation and on-resistance at available 3.3 V gate drive. Use the correct package breakout, particularly for SOT-23. Avoid shorted/split breadboard power rails. Existing target pullups should remain in place; no extra target supply rail is connected.

## Step 2 — Identify exact boards

Photograph front/back, record board manufacturer, PCB revision, MCU, connector type and USB bridge/native USB. Obtain actual schematic and transistor pinout. Locate GND, active-low reset and active-low boot contacts from schematic and confirm with unpowered continuity where possible. Prefer existing headers; if only button pads are exposed, inspect for accessibility and solder only with power disconnected. Do not connect an unidentified pad.

| Family | Typical reset | Typical boot net | Notes |
|---|---|---|---|
| ESP32 / CYD | EN | GPIO0 | CYD revisions differ; verify PCB and other straps |
| ESP32-S3 | EN | GPIO0 | GPIO46 must be low/floating for serial download |
| ESP32-C3 | EN | GPIO9 | GPIO8 must be high for reliable download |
| ESP32-S2 (future) | EN | GPIO0 | verify straps and USB transport |
| ESP8266 (future) | RST | GPIO0 | also verify enable and GPIO2/GPIO15 straps |

These are chip-level examples, not header locations. Source: [ESP32](https://docs.espressif.com/projects/esptool/en/latest/esp32/advanced-topics/boot-mode-selection.html), [S3](https://docs.espressif.com/projects/esptool/en/latest/esp32s3/advanced-topics/boot-mode-selection.html), [C3](https://docs.espressif.com/projects/esptool/en/release-v4/esp32c3/advanced-topics/boot-mode-selection.html). Check the actual board schematic and chip datasheet as well.

## Step 3 — Select supervisor pins

Use a reviewed supervisor profile only. Avoid strapping, flash/PSRAM, native USB, programming UART, onboard peripherals and pins with unsafe startup behavior. Choose two distinct output GPIOs per target. Map logical channels to physical pins in the approved firmware manifest. Do not infer pin numbers from this document. The supervisor must always start with all driver gates low or high impedance with external pulldowns.

## Step 4 — Confirm electrical compatibility

![One low-side driver](diagrams/open-drain.svg)

The MOSFET acts as an electrically controlled button: gate LOW/off releases the target line; gate HIGH/on sinks it to common ground. The target supplies its own pullup. Source to ground, drain to target signal, gate driven via resistor and pulled to ground. Never connect supervisor 3.3 V or 5 V to target control nets; never push-pull drive a strap high.

With the exact target powered separately and no supervisor wiring, verify the idle voltage and physical-button asserted voltage against the schematic. Stop if incompatible voltage, active-high behavior, non-grounded switch, unexpected pullups, shared circuitry contention, or uncertain pinout. A suitable isolated contact-emulation approach may be necessary for incompatible hardware; do not improvise.

Proceed to [assembly](02-assemble-and-wire.md) only after the review and part identification.
