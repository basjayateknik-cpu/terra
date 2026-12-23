#!/usr/bin/env python3
"""Menyiapkan konfigurasi lokal tanpa menimpa rahasia yang sudah ada."""
import secrets,pathlib
root=pathlib.Path(__file__).resolve().parent
env=root/'.env'
if not env.exists():
    password=secrets.token_urlsafe(15)
    env.write_text('DJANGO_SECRET_KEY='+secrets.token_urlsafe(50)+'\nDEBUG=1\nALLOWED_HOSTS=localhost,127.0.0.1,backend\nCSRF_TRUSTED_ORIGINS=http://localhost:3000,http://127.0.0.1:3000,http://localhost:3001,http://127.0.0.1:3001\nCOOKIE_SECURE=0\nTASKS_EAGER=1\nPOSTGRES_PASSWORD='+secrets.token_urlsafe(25)+'\nSEED_PASSWORD='+password+'\n')
    try: env.chmod(0o600)
    except OSError: pass
    print('Konfigurasi lokal dibuat. Simpan kata sandi awal ini di tempat aman.')
    print('Akun demo: admin / manager / asesor / karyawan / hr')
    print('Kata sandi awal:',password)
else: print('Konfigurasi sudah ada dan tidak diubah. Kata sandi awal dapat dilihat pada SEED_PASSWORD di .env.')
