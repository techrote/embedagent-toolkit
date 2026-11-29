"""Synthetic packaging faults only; no device access or real firmware claim."""
import json
import struct
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import usb_kit as k

SHA = "a"*40
class KitTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="USB fixture ")
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.stage = self.root / "stage"
        fw = self.stage / "firmware"
        fw.mkdir(parents=True)
        self.fw = fw
        (fw / k.ELF).write_bytes(b"synthetic ELF bytes")
        app = bytearray(256)
        app[0] = 0xE9
        struct.pack_into("<I", app, 32, 0xABCD5432)
        app[144:150] = b"v5.4.2"
        app[176:208] = bytes.fromhex(k.digest(fw / k.ELF))
        (fw / k.APP).write_bytes(app)
        mapping = {"0x0": "bootloader/bootloader.bin",
                   "0x8000": "partition_table/partition-table.bin", "0x10000": k.APP}
        for p in mapping.values():
            if p != k.APP:
                (fw / p).parent.mkdir()
                (fw / p).write_bytes(b"synthetic")
        args = ["--flash_mode", "dio", "--flash_size", "4MB", "--flash_freq", "80m"]
        self.meta = {"flash_files": mapping, "extra_esptool_args": {"chip": "esp32c3"},
                     "flash_settings": {"flash_mode": "dio", "flash_size": "4MB", "flash_freq": "80m"},
                     "write_flash_args": args}
        (fw / "flasher_args.json").write_text(json.dumps(self.meta))
        # IDF writes flash_args and JSON in different option orders.
        reordered = args[:2] + args[4:6] + args[2:4]
        (fw / "flash_args").write_text(" ".join(reordered) + "\n" +
                                        "\n".join(f"{a} {p}" for a,p in mapping.items()))
        (fw / "idf-version.txt").write_text("ESP-IDF v5.4.2")
        (fw / "esptool-version.txt").write_text("esptool.py v4.9.0")
        (fw / "compiler-version.txt").write_text("fixture compiler")
        identity = k.firmware_identity(fw)
        identity.update(source_sha=SHA, source_tree="b"*40, workflow_event_sha="c"*40,
                        evidence="BUILD_ONLY", physical="NOT_RUN/HUMAN_REQUIRED")
        (self.stage / "manifest.json").write_text(json.dumps(identity))
        self.wheels = self.root / "wheels"
        self.wheels.mkdir()
        for name in ("resetaboot_boardctl-0.1.0-py3-none-any.whl",
                     "pyserial-3.5-py2.py3-none-any.whl", "esptool-4.9.0-py3-none-any.whl"):
            (self.wheels / name).write_bytes(b"synthetic wheel (not installable)")
        self.archive = self.root / "candidate.zip"

    def bundle(self):
        project = Path(__file__).resolve().parents[2]
        k.bundle(self.stage, self.wheels, project, self.archive, SHA)
        return k.extract(self.archive, self.root / "Extracted Kit With Spaces", SHA)

    def test_round_trip(self):
        self.assertEqual(self.bundle()["hello_build"], k.digest(self.fw / k.ELF))

    def test_corrupt_archive(self):
        self.bundle()
        with self.archive.open("ab") as f: f.write(b"corrupt")
        with self.assertRaises(ValueError):
            k.extract(self.archive, self.root / "second", SHA)

    def test_corrupt_file_and_extra_file(self):
        self.bundle()
        root = self.root / "Extracted Kit With Spaces"
        (root / "README.md").write_text("changed")
        with self.assertRaises(ValueError): k.verify(root, SHA)
        (root / "README.md").write_bytes((self.root / "kit" / "README.md").read_bytes())
        (root / "unexpected").write_text("extra")
        with self.assertRaises(ValueError): k.verify(root, SHA)

    def test_source_mismatch(self):
        self.bundle()
        with self.assertRaises(ValueError): k.verify(self.root / "kit", "d"*40)

    def test_metadata_mismatch(self):
        self.meta["flash_files"]["0x0"] = "../unexpected.bin"
        (self.fw / "flasher_args.json").write_text(json.dumps(self.meta))
        with self.assertRaises(ValueError): k.firmware_identity(self.fw)

    def test_app_elf_mismatch(self):
        (self.fw / k.ELF).write_bytes(b"changed")
        with self.assertRaises(ValueError): k.firmware_identity(self.fw)

    def test_path_traversal(self):
        for name in ("../escape", "/absolute", "C:/escape", "a\\b"):
            with self.subTest(name=name), self.assertRaises(ValueError): k.safe(self.root, name)

if __name__ == "__main__":
    unittest.main()
