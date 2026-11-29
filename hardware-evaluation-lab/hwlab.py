"""HWLAB v1: typed, mock-first campaigns and independently replayable receipts."""
from __future__ import annotations
import argparse
import array
import datetime as dt
import hashlib
import json
import math
import os
from pathlib import Path, PurePosixPath
import re
import sys
import time
import uuid
import wave
import zipfile

VERSION = "0.1.0"
MAX_JSON = 2 * 1024 * 1024
ACTIONS = {"inventory", "artifact", "manual", "command", "capture", "endurance"}
OUTCOMES = {"PASS", "FAIL", "NOT_RUN", "BLOCKED", "SKIP"}
EVIDENCE = {"MOCK", "HOST_ARTIFACT", "HOST_INVENTORY", "COMMAND_ACK",
            "APPLICATION_WITNESS", "AUDIO_CAPTURE", "HUMAN_REQUIRED", "NOT_RUN"}
HEX = re.compile(r"[a-f0-9]{64}")
GIT = re.compile(r"[a-f0-9]{40}")
ID = re.compile(r"[a-z][a-z0-9-]{0,63}")
COMMAND = re.compile(r"(?:STATUS|HELP|CANCEL|SAY [ -~]+|PHON [ A-Z0-2]+|(?:RATE|PITCH|STRESS|VOICE) -?[0-9]+|INVALID)")

class Refused(ValueError):
    pass

def require(condition, message):
    if not condition:
        raise Refused(message)

def unique_object(pairs):
    obj = {}
    for k, v in pairs:
        require(k not in obj, "duplicate JSON key")
        obj[k] = v
    return obj

def json_value(data):
    require(len(data) <= MAX_JSON, "oversized JSON")
    return json.loads(data, object_pairs_hook=unique_object,
                      parse_constant=lambda x: (_ for _ in ()).throw(Refused("nonfinite JSON")))

def read_json(path):
    with Path(path).open("rb") as f:
        return json_value(f.read(MAX_JSON + 1))

def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True,
                      allow_nan=False).encode("ascii")

def digest(obj):
    return hashlib.sha256(canonical(obj)).hexdigest()

def sha_file(path):
    with Path(path).open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()

def sha_bytes(data):
    return hashlib.sha256(data).hexdigest()

def dump(path, obj):
    # Attempt directories are new; never overwrite a prior record.
    with Path(path).open("x", encoding="utf-8", newline="\n") as f:
        json.dump(obj, f, indent=2, sort_keys=True, allow_nan=False)
        f.write("\n")

def fields(obj, required, optional=()):
    require(isinstance(obj, dict), "expected object")
    require(set(required) <= obj.keys() and obj.keys() <= set(required) | set(optional),
            "missing or unknown fields")

def integer(v, low, high):
    return type(v) is int and low <= v <= high

def pattern(p, v):
    return isinstance(v, str) and p.fullmatch(v) is not None

def text(v, limit=512):
    return isinstance(v, str) and 0 < len(v) <= limit and all(32 <= ord(c) < 127 for c in v)

def valid_command(s):
    return text(s, 383) and pattern(COMMAND, s)

def valid_controls(c):
    bounds = {"RATE": (50, 200), "PITCH": (-1200, 1200), "STRESS": (50, 200), "VOICE": (0, 3)}
    require(isinstance(c, dict) and c.keys() <= bounds.keys(), "invalid controls")
    for k, v in c.items():
        require(integer(v, *bounds[k]), "control outside allowed range")

