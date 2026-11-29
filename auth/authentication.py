import hashlib
import secrets
import uuid
import re
import getpass
import datetime
from utils.storage import baca_json, simpan_json
from config.settings import FILE_AKUN_USER, FILE_AKUN_KEUANGAN


def hash_password(password):
    salt = secrets.token_hex(16)
    hash_objek = hashlib.pbkdf2_hmac('sha256', password.encode('utf-8'), bytes.fromhex(salt), 100000)
    return salt, hash_objek.hex()


def verifikasi_password(password_input, salt, hash_tersimpan):
    hash_objek = hashlib.pbkdf2_hmac('sha256', password_input.encode('utf-8'), bytes.fromhex(salt), 100000)
    return hash_objek.hex() == hash_tersimpan


def cari_username():
    username = input("Masukkan username: ").strip().lower().replace(" ", "")
    if not username:
        print(">> Error: Username tidak boleh kosong!")
        return None
    if not re.match(r'^[a-z0-9_]+$', username):
        print(">> Error: Username hanya boleh mengandung huruf, angka, dan underscore.")
        return None

    data_akun_user = baca_json(FILE_AKUN_USER)
    for user in data_akun_user:
        if user["username"] == username:
            print(">> Error: Username sudah digunakan!")
            return None

    return username


def user_id():
    user_id = "U-" + str(uuid.uuid4())[:8]
    return user_id


def akun_id():
    akun_id = "ACC-" + str(uuid.uuid4())[:8]
    return akun_id


def user_baru(nama, username_valid, salt, hash_password_tersimpan, saat_ini):
    id_user = user_id()
    user_baru = {
        "user_id": id_user,
        "nama": nama,
        "username": username_valid,
        "salt": salt,
        "password": hash_password_tersimpan,
        "tanggal_pendaftaran": saat_ini
        }
    
    data_akun_user = baca_json(FILE_AKUN_USER)
    data_akun_user.append(user_baru)
    simpan_json(FILE_AKUN_USER, data_akun_user)

    return id_user


def akun_dompetku(id_user):
    data_akun = baca_json(FILE_AKUN_KEUANGAN)
    id_akun = akun_id()
    akun_dompetku = {
        "akun_id": id_akun,
        "user_id": id_user,
        "nama_akun": "Dompet Utama",
        "jenis_akun": "DOMPETKU",
        "saldo_awal": 0,
        "status": "AKTIF"
    }
    data_akun.append(akun_dompetku)
    simpan_json(FILE_AKUN_KEUANGAN, data_akun)


def registrasi_user():
    print("=== Registrasi User Baru ===")
    nama = input("Masukkan nama lengkap: ").strip()
    if not nama:
        print(">> Error: Nama tidak boleh kosong.")
        return False

    username_valid = cari_username()

    if username_valid is None:
        return False

    password = getpass.getpass("Masukkan password: ")
    konfirmasi_password = getpass.getpass("Konfirmasi password: ")
    if password != konfirmasi_password:
        print(">> Error: Password dan konfirmasi password tidak cocok.")
        return False
    if len(password) < 6:
        print(">> Error: Password harus memiliki minimal 6 karakter.")
        return False

    salt, hash_password_tersimpan = hash_password(password)
    saat_ini = datetime.datetime.now().isoformat()

    id_user_baru = user_baru(nama, username_valid,salt, hash_password_tersimpan, saat_ini)

    akun_dompetku(id_user_baru)

    print(f"\n[INFO] Registrasi berhasil! User ID Anda adalah {id_user_baru}. Silakan login.")
    return True


def login_user():
    print("=== Login User ===")
    username = input("Masukkan username: ").strip().lower()
    password = getpass.getpass("Masukkan password: ")

    data_akun_user = baca_json(FILE_AKUN_USER)
    for user in data_akun_user:
        if user["username"] == username:
            if verifikasi_password(password, user["salt"], user["password"]):
                print(f"\n[INFO] Login berhasil! Selamat datang, {user['nama']}.")
                return user
            else:
                print(">> Error: Password salah.")
                return None

    print(">> Error: Username tidak ditemukan.")
    return None
