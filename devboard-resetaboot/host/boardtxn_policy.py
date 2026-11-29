"""Strict local policy and planning for the mock-only transaction interface."""
import hashlib
import json
import re
from pathlib import Path

SCHEMA = 1
ESPTOOL = "4.9.0"
STAGES = ("identify-supervisor", "identify-app", "build", "close-monitor",
          "boot", "identify-rom", "flash", "verify", "reset",
          "identify-application", "monitor", "diagnose")
MUTATIONS = frozenset(("boot", "flash", "reset"))
DEADLINES = dict(zip(STAGES, (3, 5, 180, 3, 3, 15, 120, 120, 3, 20, 15, 5)))
ADAPTERS = {"esp-idf": ("idf.py", "build"), "platformio": ("pio", "run")}
HEX = re.compile(r"[0-9a-f]{64}")
SHA = re.compile(r"[0-9a-f]{40}")
ALIAS = re.compile(r"[a-z][a-z0-9-]{0,47}")
NAME = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9_.-]{0,95}\.bin")
PORT = re.compile(r"(?:COM[1-9][0-9]{0,3}|/dev/tty(?:ACM|USB)[0-9]{1,4})")

class Refused(ValueError):
    pass

def require(ok, reason):
    if not ok:
        raise Refused(reason)

def fields(obj, keys):
    require(type(obj) is dict and set(obj) == set(keys.split()), "invalid object fields")

def matches(pattern, value):
    return type(value) is str and pattern.fullmatch(value) is not None

def integer(value, lo, hi):
    return type(value) is int and lo <= value <= hi

def label(value):
    return type(value) is str and 0 < len(value) <= 256 and value.isprintable() and value.strip() == value

def unique(pairs):
    obj = {}
    for k, v in pairs:
        require(k not in obj, "duplicate JSON key")
        obj[k] = v
    return obj

def reject_constant(_):
    raise Refused("non-finite JSON constant")

def load(path):
    with Path(path).open("rb") as f:
        raw = f.read(1024 * 1024 + 1)
    require(len(raw) <= 1024 * 1024, "JSON too large")
    return json.loads(raw, object_pairs_hook=unique, parse_constant=reject_constant)

def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()

def digest(obj):
    return hashlib.sha256(canonical(obj)).hexdigest()

def identity(i):
    fields(i, "topology vid pid serial device_key")
    require(label(i["topology"]) and label(i["device_key"]), "topology and positive device witness required")
    require(integer(i["vid"], 1, 65535) and integer(i["pid"], 1, 65535), "invalid USB IDs")
    require(i["serial"] is None or label(i["serial"]), "invalid serial")
    # A serial-free clone is bound by reviewed topology AND independent device_key.
    return i

