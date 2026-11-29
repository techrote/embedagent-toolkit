# M0 electrical reference — candidates, not commissioned pin assignments

Scope: #2. No target is authorized by this document. Confirm actual PCB/revision, schematics, GPIO reset states, power rails, manual controls and transient behavior. All target leads must remain disconnected for initial firmware programming, debugging and driver-only tests.

## Candidate supervisor profiles

| Exact reference model | First candidate pair (RESET gate / BOOT gate) | Capacity after review | Serial transport |
|---|---|---|---|
| Espressif ESP32-S3-DevKitC-1 v1.0 | GPIO4 / GPIO5, J1 pins 4 / 5 | 1 initially; additional candidates 6/7, 8/9, 10/11, 12/13, 14/15, 16/17, 1/2, subject to module/PCB and pin-mux review | Onboard USB-UART, reserve GPIO43/44 and native USB GPIO19/20 |
| Espressif ESP32-C3-DevKitM-1 (ESP32-C3-MINI-1) | GPIO0 / GPIO1, J1 pins 9 / 10, **only if no 32 kHz crystal or other circuit uses them** | 1 initially; GPIO3/4/5 are possible further candidates only after schematic and JTAG review | Onboard USB-UART; reserve GPIO20/21 and native USB GPIO18/19 |
| ESP32-C3 SuperMini (owner stock; vendor/revision unknown) | GPIO0 / GPIO1 are candidates only | 0 enabled; 1 after exact revision, driver and lifecycle review | Native USB Serial/JTAG GPIO18/19; reserve UART0 GPIO20/21 |
| Unknown generic S3 or CYD variant | NONE | 0 until board identified | Verify actual hardware |

These are GPIO numbers, not generic header numbers. The S3 v1.0 pin list is a candidate for up to eight pairs, not approved assignments. Do not assume generic clones share the same layout. C3 GPIO6 has a reset-time pull-up when pad JTAG is enabled; exclude it and the external JTAG group from the initial profile. C3 GPIO18 has a documented high-level power-up glitch; reserve both USB pins. S3 GPIO18–20 have documented possible high-level glitches; exclude. Avoid strapping GPIOs, flash/PSRAM, LEDs, crystal pins in use, USB, console and debug signals. S3 GPIO4/5 have documented LOW glitches, not sufficient by themselves to establish safe HIGH-active gate behavior. Recheck actual bootloader, power-on, brownout, watchdog and firmware update paths on a scope. No eFuse changes.

References (vendor HTML, reviewed 2026-11-29):
- [S3 DevKitC-1 v1.0 header and schematic guide](https://docs.espressif.com/projects/esp-dev-kits/en/latest/esp32s3/esp32-s3-devkitc-1/user_guide_v1.0.html)
- [C3 DevKitM-1 header and schematic guide](https://docs.espressif.com/projects/esp-dev-kits/en/latest/esp32c3/esp32-c3-devkitm-1/user_guide.html)
- [S3 reset/power-up GPIO checklist](https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32s3/schematic-checklist.html)
- [C3 reset/power-up GPIO checklist](https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32c3/schematic-checklist.html)
- [S3 ROM boot straps](https://docs.espressif.com/projects/esptool/en/latest/esp32s3/advanced-topics/boot-mode-selection.html)
- [C3 ROM boot straps](https://docs.espressif.com/projects/esptool/en/latest/esp32c3/advanced-topics/boot-mode-selection.html)

## Driver reference and fault analysis

![Driver reference](diagrams/open-drain.svg)

Use one verified logic-level low-side NMOS per active-low line, source to common GND, drain to target button signal, gate via resistor to supervisor output, gate pulldown to common GND. Initial values 220 Ω and 100 kΩ; candidate parts BSS138 or 2N7002 are not blanket substitutions: qualify actual manufacturer's part at VGS=3.3 V, including pinout, worst-case sink voltage, leakage and gate-charge behavior. Target's pullup only; no supply rail connection. Measure actual target idle and pressed levels; for EN of S3/C3 vendor low threshold is 0.25×VDD max; use applicable target datasheet for the boot strap threshold. At 3.3 V and a hypothetical 10 kΩ pullup, steady sink current is roughly 0.33 mA; measure the actual board, including EN RC transients and any active auto-reset circuit. A pullup estimate is not proof of compatibility.

| Fault | Mitigation / required evidence |
|---|---|
| Supervisor high-Z/unpowered | external pulldown; verify no target backfeed and both lines released |
| Supervisor pin driven high during startup/ROM/USB update | pulldown does not defeat active high; scope every lifecycle; change pin or use qualified default-off interlock if unsafe |
| GPIO stuck high / CPU stalls | software deadlines cannot guarantee physical release; evaluate hardware timeout/global enable interlock; never claim hardware fail-safe from software alone |
| Target auto-reset circuit conflict | inspect actual schematic, verify no push-pull contention, use one reset controller at a time |
| Target BOOT GPIO reused as application output | no actuation until target firmware permits sinking safely; inspect application/board; do not short a push-pull output |
| Ground/power mismatch | power down both boards, common signal ground only after verification, isolate non-compatible domains; no backfeed via peripherals |
| Incorrect MOSFET pinout | verify package pinout and body diode with unpowered test; driver-only fixture first |

## Practical commissioning target

One S3 or C3 supervisor, two MOSFETs, two 220 Ω resistors, two 100 kΩ resistors, breadboard/breakouts, two USB data cables, three target signal leads, meter and preferably scope/logic analyzer. If you have no transistors yet, do not directly connect push-pull GPIO to EN/BOOT as a substitute. Start with driver-only 10 kΩ test pullups as described in [assembly guide](02-assemble-and-wire.md). Disconnect target leads during supervisor provisioning. Report exact board photos/revisions and measured results to #2/#10; leave all candidate profiles disabled by default. No physical qualification claimed.

## Owner SuperMini stock (two boards available)

See [Apache NuttX Tenstar Robot SuperMini reference](https://nuttx.apache.org/docs/latest/platforms/risc-v/esp32c3/boards/esp32c3-supermini/index.html); this is one third-party reference, not identification of the owner's boards. Typical GPIO0/1 are broken out, GPIO9 BOOT is a header pin and RESET acts on EN via its switch, often not a header pin. GPIO8 may carry an active-low LED; leave it untouched. Do not infer which RESET switch pad is EN from a photograph without continuity and schematic verification. First provision a single USB-only supervisor with all leads disconnected per [USB-only guide](05-supermini-usb-only.md); retain the second as a target for later commissioning. No extra GPIO pairs approved.
