"""RESETABOOT transaction CLI v1. MOCK only. No serial or subprocess execution."""
import argparse
import copy
import hashlib
import json
import os
import sys
import time
import uuid
from pathlib import Path

from boardtxn_lease import Busy, Lease, LeaseExpired, private_root, target_keys, lock_name
from boardtxn_policy import (SCHEMA, STAGES, MUTATIONS, DEADLINES, ESPTOOL, Refused,
                             fields, require, load, digest, verify_files, plan,
                             validate_manifest, matches, PORT)

VERSION = "0.1.0"
MILESTONES = {"boot": "COMMAND_ACK", "identify-rom": "ROM_SYNC",
              "verify": "FLASH_VERIFIED", "diagnose": "APPLICATION_WITNESS"}
OK, REFUSED, CONTENTION, FAILED, RECOVERY, CANCELLED = 0, 2, 3, 4, 5, 6

class Ambiguous(RuntimeError):
    pass

def write_new(path, obj):
    # Immutable per-attempt files. Flush before subsequent side effects.
    with path.open("x", encoding="utf-8") as f:
        json.dump(obj, f, sort_keys=True, indent=2, allow_nan=False)
        f.write("\n")
        f.flush()
        os.fsync(f.fileno())

class Mock:
    """Deterministic fixture transport. No USB enumeration or OS processes."""
    mode = "MOCK"
    def __init__(self, target, project, fault=None):
        self.target = target
        self.project = project
        self.fault = fault
        self.session = "mock-boot-instance"
        self.calls = []
        self.monitor_open = True
        self.phase = "APP"
        self.closed = False

    def execute(self, stage, request_id, deadline):
        self.calls.append(stage)
        if stage == self.fault:
            raise TimeoutError("synthetic timeout")
        t, p = self.target, self.project
        if stage == "identify-supervisor":
            data = {"supervisor": t["supervisor"], "port": "COM901", "matches": 1}
        elif stage in ("identify-app", "identify-application"):
            require(self.phase == "APP", "not in app")
            data = {"identity": t["app"], "port": "COM902" if stage == "identify-app" else "COM904",
                    "matches": 1}
        elif stage == "build":
            data = {"source": p["source"], "adapter": p["adapter"], "build_version": p["build_version"],
                    "images": p["images"]}
        elif stage == "close-monitor":
            self.monitor_open = False
            data = {"monitor_closed": True}
        elif stage == "boot":
            require(not self.monitor_open and self.phase == "APP", "monitor or phase conflict")
            self.phase = "ROM"
            data = {"channel": t["supervisor"]["channel"], "result": "COMPLETE",
                    "reset_asserted": False, "boot_asserted": False}
        elif stage == "identify-rom":
            require(self.phase == "ROM", "not in ROM")
            data = {"identity": t["rom"], "port": "COM903", "matches": 1, "chip": p["chip"],
                    "flash_size": t["flash_size"], "security_changes": False, "rom_sync": True}
        elif stage in ("flash", "verify"):
            require(self.phase == "ROM" and not self.monitor_open, "ROM or monitor conflict")
            data = {"identity": t["rom"], "port": "COM903", "chip": p["chip"],
                    "flash_size": t["flash_size"], "images": p["images"],
                    "monitor_closed": True, "verified": stage == "verify"}
        elif stage == "reset":
            require(self.phase == "ROM" and not self.monitor_open, "ROM or monitor conflict")
            self.phase = "APP"
            data = {"channel": t["supervisor"]["channel"], "result": "COMPLETE",
                    "reset_asserted": False, "boot_asserted": False}
        elif stage == "monitor":
            require(self.phase == "APP", "not in app")
            self.monitor_open = True
            data = {"identity": t["app"], "port": "COM904", "monitor_open": True}
        elif stage == "diagnose":
            require(self.monitor_open and self.phase == "APP", "no application monitor")
            data = {"identity": t["app"], "source": p["source"], "witness": p["witness"]}
        else:
            raise Refused("unsupported stage")
        return copy.deepcopy({"schema": SCHEMA, "mode": "MOCK", "stage": stage,
                              "request_id": request_id, "session": self.session,
                              "terminal": True, "result": "OK", "data": data})

    def close(self):
        self.monitor_open = False
        self.closed = True