def image_tuple(images, flash_size):
    require(type(images) is list and 1 <= len(images) <= 16, "invalid image inventory")
    end = -1
    names = set()
    for i in images:
        fields(i, "name offset size sha256")
        require(matches(NAME, i["name"]) and i["name"].casefold() not in names,
                "unsafe or duplicate image basename")
        names.add(i["name"].casefold())
        require(matches(HEX, i["sha256"]), "invalid image hash")
        require(integer(i["offset"], 0, flash_size-1) and i["offset"] % 4096 == 0,
                "invalid generated offset")
        require(integer(i["size"], 1, flash_size) and i["offset"] >= end,
                "invalid size or overlapping erase sectors")
        end = i["offset"] + ((i["size"] + 4095) // 4096) * 4096
        require(end <= flash_size, "image exceeds flash")
    return images

def project(p, flash_size):
    fields(p, "name adapter build_version source chip images witness")
    require(matches(ALIAS, p["name"]) and type(p["adapter"]) is str and p["adapter"] in ADAPTERS,
            "unapproved build adapter")
    require(label(p["build_version"]) and matches(SHA, p["source"]), "missing build provenance")
    require(p["chip"] == "esp32c3", "only C3 mock profile currently supported")
    require(label(p["witness"]), "missing application-specific witness")
    image_tuple(p["images"], flash_size)

def validate_registry(r):
    fields(r, "schema mode targets")
    require(type(r["schema"]) is int and r["schema"] == SCHEMA and r["mode"] == "MOCK",
            "only explicitly synthetic registry supported; live commissioning NOT_RUN")
    require(type(r["targets"]) is dict and 1 <= len(r["targets"]) <= 8, "invalid target registry")
    used = set()
    for alias, t in r["targets"].items():
        require(matches(ALIAS, alias), "invalid logical alias")
        fields(t, "model revision commissioned owner_reviewed supervisor app rom flash_size operations projects")
        require(label(t["model"]) and label(t["revision"]), "exact model/revision required")
        require(t["commissioned"] is True and t["owner_reviewed"] is True,
                "synthetic commissioning and topology review required")
        s = t["supervisor"]
        fields(s, "identity build profile channel gpio_control")
        identity(s["identity"])
        require(matches(HEX, s["build"]) and s["profile"] == "mock-c3-driver-v1"
                and integer(s["channel"], 1, 8) and s["gpio_control"] is True,
                "disabled or unqualified mock supervisor capability")
        app, rom = identity(t["app"]), identity(t["rom"])
        sup = s["identity"]
        require(app["topology"].casefold() == rom["topology"].casefold()
                and app["device_key"] == rom["device_key"], "unreviewed ROM/application binding")
        require(sup["topology"].casefold() != app["topology"].casefold()
                and sup["device_key"].casefold() != app["device_key"].casefold()
                and (sup["serial"] is None or all(x["serial"] is None or sup["serial"].casefold() != x["serial"].casefold() for x in (app, rom))),
                "supervisor cannot be its own target")
        keys = {("topology", app["topology"].casefold()), ("device", app["device_key"].casefold())}
        keys |= {("serial", x["serial"].casefold()) for x in (app, rom) if x["serial"] is not None}
        # Initial single-supervisor/single-target ownership: refuse conflicting aliases
        # even if channel numbers differ. Broader multiplexing requires review.
        keys |= {("topology", sup["topology"].casefold()), ("device", sup["device_key"].casefold())}
        if sup["serial"] is not None:
            keys.add(("serial", sup["serial"].casefold()))
        require(not used.intersection(keys), "ambiguous or reused device binding")
        used.update(keys)
        require(type(t["flash_size"]) is int and t["flash_size"] == 4 * 1024 * 1024, "unsupported mock flash profile")
        require(type(t["operations"]) is list and t["operations"] == list(STAGES),
                "explicit operation authorization required")
        require(type(t["projects"]) is list and 1 <= len(t["projects"]) <= 16, "no approved projects")
        names = set()
        for p in t["projects"]:
            project(p, t["flash_size"])
            require(p["name"] not in names, "duplicate project")
            names.add(p["name"])
    return r

def validate_manifest(registry, m):
    validate_registry(registry)
    fields(m, "schema mode target project operations deadline_s esptool")
    require(type(m["schema"]) is int and m["schema"] == SCHEMA and m["mode"] == "MOCK",
            "live execution is unavailable")
    require(matches(ALIAS, m["target"]) and m["target"] in registry["targets"], "unknown target")
    t = registry["targets"][m["target"]]
    project(m["project"], t["flash_size"])
    require(any(m["project"] == p for p in t["projects"]), "source/build/image/offset not exactly approved")
    require(m["operations"] == t["operations"] and m["esptool"] == ESPTOOL, "operation or tool mismatch")
    require(integer(m["deadline_s"], 1, 600), "invalid transaction deadline")
    return t

def verify_files(p, directory):
    root = Path(directory).resolve(strict=True)
    for i in p["images"]:
        path = root / i["name"]
        require(path.is_file() and not path.is_symlink() and path.resolve().parent == root,
                "missing or unsafe image file")
        with path.open("rb") as f:
            data = f.read(i["size"] + 1)
        require(len(data) == i["size"] and hashlib.sha256(data).hexdigest() == i["sha256"],
                "image digest or size mismatch")

def flash_plan(m, port):
    """Candidate esptool v4 argv, not executable by this module."""
    require(matches(PORT, port), "port must be independently verified")
    p = m["project"]
    prefix = ["python", "-m", "esptool", "--chip", p["chip"], "--port", port,
              "--before", "no_reset", "--after", "no_reset", "--connect-attempts", "1"]
    pairs = [v for i in p["images"] for v in (hex(i["offset"]), i["name"])]
    return {"version": ESPTOOL, "mode": "PLAN_ONLY",
            "rom": prefix + ["--no-stub", "read_mac"],
            "flash_metadata": prefix + ["--no-stub", "flash_id"],
            "write": prefix + ["write_flash", "--flash_mode", "keep", "--flash_size", "keep",
                               "--flash_freq", "keep"] + pairs,
            "verify": prefix + ["verify_flash"] + pairs}

def plan(registry, manifest, artifacts):
    validate_manifest(registry, manifest)
    verify_files(manifest["project"], artifacts)
    return {"schema": SCHEMA, "mode": "MOCK", "physical_acceptance": "NOT_RUN",
            "manifest_sha256": digest(manifest), "registry_sha256": digest(registry),
            "project": manifest["project"], "stages": list(STAGES),
            "deadlines_s": DEADLINES, "deadline_s": manifest["deadline_s"],
            "build_argv": list(ADAPTERS[manifest["project"]["adapter"]]),
            "flash_plan": flash_plan(manifest, "COM999")}
