from cryptography.fernet import Fernet, MultiFernet
from .. import config

config.validate(api=False)
# ENCRYPTION_KEY may hold several comma-separated keys, newest first: the first encrypts, all can decrypt.
_f = MultiFernet([Fernet(k.strip().encode()) for k in config.ENCRYPTION_KEY.split(",")])

def enc(s: str) -> str:
    return "enc:" + _f.encrypt(s.encode()).decode()

def dec(s: str) -> str:
    return _f.decrypt(s[4:].encode()).decode() if s.startswith("enc:") else s   # plaintext = legacy row
