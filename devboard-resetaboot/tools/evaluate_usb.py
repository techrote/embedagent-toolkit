"""Local, explicit USB-only evaluator. No flash, reset, boot or target access."""
import argparse
import json
import subprocess
import sys
from pathlib import Path
sys.dont_write_bytecode = True  # the extracted kit is immutable
from usb_kit import verify

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--port", required=True)
    p.add_argument("--expect-id", required=True)
    p.add_argument("--output", required=True, type=Path)
    args = p.parse_args()
    if args.output.exists():
        p.error("refuse to overwrite local evidence")
    root = Path(__file__).resolve().parent
    if args.output.resolve().is_relative_to(root):
        p.error('receipt output must be outside the verified kit')
    manifest = verify(root)
    common = ["--port", args.port, "--expect-id", args.expect_id,
              "--expect-build", manifest["hello_build"], "--json"]
    records = []
    status = "NOT_RUN"
    error = None
    try:
        for op in (["probe"], ["ping"], ["list"], ["status", "1"], ["status", "8"]):
            result = subprocess.run([sys.executable, "-m", "boardctl", *op, *common],
                                    capture_output=True, text=True, timeout=10, check=True)
            receipt = json.loads(result.stdout)
            if records and any(receipt[k] != records[0][k] for k in
                               ("supervisor", "session", "build", "profile")):
                raise ValueError("identity/session/build changed across explicit opens")
            records.append(receipt)
        status = "USB_PROTOCOL_PASS"
    except (subprocess.SubprocessError, ValueError, OSError) as exc:
        status, error = "STOP", type(exc).__name__
    with args.output.open("x", encoding="utf-8") as out:
        json.dump({"status": status, "error": error, "source_sha": manifest["source_sha"],
                   "receipts": records, "gpio": "NOT_RUN", "target": "NOT_RUN",
                   "privacy": "LOCAL ONLY: device identity and boot session"}, out, indent=2)
    print(status + "; keep receipt file private; GPIO and target NOT_RUN")
    return 0 if status == "USB_PROTOCOL_PASS" else 2

if __name__ == "__main__":
    raise SystemExit(main())
