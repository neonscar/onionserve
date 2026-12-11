import base64
import binascii
import hashlib
import hmac
import secrets
import threading
import time


FAIL_DELAY_SECONDS = 1.0


def derive(password:str, salt:bytes) -> bytes:
    return hashlib.scrypt(
        password.encode("utf-8"), salt=salt, n=2**14, r=8, p=1
    )


def hash_password(password:str) -> dict[str, str]:
    salt = secrets.token_bytes(16)
    return {"salt": salt.hex(), "hash": derive(password, salt).hex()}


def password_from_header(header:str) -> str | None:
    scheme, _, payload = header.partition(" ")
    if scheme.lower() != "basic":
        return None
    try:
        decoded = base64.b64decode(payload, validate=True).decode("utf-8")
    except (binascii.Error, ValueError):
        return None
    _, separator, password = decoded.partition(":")
    return password if separator else None


class Authenticator:
    def __init__(self) -> None:
        self._key = secrets.token_bytes(32)
        self._known:set[tuple[str, bytes]] = set()
        self._lock = threading.Lock()

    def check(self, header:str, record:dict[str, str]) -> bool:
        password = password_from_header(header)
        if password is None:
            return False
        digest = hmac.digest(self._key, password.encode("utf-8"), "sha256")
        token = (record["hash"], digest)
        if token in self._known:
            return True
        # Global lock: all Tor clients look alike, so guesses are serialized
        with self._lock:
            expected = bytes.fromhex(record["hash"])
            actual = derive(password, bytes.fromhex(record["salt"]))
            if hmac.compare_digest(actual, expected):
                self._known.add(token)
                return True
            print("Wrong password", flush=True)
            time.sleep(FAIL_DELAY_SECONDS)
            return False
