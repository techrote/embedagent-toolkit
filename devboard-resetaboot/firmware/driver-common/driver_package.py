"""Stage verified C3 driver build into a fresh directory; never access serial."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shlex
import shutil
import struct
import subprocess

PROFILES = {
    "c3-supermini-driver-fixture": "resetaboot_driver_fixture",
    "c3-supermini-driver-fixture-disabled": "resetaboot_driver_fixture",
    "c3-supermini-supervisor-disabled": "resetaboot_supervisor",
}
HEX40 = re.compile(r"[0-9a-f]{40}")
HEX64 = re.compile(r"[0-9a-f]{64}")
METADATA = ("flash_args", "flasher_args.json", "idf-version.txt", "esptool-version.txt", "compiler-version.txt")


def need(condition, message):
    if not condition:
        raise ValueError(message)


def digest(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def expected_files(image):
    return {image+".bin", "bootloader/bootloader.bin", "partition_table/partition-table.bin"}


def inspect(folder, image, profile):
    need(PROFILES.get(profile) == image, "wrong image/profile combination")
    meta = json.loads((folder / "flasher_args.json").read_text())
    mapping = meta["flash_files"]
    need(isinstance(mapping, dict) and len(mapping) == 3 and set(mapping.values()) == expected_files(image),
         "invalid flash file set")
    need(meta["extra_esptool_args"]["chip"] == "esp32c3", "wrong chip")
    settings = meta["flash_settings"]
    need(settings["flash_size"].upper() == "4MB", "wrong flash size")
    options = meta["write_flash_args"]
    need(len(options) == 6 and dict(zip(options[::2], options[1::2])) ==
         {"--flash_mode": settings["flash_mode"], "--flash_freq": settings["flash_freq"],
          "--flash_size": settings["flash_size"]}, "wrong generated settings")
    actual = shlex.split((folder / "flash_args").read_text())
    need(len(actual) == 12 and dict(zip(actual[:6:2], actual[1:6:2])) ==
         dict(zip(options[::2], options[1::2])) and dict(zip(actual[6::2], actual[7::2])) == mapping,
         "flash_args mismatch")
    ranges = []
    for offset, name in mapping.items():
        need(re.fullmatch(r"0x[0-9a-fA-F]+", offset), "bad offset")
        pos = int(offset, 16)
        size = (folder / name).stat().st_size
        need(size > 0 and pos % 4096 == 0 and pos + size <= 4 * 1024 * 1024, "bad extent")
        ranges.append((pos, pos + size))
    ranges.sort()
    need(all(a[1] <= b[0] for a, b in zip(ranges, ranges[1:])), "overlapping extents")
    app = (folder / (image+".bin")).read_bytes()
    elf = digest(folder / (image+".elf"))
    need(len(app) >= 208 and app[0] == 0xE9 and
         struct.unpack_from("<I", app, 32)[0] == 0xABCD5432, "missing ESP app descriptor")
    need(app[176:208].hex() == elf, "embedded ELF identity mismatch")
    need(b"v5.4.2" in app[144:176], "embedded IDF version mismatch")
    # Full NUL-delimited profile, not prefix matching disabled versus enabled.
    need(profile.encode()+b"\0" in app, "expected profile string absent")
    for other in PROFILES:
        if other != profile:
            need(other.encode()+b"\0" not in app, "unexpected other profile string")
    need("v5.4.2" in (folder/"idf-version.txt").read_text(), "wrong IDF")
    need("4.9.0" in (folder/"esptool-version.txt").read_text(), "wrong esptool")
    need(bool((folder/"compiler-version.txt").read_text().strip()), "missing compiler")
    return elf


def paths(folder):
    return sorted(p.relative_to(folder).as_posix() for p in folder.rglob("*") if p.is_file())


def stage(build, out, image, profile, source, event_sha):
    need(HEX40.fullmatch(source) and HEX40.fullmatch(event_sha), "invalid commit identity")
    sha = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    tree = subprocess.check_output(["git", "rev-parse", "HEAD^{tree}"], text=True).strip()
    need(sha == source and HEX40.fullmatch(tree), "checkout mismatch")
    out.mkdir(parents=True, exist_ok=False)
    for name in sorted(expected_files(image) | {image+".elf"} | set(METADATA)):
        dest = out / name
        dest.parent.mkdir(exist_ok=True, parents=True)
        shutil.copyfile(build / name, dest)
    elf = inspect(out, image, profile)
    shutil.copyfile(__file__, out/"driver_package.py")
    probe = Path(__file__).resolve().parent.parent / "driver-fixture" / "probe.py"
    shutil.copyfile(probe, out/"probe.py")
    (out/"qualification-source.txt").write_text(
        f"source={source}\nsource_tree={tree}\nworkflow_event_sha={event_sha}\nprofile={profile}\n"
        f"image={image}.bin\nelf_sha256={elf}\nesp-idf=v5.4.2\nevidence=BUILD_ONLY\n"
        "physical=NOT_RUN/HUMAN_REQUIRED\ntarget_authorized=false\n", encoding="utf-8")
    (out/"SHA256SUMS").write_text("".join(digest(out/name)+"  "+name+"\n" for name in paths(out)),
                                encoding="utf-8")


def verify(folder, profile, source):
    image = PROFILES[profile]
    expected = expected_files(image) | {image+".elf", "driver_package.py", "probe.py",
        "qualification-source.txt", "SHA256SUMS"} | set(METADATA)
    need(set(paths(folder)) == expected, "unexpected package files")
    records = {}
    for line in (folder/"SHA256SUMS").read_text().splitlines():
        hashed, sep, name = line.partition("  ")
        need(sep and HEX64.fullmatch(hashed) and name in expected-{"SHA256SUMS"}
             and name not in records, "invalid hash entry")
        need(digest(folder/name) == hashed, "checksum mismatch: "+name)
        records[name] = hashed
    need(set(records) == expected-{"SHA256SUMS"}, "missing checksum")
    identity = dict(line.split("=", 1) for line in (folder/"qualification-source.txt").read_text().splitlines())
    need(HEX40.fullmatch(source) and identity["source"] == source and
         HEX40.fullmatch(identity["source_tree"]) and HEX40.fullmatch(identity["workflow_event_sha"]),
         "source mismatch")
    need(identity["profile"] == profile and identity["image"] == image+".bin" and
         identity["evidence"] == "BUILD_ONLY" and identity["physical"] == "NOT_RUN/HUMAN_REQUIRED"
         and identity["target_authorized"] == "false", "manifest mismatch")
    need(identity["elf_sha256"] == inspect(folder, image, profile), "ELF manifest mismatch")
    print(f"VERIFIED BUILD_ONLY {source} {profile} {identity['elf_sha256']}")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="command", required=True)
    s = sub.add_parser("stage")
    s.add_argument("build", type=Path)
    s.add_argument("out", type=Path)
    s.add_argument("image")
    s.add_argument("profile", choices=PROFILES)
    s.add_argument("source")
    s.add_argument("event_sha")
    v = sub.add_parser("verify")
    v.add_argument("folder", type=Path)
    v.add_argument("profile", choices=PROFILES)
    v.add_argument("source")
    a = p.parse_args()
    if a.command == "stage":
        stage(a.build, a.out, a.image, a.profile, a.source, a.event_sha)
    else:
        verify(a.folder, a.profile, a.source)


if __name__ == "__main__":
    main()