def validate_receipt(row, stage, request_id, session, t, p, ports):
    fields(row, "schema mode stage request_id session terminal result data")
    require(type(row["schema"]) is int and row["schema"] == SCHEMA and row["mode"] == "MOCK"
            and row["stage"] == stage and type(row["request_id"]) is int
            and row["request_id"] == request_id and row["terminal"] is True and row["result"] == "OK",
            "invalid or missing terminal receipt")
    require(type(row["session"]) is str and 0 < len(row["session"]) <= 128
            and (session is None or row["session"] == session), "stale or changed supervisor session")
    d = row["data"]
    require(type(d) is dict, "invalid receipt payload")
    if stage == "identify-supervisor":
        fields(d, "supervisor port matches")
        require(d["supervisor"] == t["supervisor"] and type(d["matches"]) is int and d["matches"] == 1
                and matches(PORT, d["port"]), "supervisor identity/capability ambiguity")
        ports["supervisor"] = d["port"]
    elif stage in ("identify-app", "identify-application", "identify-rom"):
        rom = stage == "identify-rom"
        fields(d, "identity port matches chip flash_size security_changes rom_sync" if rom else
               "identity port matches")
        require(d["identity"] == t["rom" if rom else "app"] and type(d["matches"]) is int
                and d["matches"] == 1 and matches(PORT, d["port"])
                and d["port"] != ports["supervisor"], "ambiguous target identity or role")
        if rom:
            require(d["chip"] == p["chip"] and type(d["flash_size"]) is int
                    and d["flash_size"] == t["flash_size"] and d["security_changes"] is False
                    and d["rom_sync"] is True, "ROM chip/flash metadata mismatch")
        ports["rom" if rom else "app"] = d["port"]
    elif stage == "build":
        require(d == {k: p[k] for k in ("source", "adapter", "build_version", "images")},
                "build provenance mismatch")
    elif stage == "close-monitor":
        require(d == {"monitor_closed": True} and d["monitor_closed"] is True, "monitor still owned")
    elif stage in ("boot", "reset"):
        fields(d, "channel result reset_asserted boot_asserted")
        require(type(d["channel"]) is int and d["channel"] == t["supervisor"]["channel"]
                and d["result"] == "COMPLETE" and d["reset_asserted"] is False
                and d["boot_asserted"] is False, "ambiguous command completion")
    elif stage in ("flash", "verify"):
        fields(d, "identity port chip flash_size images monitor_closed verified")
        require(d["identity"] == t["rom"] and d["port"] == ports["rom"]
                and d["chip"] == p["chip"] and d["flash_size"] == t["flash_size"]
                and d["images"] == p["images"] and d["monitor_closed"] is True
                and d["verified"] is (stage == "verify"), "flash receipt/target mismatch")
    elif stage == "monitor":
        fields(d, "identity port monitor_open")
        require(d["identity"] == t["app"] and d["port"] == ports["app"]
                and d["monitor_open"] is True, "monitor ownership or identity mismatch")
    elif stage == "diagnose":
        require(d == {"identity": t["app"], "source": p["source"], "witness": p["witness"]},
                "application witness mismatch")
    return row["session"]