def validate(c):
    fields(c, ("schema", "id", "source", "artifact", "device", "steps"))
    require(type(c["schema"]) is int and c["schema"] == 1 and pattern(ID, c["id"]), "invalid campaign")
    s = c["source"]
    fields(s, ("repo", "sha", "run", "idf_commit"))
    require(s["repo"] == "techrote/USBaudio-ESP32S3" and pattern(GIT, s["sha"]) and
            pattern(GIT, s["idf_commit"]) and integer(s["run"], 1, 10**15), "invalid source")
    a = c["artifact"]
    fields(a, ("id", "sha256", "specimen", "app_sha256", "app_bytes"))
    require(integer(a["id"], 1, 10**15) and pattern(HEX, a["sha256"]) and
            pattern(HEX, a["app_sha256"]) and integer(a["app_bytes"], 1, 4*1024*1024), "invalid artifact")
    d = c["device"]
    fields(d, ("engine", "vid", "pid", "sample_rate", "channels", "sample_width"))
    pairs = {"MICROVOX": ("80B1", "TTS-01-microvox"), "LPC-SPEAK": ("80B2", "TTS-02-lpc-speak")}
    require(d["engine"] in pairs and (d["pid"], a["specimen"]) == pairs[d["engine"]] and
            d["vid"] == "303A" and (d["sample_rate"], d["channels"], d["sample_width"]) == (48000, 2, 2),
            "unsupported pilot profile")
    steps = c["steps"]
    require(isinstance(steps, list) and 3 <= len(steps) <= 200, "invalid step count")
    seen = set()
    for step in steps:
        fields(step, ("id", "action"), ("command", "expect", "seconds", "controls", "reason", "cancel_after"))
        k, action = step["id"], step["action"]
        require(pattern(ID, k) and k not in seen and action in ACTIONS, "invalid/duplicate step")
        seen.add(k)
        allowed = {"id", "action"}
        if action == "manual":
            allowed.add("reason")
            require(text(step.get("reason"), 400), "manual step needs reason")
        if action == "command":
            allowed |= {"command", "expect"}
            require(valid_command(step.get("command")) and step.get("expect") in ("OK", "ERR"), "invalid command")
        if action in ("capture", "endurance"):
            allowed |= {"command", "seconds", "controls", "cancel_after"}
            require(valid_command(step.get("command")) and step["command"].startswith(("SAY ", "PHON ")),
                    "capture requires speech command")
            require(integer(step.get("seconds"), 8, 1800), "capture duration outside bounds")
            valid_controls(step.get("controls", {}))
            if "cancel_after" in step:
                require(action == "capture" and integer(step["cancel_after"], 1, step["seconds"]-5),
                        "invalid cancel interval")
            if action == "endurance":
                require(step["seconds"] == 1800 and "cancel_after" not in step, "endurance must be 30 minutes")
        require(step.keys() <= allowed, "fields not valid for action")
    require([s["action"] for s in steps[:3]] == ["artifact", "inventory", "manual"],
            "artifact, inventory, owner installation gate must precede commands")
    require(sum(s["action"] == "artifact" for s in steps) == 1 and
            sum(s["action"] == "inventory" for s in steps) == 1, "duplicate preflight")
    return c

def safe_name(name):
    require(isinstance(name, str) and name and "\\" not in name and ":" not in name and
            not name.startswith("/") and not any(p in ("", ".", "..") for p in name.split("/")),
            "unsafe relative name")
    return name

