import base64
import hashlib
import secrets

_SHA256_DIGEST_INFO = bytes.fromhex("3031300d060960864801650304020105000420")
_SMALL_PRIMES = (2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37)


def b64e(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def b64d(text: str) -> bytes:
    padding = "=" * (-len(text) % 4)
    return base64.urlsafe_b64decode(text + padding)


def _is_probable_prime(n: int, rounds: int = 24) -> bool:
    if n < 2:
        return False
    for p in _SMALL_PRIMES:
        if n == p:
            return True
        if n % p == 0:
            return False
    d = n - 1
    s = 0
    while d % 2 == 0:
        d //= 2
        s += 1
    for _ in range(rounds):
        a = secrets.randbelow(n - 3) + 2
        x = pow(a, d, n)
        if x in (1, n - 1):
            continue
        for _ in range(s - 1):
            x = pow(x, 2, n)
            if x == n - 1:
                break
        else:
            return False
    return True


def _generate_prime(bits: int) -> int:
    while True:
        candidate = secrets.randbits(bits)
        candidate |= (1 << (bits - 1)) | (1 << (bits - 2)) | 1
        if _is_probable_prime(candidate):
            return candidate


def generate_keypair(bits: int = 2048) -> dict:
    e = 65537
    while True:
        p = _generate_prime(bits // 2)
        q = _generate_prime(bits // 2)
        if p == q:
            continue
        phi = (p - 1) * (q - 1)
        if phi % e == 0:
            continue
        n = p * q
        d = pow(e, -1, phi)
        return {
            "public": {"n": format(n, "x"), "e": e},
            "private": {"n": format(n, "x"), "e": e, "d": format(d, "x")},
        }


def _pkcs1_v15(data: bytes, key_size: int) -> bytes:
    digest = _SHA256_DIGEST_INFO + hashlib.sha256(data).digest()
    padding_len = key_size - len(digest) - 3
    if padding_len < 8:
        raise ValueError("RSA key is too small for SHA-256 signature")
    return b"\x00\x01" + b"\xff" * padding_len + b"\x00" + digest


def sign(data: bytes, private_key: dict) -> bytes:
    n = int(private_key["n"], 16)
    d = int(private_key["d"], 16)
    key_size = (n.bit_length() + 7) // 8
    em = _pkcs1_v15(data, key_size)
    signature = pow(int.from_bytes(em, "big"), d, n)
    return signature.to_bytes(key_size, "big")


def verify(data: bytes, signature: bytes, public_key: dict) -> bool:
    try:
        n = int(public_key["n"], 16)
        e = int(public_key["e"])
        key_size = (n.bit_length() + 7) // 8
        if len(signature) != key_size:
            return False
        s = int.from_bytes(signature, "big")
        if s >= n:
            return False
        em = pow(s, e, n).to_bytes(key_size, "big")
        expected = _pkcs1_v15(data, key_size)
    except Exception:
        return False
    return secrets.compare_digest(em, expected)
