"""Stage and verify the USB-only commissioning kit. No serial access."""
import argparse
import hashlib
import json
import re
import shlex
import shutil
import struct
import subprocess
import zipfile
from pathlib import Path, PurePosixPath

PROFILE = "c3-supermini-usb-only"
APP = "resetaboot_usb_diagnostic.bin"
ELF = "resetaboot_usb_diagnostic.elf"
IMAGES = {"bootloader/bootloader.bin", "partition_table/partition-table.bin", APP}
METADATA = ("flash_args", "flasher_args.json", "idf-version.txt",
            "esptool-version.txt", "compiler-version.txt")
HEX = re.compile(r"[0-9a-f]{64}")

def require(condition, message):
    if not condition:
        raise ValueError(message)

def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()

def safe(root, name):
    p = PurePosixPath(name)
    require(not p.is_absolute() and p.as_posix() == name and
            all(part not in ("", ".", "..") and ":" not in part and "\\" not in part
                for part in p.parts), "unsafe relative path: " + name)
    target = root.joinpath(*p.parts)
    require(target.resolve().is_relative_to(root.resolve()), "path escape: " + name)
    return target

def firmware_identity(fw):
    meta = json.loads((fw / "flasher_args.json").read_text(encoding="utf-8"))
    files = meta["flash_files"]
    require(isinstance(files, dict) and set(files.values()) == IMAGES and len(files) == 3,
            "unexpected generated flash file set")
    extra = meta["extra_esptool_args"]
    require(extra["chip"] == "esp32c3", "wrong chip")
    settings = meta["flash_settings"]
    require(settings["flash_size"].upper() == "4MB", "wrong flash size")
    args = meta["write_flash_args"]
    require(isinstance(args, list) and len(args) == 6 and
            set(args[::2]) == {"--flash_mode", "--flash_size", "--flash_freq"},
            "unexpected flash options")
    require(dict(zip(args[::2], args[1::2])) ==
            {"--flash_mode": settings["flash_mode"], "--flash_size": settings["flash_size"],
             "--flash_freq": settings["flash_freq"]}, "flash settings mismatch")
    tokens = shlex.split((fw / "flash_args").read_text(encoding="utf-8"))
    options = tokens[:len(args)]
    require(len(options) == len(args) and len(set(options[::2])) == len(args)//2 and
            dict(zip(options[::2], options[1::2])) == dict(zip(args[::2], args[1::2])),
            "flash_args options mismatch")
    tail = tokens[len(args):]
    require(len(tail) == 2 * len(files) and dict(zip(tail[::2], tail[1::2])) == files,
            "flash_args file mapping mismatch")
    ranges = []
    for offset, name in files.items():
        require(re.fullmatch(r"0x[0-9a-fA-F]+", offset), "invalid generated offset")
        pos = int(offset, 16)
        path = safe(fw, name)
        size = path.stat().st_size
        require(size > 0 and pos % 4096 == 0 and pos + size <= 4 * 1024 * 1024,
                "invalid flash extent")
        ranges.append((pos, pos + size))
    ranges.sort()
    require(all(a[1] <= b[0] for a, b in zip(ranges, ranges[1:])), "overlapping flash images")
    app = (fw / APP).read_bytes()
    # ESP image header (24), first segment header (8), esp_app_desc_t.
    # app_elf_sha256 is 144 bytes into the descriptor; firmware reads this same field.
    require(len(app) >= 208 and app[0] == 0xE9 and
            struct.unpack_from("<I", app, 32)[0] == 0xABCD5432, "missing ESP app descriptor")
    elf = digest(fw / ELF)
    require(app[176:208].hex() == elf, "embedded app ELF hash mismatch")
    idf = (fw / "idf-version.txt").read_text().strip()
    esptool = (fw / "esptool-version.txt").read_text().strip()
    compiler = (fw / "compiler-version.txt").read_text().strip()
    require("v5.4.2" in idf and "4.9.0" in esptool and bool(compiler), "unexpected build tools")
    embedded_idf = app[144:176].split(b"\0", 1)[0].decode("ascii")
    require("v5.4.2" in embedded_idf, "embedded IDF version mismatch")
    return {"chip": "esp32c3", "flash_size": settings["flash_size"],
            "flash_settings": settings, "flash_files": files, "profile": PROFILE,
            "app_sha256": digest(fw / APP), "elf_sha256": elf,
            "hello_build": elf, "idf": idf, "embedded_idf": embedded_idf,
            "esptool": esptool, "compiler": compiler}

def stage(build, out, source, event_sha):
    out.mkdir(parents=True, exist_ok=False)
    fw = out / "firmware"
    for name in sorted(IMAGES | {ELF} | set(METADATA)):
        src, dest = safe(build, name), safe(fw, name)
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dest)
    sha = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    tree = subprocess.check_output(["git", "rev-parse", "HEAD^{tree}"], text=True).strip()
    require(sha == source, "checkout identity mismatch")
    identity = firmware_identity(fw)
    identity.update(source_sha=sha, source_tree=tree, workflow_event_sha=event_sha,
                    evidence="BUILD_ONLY", physical="NOT_RUN/HUMAN_REQUIRED")
    (out / "manifest.json").write_text(json.dumps(identity, indent=2, sort_keys=True)+"\n",
                                       encoding="utf-8")