def execute(registry, manifest, artifacts, root, adapter=None, clock=time.monotonic):
    """Run one synthetic transaction. Caller-supplied mock for fault injection only."""
    target = validate_manifest(registry, manifest)
    project = manifest["project"]
    verify_files(project, artifacts)
    if adapter is None:
        adapter = Mock(target, project)
    require(isinstance(adapter, Mock) and adapter.mode == "MOCK", "live adapter is not implemented")
    root = Path(root)
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    attempts = root / "attempts"
    attempts.mkdir(mode=0o700, exist_ok=True)
    attempt = attempts / ("mock-" + uuid.uuid4().hex)
    attempt.mkdir(mode=0o700)
    # Include only a hash in marker filenames; lock all reviewed identities
    # to prevent alias changes or a different registry from bypassing contention.
    keys = target_keys(target)
    marker_dir = root / "recovery"
    marker_dir.mkdir(mode=0o700, exist_ok=True)
    markers = [marker_dir / (lock_name(k) + ".json") for k in sorted(keys)]
    owned_markers = []
    rows = []
    ports = {}
    code, reason, cleanup = OK, "complete synthetic transaction", "NOT_RUN"
    session = None
    lease = Lease(root / "leases", keys, manifest["deadline_s"], clock)
    write_new(attempt / "input.json", {"mode": "MOCK", "registry_sha256": digest(registry),
              "manifest_sha256": digest(manifest), "manifest": manifest, "version": VERSION})
    try:
        with lease:
            try:
                require(not any(p.exists() for p in markers), "prior ambiguous attempt; HUMAN_REQUIRED")
                for request_id, stage in enumerate(STAGES, 1):
                    start = clock()
                    try:
                        lease.check()
                        deadline = min(lease.deadline, start + DEADLINES[stage])
                        # Check artifact again directly before the mock write.
                        if stage in ("build", "flash", "verify"):
                            verify_files(project, artifacts)
                        if stage in MUTATIONS:
                            # Persist intent before issuing the first mutation; a crash
                            # leaves recovery markers. No automatic retries/replays.
                            if not owned_markers:
                                for path in markers:
                                    write_new(path, {"mode": "MOCK", "attempt": attempt.name,
                                                     "reason": "unfinished transaction"})
                                    owned_markers.append(path)
                            write_new(attempt / (stage + ".intent.json"),
                                      {"mode": "MOCK", "stage": stage, "request_id": request_id,
                                       "session": session})
                        receipt = adapter.execute(stage, request_id, deadline)
                        lease.check()
                        if clock() >= deadline:
                            raise TimeoutError("stage deadline exceeded")
                        session = validate_receipt(receipt, stage, request_id, session,
                                                   target, project, ports)
                        row = {"stage": stage, "outcome": "PASS", "evidence": "MOCK",
                               "simulated_milestone": MILESTONES.get(stage),
                               "elapsed_ms": round((clock()-start)*1000), "receipt": receipt}
                    except (Exception, KeyboardInterrupt) as exc:
                        code = RECOVERY if owned_markers else (CANCELLED if isinstance(
                            exc, (KeyboardInterrupt, LeaseExpired)) else FAILED)
                        reason = "HUMAN_REQUIRED: inspect state; no replay" if owned_markers else type(exc).__name__
                        row = {"stage": stage, "outcome": "FAIL", "evidence": "MOCK",
                               "error": type(exc).__name__, "recovery": reason}
                    rows.append(row)
                    write_new(attempt / (stage + ".json"), row)
                    if code != OK:
                        break
            except (Exception, KeyboardInterrupt) as exc:
                code, reason = RECOVERY if owned_markers or any(p.exists() for p in markers) else FAILED, type(exc).__name__
            finally:
                # Adapter owns and closes its monitor before releasing the lease.
                try:
                    adapter.close()
                    cleanup = "PASS"
                except Exception:
                    cleanup = "FAIL"
                    code, reason = RECOVERY if owned_markers else FAILED, "cleanup failed"
                if code == OK:
                    # Persist terminal success before clearing intent markers.
                    write_new(attempt / "complete.json", {"schema": SCHEMA, "version": VERSION,
                                                           "mode": "MOCK", "physical_acceptance": "NOT_RUN",
                                                           "owner_acceptance": "NOT_RUN", "source": project["source"],
                                                           "build_version": project["build_version"],
                                                           "manifest_sha256": digest(manifest), "exit_code": OK,
                                                           "stages": rows, "cleanup": cleanup})
                    for path in owned_markers:
                        path.unlink()
    except Busy:
        code, reason = CONTENTION, "exclusive lease occupied"
    except (Exception, KeyboardInterrupt) as exc:
        code, reason = RECOVERY if owned_markers else FAILED, type(exc).__name__
    for stage in STAGES[len(rows):]:
        row = {"stage": stage, "outcome": "NOT_RUN", "evidence": "NOT_RUN", "reason": reason}
        rows.append(row)
        write_new(attempt / (stage + ".json"), row)
    result = {"schema": SCHEMA, "version": VERSION, "mode": "MOCK",
              "physical_acceptance": "NOT_RUN", "owner_acceptance": "NOT_RUN",
              "source": project["source"], "build_version": project["build_version"],
              "esptool_plan_version": ESPTOOL, "manifest_sha256": digest(manifest),
              "exit_code": code, "reason": reason, "cleanup": cleanup,
              "recovery_required": code == RECOVERY, "stages": rows}
    write_new(attempt / "receipt.json", result)
    return attempt, result

