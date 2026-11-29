# Portable supervisor core (M0 initial implementation)

Native deterministic C++17 model for #3 and a starting point for #4. The model contains a strict request parser, immutable disabled-by-default channel mask, commanded output state, single active operation, phase deadlines, replay refusal, release and clock-fault latch. No GPIO writes or USB serial adapter exist yet; nothing here should be flashed. Use the protocol contract at ../protocol/v1.md.

Native build/test (Windows/Linux):
```text
cmake -S firmware -B build/core
cmake --build build/core --config Debug
ctest --test-dir build/core -C Debug --output-on-failure
```

Run from devboard-resetaboot. This is model evidence only. Next work: bounded serial framing, receipt serialization, physical identity/session, explicit profile provisioning, safe GPIO adapter and hardware watchdog/interlock analysis, ESP32-S3/C3 build, real transport tests and electrical qualification. Adapter must apply safe transition ordering (release reset before boot when aborting, BOOT released before asserting reset for RESET) and never infer actual target state from commanded lines. Avoid blocking serial writes while pins asserted.