def files(root):
    return sorted(p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file())

def verify(root, expected_source=None):
    manifest = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
    for key in ("source_sha", "source_tree", "workflow_event_sha"):
        require(re.fullmatch(r"[0-9a-f]{40}", manifest[key]), "invalid " + key)
    if expected_source:
        require(manifest["source_sha"] == expected_source, "unexpected source SHA")
    require(manifest["physical"] == "NOT_RUN/HUMAN_REQUIRED", "invalid physical claim")
    for key, value in firmware_identity(root / "firmware").items():
        require(manifest[key] == value, "firmware manifest mismatch: " + key)
    records = {}
    for line in (root / "SHA256SUMS").read_text(encoding="utf-8").splitlines():
        hash_, sep, name = line.partition("  ")
        require(sep and HEX.fullmatch(hash_) and name not in records, "invalid checksum record")
        require(digest(safe(root, name)) == hash_, "checksum mismatch: " + name)
        records[name] = hash_
    require(set(records) == set(files(root)) - {"SHA256SUMS"}, "unlisted/missing package files")
    require(manifest["wheelhouse"] == sorted(p.name for p in (root / "wheels").glob("*.whl")),
            "wheelhouse manifest mismatch")
    require(any(p.startswith("wheels/resetaboot_boardctl-") and p.endswith(".whl") for p in records),
            "missing host wheel")
    require(any(p.startswith("wheels/pyserial-3.5-") for p in records), "missing pyserial wheel")
    require(any(p.startswith("wheels/esptool-4.9.0-") for p in records), "missing esptool wheel")
    return manifest

def bundle(staged, wheels, project, archive, expected_source):
    require(not archive.exists(), "refuse overwrite")
    root = archive.parent / "kit"
    shutil.copytree(staged, root)
    shutil.copytree(wheels, root / "wheels")
    for name in ("boardctl.py", "pyproject.toml"):
        dest = root / "host-source" / name
        dest.parent.mkdir(exist_ok=True)
        shutil.copyfile(project / "host" / name, dest)
    shutil.copytree(project / "host" / "tests", root / "host-tests")
    for src, dest in (("docs/05-supermini-usb-only.md", "README.md"),
                      ("protocol/v1.md", "protocol-v1.md"),
                      ("tools/usb_kit.py", "usb_kit.py"),
                      ("tools/evaluate_usb.py", "evaluate_usb.py"),
                      ("tools/usb-windows-requirements.txt", "usb-windows-requirements.txt")):
        shutil.copyfile(project / src, root / dest)
    manifest = json.loads((root / "manifest.json").read_text())
    manifest["wheelhouse"] = sorted(p.name for p in (root / "wheels").glob("*.whl"))
    manifest["host_python"] = "3.12 x64 Windows; boardctl-only portable wheel on Linux"
    (root / "manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True)+"\n")
    (root / "SHA256SUMS").write_text("".join(digest(safe(root, p)) + "  " + p + "\n"
                                           for p in files(root)), encoding="utf-8")
    verify(root, expected_source)
    with zipfile.ZipFile(archive, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for name in files(root):
            info = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o100644 << 16
            z.writestr(info, safe(root, name).read_bytes())
    archive.with_suffix(".zip.sha256").write_text(digest(archive)+"  "+archive.name+"\n",
                                                 encoding="utf-8")

def extract(archive, dest, expected_source):
    expected = archive.with_suffix(".zip.sha256").read_text().split()
    require(expected == [digest(archive), archive.name], "archive hash mismatch")
    dest.mkdir(parents=True, exist_ok=False)
    with zipfile.ZipFile(archive) as z:
        names = z.namelist()
        require(len(names) == len(set(names)), "duplicate archive members")
        for name in names:
            target = safe(dest, name)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(z.read(name))
    return verify(dest, expected_source)

def main():
    p = argparse.ArgumentParser(description=__doc__)
    s = p.add_subparsers(dest="operation", required=True)
    st = s.add_parser("stage")
    st.add_argument("build", type=Path); st.add_argument("out", type=Path)
    st.add_argument("source"); st.add_argument("event_sha")
    bu = s.add_parser("bundle")
    for name in ("staged", "wheels", "project", "archive"):
        bu.add_argument(name, type=Path)
    bu.add_argument("source")
    ex = s.add_parser("extract")
    ex.add_argument("archive", type=Path); ex.add_argument("dest", type=Path)
    ex.add_argument("source")
    ve = s.add_parser("verify")
    ve.add_argument("root", type=Path); ve.add_argument("--source")
    args = p.parse_args()
    if args.operation == "stage":
        stage(args.build, args.out, args.source, args.event_sha)
    elif args.operation == "bundle":
        bundle(args.staged, args.wheels, args.project, args.archive, args.source)
    elif args.operation == "extract":
        print(json.dumps(extract(args.archive, args.dest, args.source), indent=2))
    else:
        print(json.dumps(verify(args.root, args.source), indent=2))

if __name__ == "__main__":
    main()
