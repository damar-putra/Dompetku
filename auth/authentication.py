import hashlib
import secrets
import uuid
import re
import datetime
from utils.storage import baca_json, simpan_json
from utils.formatter import (
    ambil_input,
    ambil_password,
    tampilkan_detail,
    tampilkan_judul,
    tampilkan_pesan,
)
from config.settings import FILE_AKUN_USER, FILE_AKUN_KEUANGAN


def hash_password(password):
    salt = secrets.token_hex(16)
    hash_objek = hashlib.pbkdf2_hmac('sha256', password.encode('utf-8'), bytes.fromhex(salt), 100000)
    return salt, hash_objek.hex()


def verifikasi_password(password_input, salt, hash_tersimpan):
    hash_objek = hashlib.pbkdf2_hmac('sha256', password_input.encode('utf-8'), bytes.fromhex(salt), 100000)
    return hash_objek.hex() == hash_tersimpan


def cari_username():
    username = ambil_input("Username (huruf kecil, angka, underscore): ").strip().lower().replace(" ", "")
    if not username:
        tampilkan_pesan("Username tidak boleh kosong!", "error")
        return None
    if not re.match(r'^[a-z0-9_]+$', username):
        tampilkan_pesan("Username hanya boleh mengandung huruf, angka, dan underscore.", "error")
        return None

    data_akun_user = baca_json(FILE_AKUN_USER)
    for user in data_akun_user:
        if user["username"] == username:
            tampilkan_pesan("Username sudah digunakan!", "error")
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
    tampilkan_judul("Registrasi User Baru")
    nama = ambil_input("Nama lengkap: ").strip()
    if not nama:
        tampilkan_pesan("Nama tidak boleh kosong.", "error")
        return False

    username_valid = cari_username()

    if username_valid is None:
        return False

    password = ambil_password("Password (minimal 6 karakter): ")
    konfirmasi_password = ambil_password("Konfirmasi password: ")
    if password != konfirmasi_password:
        tampilkan_pesan("Password dan konfirmasi password tidak cocok.", "error")
        return False
    if len(password) < 6:
        tampilkan_pesan("Password harus memiliki minimal 6 karakter.", "error")
        return False

    salt, hash_password_tersimpan = hash_password(password)
    saat_ini = datetime.datetime.now().isoformat()

    id_user_baru = user_baru(nama, username_valid,salt, hash_password_tersimpan, saat_ini)

    akun_dompetku(id_user_baru)

    tampilkan_detail(
        "Registrasi Berhasil",
        [
            ("Nama", nama),
            ("Username", username_valid),
            ("User ID", id_user_baru),
        ],
        warna="green"
    )
    tampilkan_pesan("Silakan pilih menu Masuk untuk login.", "info")
    return True


def login_user():
    tampilkan_judul("Login")
    username = ambil_input("Username: ").strip().lower()
    password = ambil_password("Password: ")

    data_akun_user = baca_json(FILE_AKUN_USER)
    for user in data_akun_user:
        if user["username"] == username:
            if verifikasi_password(password, user["salt"], user["password"]):
                return user
            else:
                tampilkan_pesan("Password salah.", "error")
                return None

    tampilkan_pesan("Username tidak ditemukan.", "error")
    return None
