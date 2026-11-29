# HWLAB — HARDWARE-EVALUATION-LAB-001

## Reusable embedded hardware qualification and owner acceptance

**Repository:** https://github.com/techrote/embedagent-toolkit  
**Principal tracker:** https://github.com/techrote/embedagent-toolkit/issues/13  
**Scope:** `hardware-evaluation-lab/`  
**Execution:** Extra High or Codex; local Windows Codex for physical evaluation. Use concurrent independent specialists where available: campaign contract/executor; Windows USB/audio measurements; independent QA/evidence and delivery. Keep ownership disjoint.

### Mission

Deliver the first reusable hardware evaluation laboratory, starting with a mock-qualified and Windows-runnable campaign runner and a concrete ESP32-S3 USB speech qualification campaign. Read the HWLAB charter, all live work-package issues #14–#18, and `devboard-resetaboot/README.md`, `AGENTS.md` and architecture documents. Discover current source, branches, PRs and CI before writing. Reuse the existing Resetaboot programme #1–#12; do not fork or reimplement its GPIO, reset, boot, flash, registry or lease layer.

### A — Campaign and policy contract (#14)

Define and implement versioned JSON manifests for immutable campaign definitions, separately supplied private local target/endpoint bindings and authorization, and structured receipts. Validate exact artifact/source/toolchain identity, approved actions and image tuple, expected step inventory, capabilities, deadlines, retries, cleanup, recovery and acceptance thresholds. Define explicit errors, stable exit codes, PASS/FAIL/SKIP/NOT_RUN/BLOCKED, and evidence classes from mock/command acknowledgement through physical application observation and human acceptance. Refuse ambiguous identity, stale or absent authorization/lease, unsupported commands, invalid hashes or unsafe paths. Preserve raw evidence privately and provide redacted export. Test negative cases before implementation of mutation.

### B — Local campaign execution (#15)

Implement a Windows-first, portable Python or justified alternative CLI for doctor, inventory, validate, plan, dry-run, run, offline replay and export. Use typed bounded adapters and a per-target lease across the whole physical transaction. Provide deterministic mocks and a manual owner action/handover adapter. Integrate a qualified boardctl API only after checking its actual documented contract; fail closed if unavailable. Do not bypass boardctl policy with raw GPIO or unrestricted shell. Separate read-only discovery, approved flash, monitoring, application tests and recovery. Revalidate identity before every mutation and following re-enumeration. Handle cancellation, disconnect, timeout, stale leases, corrupted artifacts, overlapping runs, missing tools and cleanup with preserved receipts. Ordinary hosted CI must use mocks only.

### C — Windows measurement adapters (#16)

Implement explicit composite USB device/CDC/UAC capture endpoint identification, binding and verification. Use documented Windows APIs or narrowly pinned libraries; provide Linux support where feasible. Capture only the explicitly authorized device stream, never a default microphone. Keep control and audio transport separate. Record original PCM and actual format, clocks, capture boundaries, latency and uncertainty, silence/continuity/clipping, endpoint lifecycle, command/response correlation, target-reported render deadlines, underflows, FIFO short writes, heap and stack telemetry. Verify production adapters with instrumented tests and independent offline evidence checks; distinguish absent endpoint, mock and actual endpoint outcomes. Avoid unrelated driver changes.

### D — First campaign (#17)

Prepare the pilot for MICROVOX and LPC-SPEAK, governed by https://github.com/techrote/USBaudio-ESP32S3/issues/34. At bootstrap PR #30 software-qualified source is beb2ec2848fc8a38d6114e6a23272c74b08365f1; run 46262599470 passes 6/6. Rediscover and freeze an eligible exact source and associated image archive digests, verify actual flasher_args and recovery procedure, and use the original physical handover in that repository. Do not alter speech synthesis or active second-wave branches.

Use the common 17-item corpus and explicit phonemes; verify CDC and UAC2, command admission/completion, pressure/malformed/refusal behavior, cancellation-to-silence with host/USB pipeline bounds, repeated phrases, disconnect/reconnect, suspend/resume and actual captured WAVs. Measure target-reported and host-observed timing/resources separately. Plan at least 30 minutes sustained playback per engine where authorized. Treat automatic transcription only as a proxy; owner listening and intelligibility have their own gate.

If local access and explicit device-specific authorization are absent, finish and mock-qualify the executable campaign, publish exact commands and list the necessary owner actions. Do not guess a COM port, flash, reset, modify drivers, record audio or fabricate results. No broad permission or earlier device authorization transfers automatically.

### E — Qualification, packaging and expansion (#18)

Run Windows/Linux native CI on exact committed sources, including failure injection for all policy and transport boundaries. Verify extracted evaluator packages, pinned dependencies, manifest/hash/receipt integrity and a reproducible synthetic capture. Supply a Windows launch guide, illustrated local workflow referencing existing Resetaboot wiring guides, an owner checklist, negative evidence and a precise handoff. Do not publish owner serial identifiers, machine paths, private logs/captures or credentials. The public repository holds only generic software, templates and synthetic data; optional private humacceptance linkage requires owner opt-in.

After the pilot, scope separate CYD and FM-1/CYDaux campaigns against actual qualified platform routes. Do not presume CYD physical DAC/ISR qualification or physical FM-1 flashing authorization. No remote bridge, power switching, security-state/eFuse changes, erase-all, arbitrary GPIO or new electrical design in this mission.

### Delivery gate

Deliver runnable source, mock and native regression suites, campaign and local-binding schemas, CLI, measurement adapters, independently replayable receipts, pilot campaign and Windows evaluator/handover. Explicitly document unavailable capabilities and dependencies. Keep hardware-dependent tests gated locally and standard hosted CI mock-only. Advance the bootstrap PR or open narrowly scoped successor PRs; preserve prior qualified revisions and concurrent worker branches. Final disposition Draft/HOLD, exact-head qualification and independent review before promotion. No automatic merge or physical mutation.
