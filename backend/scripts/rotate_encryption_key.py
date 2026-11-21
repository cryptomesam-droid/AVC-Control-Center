#!/usr/bin/env python3
"""Rotate encrypted Node proxy credentials.

Run from backend/ with DATABASE_URL, ENCRYPTION_KEY (current keys, newest first),
and NEW_ENCRYPTION_KEY set. Take a database backup first.
"""
import os
import sys

from cryptography.fernet import Fernet, MultiFernet, InvalidToken
from sqlalchemy import select

from app.database import SessionLocal
from app.models import Node


def main():
    current = [x.strip().encode() for x in os.environ.get("ENCRYPTION_KEY", "").split(",") if x.strip()]
    new_key = os.environ.get("NEW_ENCRYPTION_KEY", "").strip().encode()
    if not current or not new_key:
        raise SystemExit("Set ENCRYPTION_KEY and NEW_ENCRYPTION_KEY before running.")
    # Validate before opening a transaction. The new key becomes the primary encryptor.
    new_fernet = Fernet(new_key)
    old_fernet = MultiFernet([Fernet(k) for k in current])
    rotator = MultiFernet([new_fernet, *[Fernet(k) for k in current]])

    changed = 0
    with SessionLocal() as db:
        try:
            rows = db.execute(select(Node).with_for_update()).scalars().all()
            for node in rows:
                value = node.proxy_enc or ""
                if value.startswith("enc:"):
                    token = value[4:].encode()
                    # Verify it can be decrypted by the currently configured key ring.
                    old_fernet.decrypt(token)
                    node.proxy_enc = "enc:" + rotator.rotate(token).decode()
                else:
                    # Upgrade legacy plaintext rows directly to the new key.
                    node.proxy_enc = "enc:" + new_fernet.encrypt(value.encode()).decode()
                changed += 1
            db.commit()
        except Exception:
            db.rollback()
            raise
    print(f"Rotated {changed} node credential record(s).")
    print("Set ENCRYPTION_KEY to NEW_ENCRYPTION_KEY first, followed by old keys for rollback compatibility.")
    print("After verifying every record and taking a fresh backup, remove old keys in a separate maintenance window.")


if __name__ == "__main__":
    try:
        main()
    except InvalidToken:
        raise SystemExit("A credential could not be decrypted. No changes were committed; restore/check the key ring.")