def verify_artifact(c, filename):
    filename = Path(filename)
    require(filename.is_file() and filename.stat().st_size <= 64*1024*1024, "missing/oversized artifact")
    require(sha_file(filename) == c["artifact"]["sha256"], "archive hash mismatch")
    with zipfile.ZipFile(filename) as z:
        entries = {}
        total = 0
        folded = set()
        for i in z.infolist():
            n = safe_name(i.filename.rstrip("/"))
            require(n.casefold() not in folded, "duplicate archive path")
            folded.add(n.casefold())
            require((i.external_attr >> 16) & 0o170000 != 0o120000, "archive symlink")
            total += i.file_size
            require(total <= 64*1024*1024, "expanded archive too large")
            if not i.is_dir():
                entries[n] = i
        leaf = c["artifact"]["specimen"] + "-target-receipt.json"
        matches = [n for n in entries if PurePosixPath(n).name == leaf]
        require(len(matches) == 1, "target receipt missing/ambiguous")
        receipt_name = matches[0]
        parent = PurePosixPath(receipt_name).parent
        def member(rel):
            p = (parent / safe_name(rel)).as_posix()
            require(p in entries, "missing artifact member")
            return z.read(entries[p])
        r = json_value(z.read(entries[receipt_name]))
        require(r.get("schema") == 2 and r.get("source_sha") == c["source"]["sha"] and
                r.get("specimen") == c["artifact"]["specimen"] and r.get("target") == "esp32s3" and
                r.get("no_psram") is True, "target receipt identity mismatch")
        require(member("idf-commit.txt").decode("ascii").strip() == c["source"]["idf_commit"],
                "ESP-IDF commit mismatch")
        require(member("source.txt").decode("ascii").strip() == c["source"]["sha"], "source receipt mismatch")
        require(r.get("flash_settings") == {"flash_mode":"dio","flash_size":"4MB","flash_freq":"80m"} and
                r.get("write_flash_args") == ["--flash_mode","dio","--flash_size","4MB","--flash_freq","80m"],
                "flash settings mismatch")
        flash = r.get("flash_tuple")
        require(isinstance(flash, list) and len(flash) == 3, "unexpected flash tuple")
        observed = []
        for entry in flash:
            offset = int(entry["offset"], 0)
            require(offset in (0, 0x8000, 0x10000), "unapproved offset")
            path = safe_name(entry["artifact_path"])
            require(path.startswith("flash/"), "not a flash image")
            data = member(path)
            require(len(data) == entry["bytes"] and sha_bytes(data) == entry["sha256"], "flash image mismatch")
            observed.append((offset, len(data), entry["sha256"]))
        observed.sort()
        require([v[0] for v in observed] == [0, 0x8000, 0x10000], "duplicate/missing offset")
        require(observed[-1][1:] == (c["artifact"]["app_bytes"], c["artifact"]["app_sha256"]),
                "application identity mismatch")
        require(observed[0][1] <= 0x8000 and observed[1][1] <= 0x8000 and
                0x10000 + observed[2][1] <= 4*1024*1024, "flash range overlap")
        return {"archive_sha256": c["artifact"]["sha256"], "source_sha": r["source_sha"],
                "flash_tuple": observed, "flash_settings": r.get("flash_settings"),
                "write_flash_args": r.get("write_flash_args")}

def pcm_metrics(path, threshold=32):
    with wave.open(str(path), "rb") as w:
        require((w.getframerate(), w.getnchannels(), w.getsampwidth()) == (48000, 2, 2),
                "not 48 kHz stereo PCM16")
        count = w.getnframes()
        require(0 < count <= 48000*1805, "invalid capture length")
        peak = energy = active = clipped = frames = 0
        first = last = None
        while frames < count:
            raw = w.readframes(min(4096, count-frames))
            require(raw and len(raw) % 4 == 0, "truncated PCM")
            samples = array.array("h")
            samples.frombytes(raw)
            if sys.byteorder != "little":
                samples.byteswap()
            for i in range(0, len(samples), 2):
                a, b = samples[i:i+2]
                p = max(abs(a), abs(b))
                peak = max(peak, p)
                energy += a*a+b*b
                clipped += int(abs(a) >= 32767)+int(abs(b) >= 32767)
                if p > threshold:
                    active += 1
                    if first is None:
                        first = frames
                    last = frames
                frames += 1
        require(frames == count, "frame count mismatch")
    return {"frames": frames, "rate": 48000, "channels": 2, "width": 2,
            "peak": peak, "rms": math.sqrt(energy/(frames*2)), "clip_samples": clipped,
            "active_frames": active, "first_active_frame": first, "last_active_frame": last,
            "silence_threshold_counts": threshold, "sha256": sha_file(path),
            "continuity": "NOT_RUN: PCM content cannot establish transport continuity"}

def synthetic_wav(path, silent=False):
    samples = array.array("h")
    for i in range(4800):
        v = 0 if silent or not 480 <= i < 4320 else (1000 if i%32 < 16 else -1000)
        samples.extend([v, v])
    if sys.byteorder != "little":
        samples.byteswap()
    with wave.open(str(path), "wb") as f:
        f.setparams((2, 2, 48000, 0, "NONE", "not compressed"))
        f.writeframes(samples.tobytes())

class Mock:
    mode = "mock"
    def __init__(self, fault=None):
        self.fault = fault
    def execute(self, step, root, c):
        action = step["action"]
        if self.fault == step["id"]:
            raise Refused("injected step failure")
        if action in ("capture", "endurance"):
            p = root / (step["id"] + ".wav")
            synthetic_wav(p)
            return "PASS", "MOCK", {"media": p.name, "metrics": pcm_metrics(p),
                                    "simulated_seconds": step["seconds"]}
        return "PASS", "MOCK", {"simulated_action": action}
    def close(self):
        pass

