"""Local cooperative exclusive leases; never unlink a lock file."""
import hashlib
import os
import time
from pathlib import Path

class Busy(RuntimeError):
    pass

class LeaseExpired(RuntimeError):
    pass

def private_root():
    # One canonical namespace per OS user; no CLI override.
    return Path.home() / ".resetaboot"

def lock_name(key):
    return hashlib.sha256(key.casefold().encode()).hexdigest()

class Lease:
    def __init__(self, root, keys, ttl, clock=time.monotonic):
        self.root = Path(root)
        self.keys = sorted(set(lock_name(k) for k in keys))
        self.ttl = ttl
        self.clock = clock
        self.files = []
        self.deadline = None
        self.cancelled = False

    def __enter__(self):
        if self.files or self.cancelled:
            raise LeaseExpired("lease already held or cancelled")
        self.root.mkdir(mode=0o700, parents=True, exist_ok=True)
        try:
            for key in self.keys:
                path = self.root / (key + ".lock")
                # Open persistent inode; no truncation or unlink on expiry.
                fd = os.open(path, os.O_RDWR | os.O_CREAT, 0o600)
                f = os.fdopen(fd, "r+b", buffering=0)
                try:
                    if os.name == "nt":
                        import msvcrt
                        # Windows supports locking a region beyond EOF.
                        f.seek(0)
                        msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
                    elif os.name == "posix":
                        import fcntl
                        fcntl.flock(f.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                    else:
                        raise Busy("unsupported platform")
                except (OSError, Busy) as e:
                    f.close()
                    raise Busy("exclusive lease unavailable") from e
                self.files.append(f)
            self.deadline = self.clock() + self.ttl
            return self
        except BaseException:
            self.close()
            raise

    def check(self):
        if not self.files or self.cancelled or self.clock() >= self.deadline:
            raise LeaseExpired("cancelled, expired or unowned lease")

    def cancel(self):
        # Cancellation stops future work; never releases a running worker's lock.
        self.cancelled = True

    def close(self):
        # Closing file descriptors releases kernel locks, including after process death.
        while self.files:
            self.files.pop().close()

    def __exit__(self, *_):
        self.close()

def target_keys(target):
    """Role-independent keys across USB app/ROM/COM churn."""
    keys = set()
    for i in (target["supervisor"]["identity"], target["app"], target["rom"]):
        keys.update(("topology:"+i["topology"], "device:"+i["device_key"]))
        if i["serial"] is not None:
            keys.add("serial:"+i["serial"])
    return keys
