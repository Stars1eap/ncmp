import base64
import codecs
import json
import random
import string
from typing import Any, Dict

from Crypto.Cipher import AES


class WeapiEncoder:
    """Encode request data using the WEAPI scheme used by NetEase Cloud Music."""

    PUB_KEY = "010001"
    MODULUS = (
        "00e0b509f6259df8642dbc35662901477df22677ec152b5ff68ace615bb7b725152"
        "b3ab17a876aea8a5aa76d2e417629ec4ee341f56135fccf695280104e0312ecbda"
        "92557c93870114af6c9d05c4f7f0c3685b7a46bee255932575cce10b424d813cf"
        "e4875d3e82047b97ddef52741d546b8e289dc6935b3ece0462db0a22b8e7"
    )
    IV = "0102030405060708"
    AES_KEY = "0CoJUm6Qyw8W8jud"

    def __init__(self, random_string: str = None):
        self.random_string = random_string or self._generate_random_string(16)

    @staticmethod
    def _generate_random_string(length: int) -> str:
        alphabet = string.ascii_letters + string.digits
        return "".join(random.choice(alphabet) for _ in range(length))

    @staticmethod
    def _pad(text: str) -> bytes:
        pad = 16 - len(text) % 16
        return (text + chr(pad) * pad).encode("utf-8")

    def _aes_encrypt(self, text: str, key: str) -> str:
        encryptor = AES.new(
            key.encode("utf-8"),
            AES.MODE_CBC,
            self.IV.encode("utf-8"),
        )
        encrypted = encryptor.encrypt(self._pad(text))
        return base64.b64encode(encrypted).decode("utf-8")

    def _encrypt_params(self, data: Dict[str, Any]) -> str:
        text = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
        params = self._aes_encrypt(text, self.AES_KEY)
        return self._aes_encrypt(params, self.random_string)

    def _encrypt_sec_key(self) -> str:
        reversed_key = self.random_string[::-1]
        number = int(codecs.encode(reversed_key.encode("utf-8"), "hex_codec"), 16)
        encrypted = pow(number, int(self.PUB_KEY, 16), int(self.MODULUS, 16))
        return format(encrypted, "x").zfill(256)

    def encode(self, data: Dict[str, Any]) -> Dict[str, str]:
        return {
            "params": self._encrypt_params(data),
            "encSecKey": self._encrypt_sec_key(),
        }