def utcnow():
    return dt.datetime.now(dt.timezone.utc)

def validate_binding(c, b):
    fields(b, ("schema", "campaign_sha256", "device_alias", "expires_utc", "authorized_actions",
               "owner_confirmation", "port", "serial_pnp_id", "usb_pnp_id", "audio_pnp_id",
               "endpoint_id", "artifact_zip", "recorder_dir", "recorder_manifest",
               "installation_attestation"))
    require(type(b["schema"]) is int and b["schema"] == 1 and b["campaign_sha256"] == digest(c),
            "binding not authorized for exact campaign")
    require(pattern(ID, b["device_alias"]) and b["owner_confirmation"] == "AUTHORIZED_LOCAL_TTS_EVALUATION",
            "missing owner confirmation")
    try:
        expiry = dt.datetime.fromisoformat(b["expires_utc"].replace("Z", "+00:00"))
        require(expiry.tzinfo is not None and utcnow() < expiry <= utcnow()+dt.timedelta(days=1),
                "authorization expired or exceeds 24 hours")
    except (TypeError, ValueError, AttributeError) as e:
        raise Refused("invalid authorization expiry") from e
    require(isinstance(b["authorized_actions"], list) and
            set(b["authorized_actions"]) == {"open-cdc", "send-tts", "capture-uac"},
            "authorization must explicitly cover only permitted live actions")
    require(pattern(re.compile(r"COM[1-9][0-9]{0,3}", re.I), b["port"]), "invalid explicit COM port")
    for key in ("serial_pnp_id", "usb_pnp_id", "audio_pnp_id", "endpoint_id", "artifact_zip", "recorder_dir"):
        require(text(b[key], 2048), "invalid private binding value")
    require(b["audio_pnp_id"].casefold() == ("SWD\\MMDEVAPI\\"+b["endpoint_id"]).casefold(),
            "audio PnP and MMDevice ID mismatch")
    att = b["installation_attestation"]
    fields(att, ("source_sha", "app_sha256", "recovery_plan", "owner_verified"))
    require(att["owner_verified"] is True and att["source_sha"] == c["source"]["sha"] and
            att["app_sha256"] == c["artifact"]["app_sha256"] and text(att["recovery_plan"], 2000),
            "owner installation/recovery attestation missing")
    manifest = b["recorder_manifest"]
    require(isinstance(manifest, dict) and 1 <= len(manifest) <= 1000 and
            "UsbAudioCapture.exe" in manifest, "recorder manifest missing")
    for p, h in manifest.items():
        safe_name(p)
        require(pattern(HEX, h), "invalid recorder hash")
    return b

class Lease:
    # Use per-machine private root; stale locks are intentionally NOT stolen.
    def __init__(self, directory, identity):
        self.directory = Path(directory)
        self.path = self.directory / (sha_bytes(identity.casefold().encode()) + ".lock")
        self.held = False
    def __enter__(self):
        self.directory.mkdir(parents=True, exist_ok=True)
        try:
            self.path.mkdir()
        except FileExistsError as e:
            raise Refused("target lease occupied; inspect stale lock manually") from e
        self.held = True
        return self
    def __exit__(self, *args):
        if self.held:
            self.path.rmdir()
            self.held = False

def new_attempt(parent):
    parent = Path(parent).resolve()
    parent.mkdir(parents=True, exist_ok=True)
    root = parent / ("attempt-" + uuid.uuid4().hex)
    root.mkdir(mode=0o700)
    return root

