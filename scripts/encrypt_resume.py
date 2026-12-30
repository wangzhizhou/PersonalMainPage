#!/usr/bin/env python3
"""Build a password-encrypted supplement from a full YAML and full PDF.
Keep the plaintext files and password outside the public repository.
"""
import argparse
import base64
import getpass
import json
import secrets
from pathlib import Path
import re
import yaml
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
from cryptography.hazmat.primitives import hashes

ITERATIONS = 600_000

def encrypt(payload, password):
    salt, nonce = secrets.token_bytes(16), secrets.token_bytes(12)
    key = PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=salt, iterations=ITERATIONS).derive(password.encode())
    aad = ('jokerhub-resume-v1:' + payload['profile']).encode()
    plain = json.dumps(payload, ensure_ascii=False, separators=(',', ':')).encode()
    return b'JHR1' + salt + nonce + AESGCM(key).encrypt(nonce, plain, aad)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', required=True, type=Path)
    parser.add_argument('--pdf', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--password-file', type=Path, help='Optional local secret file, never committed or passed on command line')
    args = parser.parse_args()
    if args.password_file:
        password = args.password_file.read_text().rstrip('\r\n')
    else:
        password = getpass.getpass('Password (use a generated random password of 24+ characters): ')
        if password != getpass.getpass('Confirm password: '):
            parser.error('Passwords differ')
    if not 24 <= len(password) <= 256:
        parser.error('Use a random password of 24 or more characters')
    profile = yaml.safe_load(args.source.read_text())
    by_label = {f['label']: f['value'] for f in profile['person']['facts']}
    phone = next(c['value'] for c in profile['contacts'] if c['type']=='phone')
    pdf = args.pdf.read_bytes()
    if not pdf.startswith(b'%PDF-') or len(pdf) > 5_000_000 or not re.fullmatch(r'[+0-9 ()-]{5,32}', str(phone)):
        parser.error('Invalid full PDF or phone')
    payload = dict(version=1, profile=profile['id'], birthDate=str(by_label['出生日期']),
                   hometown=str(by_label['籍贯']), phone=str(phone), pdf=base64.b64encode(pdf).decode())
    if not re.fullmatch(r'[a-z0-9_-]+', payload['profile']):
        parser.error('Invalid profile ID')
    envelope = encrypt(payload, password)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_bytes(envelope)
    print(f'Encrypted supplement: {len(envelope)} bytes (no plaintext written)')

if __name__=='__main__':
    main()
