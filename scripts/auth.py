"""Token V3 port from daimiaopeng/coolapk-desktop (MIT, see assets)."""
import base64
import hashlib
import time
from pathlib import Path

import bcrypt

APP_CODE = 2604201
ALPHABET = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/'


def device_code(uid):
    aid = int.from_bytes(hashlib.md5(str(uid).encode()).digest()[:8], 'little')
    raw = '%016x; ; ; ; Xiaomi; Xiaomi; 23113RKC6C; AQ3A.250226.002; ' % aid
    return base64.b64encode(raw.encode()).decode()[::-1].replace('=', '')


def token_at(device, timestamp):
    blob = base64.b64decode((Path(__file__).resolve().parent.parent / 'assets/auth_blob.b64').read_text().strip())
    index = ((timestamp + APP_CODE) % 100) * 4 + 0x80
    segment = base64.b64decode(blob[index:index + 0x80]).decode()
    plain = 'com.coolapk.market&%s&%s&%d&%d' % (segment, hashlib.md5(device.encode()).hexdigest(), timestamp, APP_CODE)
    password = hashlib.md5(base64.b64encode(plain.encode())).hexdigest().encode()
    salt = base64.b64encode(('%x/%s' % (timestamp, hashlib.md5(plain.encode()).hexdigest())).encode()).decode()[:22]
    salt = salt[:-1] + ALPHABET[(ALPHABET.index(salt[-1]) - 5) % 64]
    hashed = bcrypt.hashpw(password, ('$2y$04$' + salt).encode())
    return 'v3' + base64.b64encode(hashed).decode().rstrip('=')


def app_token(device, timestamp=None):
    timestamp = int(time.time()) if timestamp is None else int(timestamp)
    for offset in range(16):
        try:
            return token_at(device, timestamp + offset)
        except ValueError:
            continue
    raise ValueError('无法生成有效 Token V3；请检查系统时钟及 auth blob')