def run(c, adapter, parent):
    validate(c)
    require(adapter.mode in ("mock", "live"), "invalid adapter")
    root = new_attempt(parent)
    dump(root/"campaign.json", c)
    rows = []
    failed = False
    cleanup = "PASS"
    try:
        for s in c["steps"]:
            begin = time.monotonic_ns()
            if failed:
                status, evidence, data = "BLOCKED", "NOT_RUN", {"reason": "prior failure"}
            else:
                try:
                    status, evidence, data = adapter.execute(s, root, c)
                    require(status in OUTCOMES and evidence in EVIDENCE, "invalid adapter receipt")
                    require(adapter.mode != "mock" or evidence == "MOCK", "mock evidence escalation")
                    require(adapter.mode != "live" or evidence != "MOCK", "live mock substitution")
                except (Exception, KeyboardInterrupt) as e:
                    status, evidence, data = "FAIL", "MOCK" if adapter.mode == "mock" else "NOT_RUN", {
                        "error": type(e).__name__, "reason": str(e)[:1000]}
                failed = status in ("FAIL", "BLOCKED")
            row = {"id": s["id"], "action": s["action"], "outcome": status, "evidence": evidence,
                   "elapsed_ns": time.monotonic_ns()-begin, "data": data}
            rows.append(row)
            dump(root/(s["id"]+".step.json"), row)
    finally:
        try:
            adapter.close()
        except Exception:
            cleanup = "FAIL"
    files = {p.name: sha_file(p) for p in sorted(root.iterdir()) if p.is_file()}
    result = {"schema": 1, "version": VERSION, "mode": adapter.mode, "campaign_sha256": digest(c),
              "steps": rows, "cleanup": cleanup, "files": files,
              "physical_acceptance": "NOT_RUN", "owner_listening": "NOT_RUN",
              "outcome": "FAIL" if failed or cleanup == "FAIL" else
                         ("PASS" if all(r["outcome"] == "PASS" for r in rows) else "INCOMPLETE")}
    dump(root/"receipt.json", result)
    return root, result

def replay(root):
    root = Path(root)
    c = validate(read_json(root/"campaign.json"))
    r = read_json(root/"receipt.json")
    require(r["schema"] == 1 and r["campaign_sha256"] == digest(c), "campaign receipt mismatch")
    require(r["mode"] in ("mock", "live") and r["physical_acceptance"] == "NOT_RUN" and
            r["owner_listening"] == "NOT_RUN" and r["cleanup"] in ("PASS", "FAIL"), "invalid acceptance claim")
    require(isinstance(r["files"], dict) and set(r["files"]) ==
            {p.name for p in root.iterdir() if p.name != "receipt.json"}, "receipt inventory mismatch")
    for name, h in r["files"].items():
        safe_name(name)
        require("/" not in name and (root/name).is_file() and not (root/name).is_symlink() and
                pattern(HEX, h) and sha_file(root/name) == h, "file integrity mismatch")
    rows = r["steps"]
    require(len(rows) == len(c["steps"]), "step count mismatch")
    blocked = False
    for s, row in zip(c["steps"], rows):
        require(row["id"] == s["id"] and row["action"] == s["action"] and
                row["outcome"] in OUTCOMES and row["evidence"] in EVIDENCE and
                integer(row["elapsed_ns"], 0, 10**18), "invalid step receipt")
        require(not blocked or row["outcome"] == "BLOCKED", "work continued after failure")
        require(row == read_json(root/(s["id"]+".step.json")), "step receipt mismatch")
        if r["mode"] == "mock":
            require(row["evidence"] in ("MOCK", "NOT_RUN") and
                    (row["outcome"] != "PASS" or row["evidence"] == "MOCK"), "mock evidence escalation")
        else:
            require(row["evidence"] != "MOCK", "live mock substitution")
        if row["outcome"] == "PASS" and s["action"] in ("capture", "endurance"):
            require("media" in row["data"], "capture PASS missing media")
        if r["mode"] == "live" and s["action"] == "manual":
            require(row["outcome"] != "PASS", "manual physical gate cannot pass automatically")
        if r["mode"] == "live" and row["outcome"] == "PASS":
            expected = {"artifact":"HOST_ARTIFACT", "inventory":"HOST_INVENTORY", "command":"APPLICATION_WITNESS",
                        "capture":"AUDIO_CAPTURE", "endurance":"AUDIO_CAPTURE"}
            require(row["evidence"] == expected.get(s["action"]), "wrong live evidence class")
            if s["action"] == "command":
                require(row["data"]["command"] == s["command"] and row["data"]["outcome"] == s["expect"],
                        "command receipt mismatch")
            if s["action"] in ("capture", "endurance"):
                require(row["data"]["recorder_receipt"] == s["id"]+".receipt.json" and
                        row["data"]["recorder_receipt"] in r["files"], "capture receipt missing")
        if "media" in row["data"]:
            name = row["data"]["media"]
            require(name == s["id"]+".wav" and name in r["files"] and
                    pcm_metrics(root/name) == row["data"]["metrics"], "PCM metrics mismatch")
        blocked |= row["outcome"] in ("FAIL", "BLOCKED")
    verdict = "FAIL" if blocked or r["cleanup"] == "FAIL" else (
        "PASS" if all(row["outcome"] == "PASS" for row in rows) else "INCOMPLETE")
    require(verdict == r["outcome"], "overall outcome mismatch")
    return r