def fixture(directory):
    """Generate clearly synthetic images, bindings and project approval."""
    directory = Path(directory)
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    images = []
    for name, offset in (("boot.bin", 0), ("partitions.bin", 0x8000), ("application.bin", 0x10000)):
        data = ("MOCK NOT FIRMWARE " + name).encode()
        with (directory / name).open("xb") as f:
            f.write(data)
        images.append({"name": name, "offset": offset, "size": len(data),
                       "sha256": hashlib.sha256(data).hexdigest()})
    def ident(topology, pid, serial, device_key):
        return {"topology": topology, "vid": 0x303a, "pid": pid,
                "serial": serial, "device_key": device_key}
    project = {"name": "synthetic-c3", "adapter": "esp-idf", "build_version": "MOCK-idf-5.4.2",
               "source": "a"*40, "chip": "esp32c3", "images": images, "witness": "MOCK: diagnostic response v1"}
    t = {"model": "MOCK SuperMini", "revision": "synthetic-v1", "commissioned": True,
         "owner_reviewed": True, "supervisor": {"identity": ident("mock-hub/1", 1, "mock-supervisor", "mock-sup"),
         "build": "b"*64, "profile": "mock-c3-driver-v1", "channel": 1, "gpio_control": True},
         "app": ident("mock-hub/2", 2, None, "mock-target"),
         "rom": ident("mock-hub/2", 3, None, "mock-target"), "flash_size": 4194304,
         "operations": list(STAGES), "projects": [project]}
    r = {"schema": SCHEMA, "mode": "MOCK", "targets": {"mock-c3": t}}
    m = {"schema": SCHEMA, "mode": "MOCK", "target": "mock-c3", "project": copy.deepcopy(project),
         "operations": list(STAGES), "deadline_s": 300, "esptool": ESPTOOL}
    return r, m

def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="action", required=True)
    sub.add_parser("doctor")
    sub.add_parser("demo")
    sub.add_parser("live", help="always refuses; physical capability not implemented")
    for action in ("plan", "run"):
        s = sub.add_parser(action)
        s.add_argument("--registry", required=True, type=Path)
        s.add_argument("--manifest", required=True, type=Path)
        s.add_argument("--artifacts", required=True, type=Path)
    args = p.parse_args(argv)
    root = private_root()
    try:
        require(not root.resolve().is_relative_to(Path(__file__).resolve().parents[2]),
                "private root must be outside checkout")
        if args.action == "doctor":
            print(json.dumps({"schema": SCHEMA, "version": VERSION, "mode": "MOCK",
                              "live": "HUMAN_REQUIRED", "physical_acceptance": "NOT_RUN",
                              "esptool_plan_version": ESPTOOL}))
            return OK
        if args.action == "live":
            raise Refused("HUMAN_REQUIRED: qualified live adapter and physical authorization absent")
        if args.action == "demo":
            # Unique synthetic fixture; use same canonical mock leases as normal run.
            d = root / "fixtures" / uuid.uuid4().hex
            registry, manifest = fixture(d)
            write_new(d / "registry.json", registry)
            write_new(d / "manifest.json", manifest)
            artifacts = d
        else:
            for path in (args.registry, args.manifest, args.artifacts):
                require(path.resolve().is_relative_to(root.resolve()), "use private root for inputs")
            registry, manifest = load(args.registry), load(args.manifest)
            artifacts = args.artifacts
        if args.action == "plan":
            print(json.dumps(plan(registry, manifest, artifacts), indent=2))
            return OK
        attempt, result = execute(registry, manifest, artifacts, root)
        print(json.dumps({"schema": SCHEMA, "mode": "MOCK", "exit_code": result["exit_code"],
                          "attempt": str(attempt), "physical_acceptance": "NOT_RUN",
                          "stages": [{"stage": s["stage"], "outcome": s["outcome"], "evidence": s["evidence"]}
                                     for s in result["stages"]]}, indent=2))
        return result["exit_code"]
    except (Refused, ValueError, OSError) as exc:
        print(json.dumps({"schema": SCHEMA, "mode": "MOCK", "exit_code": REFUSED,
                          "physical_acceptance": "NOT_RUN", "error": type(exc).__name__,
                          "reason": str(exc) if isinstance(exc, Refused) else "invalid input or filesystem"}),
              file=sys.stderr)
        return REFUSED

if __name__ == "__main__":
    raise SystemExit(main())