def redact(root):
    r = replay(root)
    # Deliberately exclude all paths, free-form data, command transcripts, media and raw hashes.
    return {"schema": 1, "campaign_sha256": r["campaign_sha256"], "mode": r["mode"],
            "outcome": r["outcome"], "cleanup": r["cleanup"],
            "physical_acceptance": "NOT_RUN", "owner_listening": "NOT_RUN",
            "steps": [{k: s[k] for k in ("id", "action", "outcome", "evidence")} for s in r["steps"]]}

def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="op", required=True)
    sub.add_parser("doctor")
    sub.add_parser("inventory")
    for name in ("validate", "plan", "run", "verify-artifact"):
        q = sub.add_parser(name)
        q.add_argument("campaign", type=Path)
        if name == "verify-artifact":
            q.add_argument("archive", type=Path)
        if name == "run":
            q.add_argument("--out", type=Path, required=True)
            m = q.add_mutually_exclusive_group(required=True)
            m.add_argument("--mock", action="store_true")
            m.add_argument("--dry-run", action="store_true")
            m.add_argument("--live", action="store_true")
            q.add_argument("--binding", type=Path)
    for name in ("replay", "export"):
        q = sub.add_parser(name)
        q.add_argument("attempt", type=Path)
    args = p.parse_args()
    try:
        if args.op == "doctor":
            from importlib.util import find_spec
            value = {"version": VERSION, "python": sys.version.split()[0], "platform": sys.platform,
                     "serial_available": find_spec("serial") is not None,
                     "boardctl_actuation": "BLOCKED: Resetaboot commissioning required",
                     "hardware_accessed": False}
        elif args.op == "inventory":
            from windows_adapter import inventory
            value = inventory()
        elif args.op in ("replay", "export"):
            value = replay(args.attempt) if args.op == "replay" else redact(args.attempt)
        else:
            c = validate(read_json(args.campaign))
            if args.op in ("validate", "plan") or getattr(args, "dry_run", False):
                value = {"campaign_sha256": digest(c), "id": c["id"],
                         "steps": c["steps"] if args.op != "validate" else len(c["steps"]),
                         "hardware_accessed": False}
            elif args.op == "verify-artifact":
                value = verify_artifact(c, args.archive)
            elif args.mock:
                root, r = run(c, Mock(), args.out)
                value = {"attempt": str(root), "outcome": r["outcome"], "mode": r["mode"]}
            else:
                require(args.binding is not None, "live execution requires private binding")
                b = validate_binding(c, read_json(args.binding))
                from windows_adapter import WindowsLive
                # Use a common lock root, not the caller's attempt directory.
                require(sys.platform == "win32" and os.environ.get("LOCALAPPDATA"), "Windows only")
                with Lease(Path(os.environ["LOCALAPPDATA"])/"HWLAB"/"leases", b["usb_pnp_id"]):
                    root, r = run(c, WindowsLive(c,b), args.out)
                value = {"attempt": str(root), "outcome": r["outcome"], "mode": r["mode"]}
        print(json.dumps(value, indent=2, allow_nan=False))
        return {"FAIL": 1, "INCOMPLETE": 4}.get(value.get("outcome"), 0)
    except (OSError, ValueError, KeyError, TypeError, RuntimeError, zipfile.BadZipFile) as e:
        print("REFUSED: "+str(e), file=sys.stderr)
        return 2

if __name__ == "__main__":
    raise SystemExit(main())
