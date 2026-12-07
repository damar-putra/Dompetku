import hashlib
import hmac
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
from modules.transaksi import kunci_data
from config.settings import (
    DURASI_BLOKIR_LOGIN,
    FILE_AKUN_KEUANGAN,
    FILE_AKUN_USER,
    MAKS_PERCOBAAN_LOGIN,
)


def hash_password(password):
    salt = secrets.token_hex(16)
    hash_objek = hashlib.pbkdf2_hmac('sha256', password.encode('utf-8'), bytes.fromhex(salt), 100000)
    return salt, hash_objek.hex()


def verifikasi_password(password_input, salt, hash_tersimpan):
    hash_objek = hashlib.pbkdf2_hmac('sha256', password_input.encode('utf-8'), bytes.fromhex(salt), 100000)
    return hmac.compare_digest(hash_objek.hex(), hash_tersimpan)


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

    tampilkan_pesan("Tips: tekan Tab saat mengetik password untuk melihat isinya.", "info")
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

    # Cek ulang username di dalam kunci: dua orang yang mendaftar bersamaan tidak boleh
    # sama-sama lolos dengan username yang sama.
    with kunci_data():
        if any(u["username"] == username_valid for u in baca_json(FILE_AKUN_USER)):
            tampilkan_pesan("Username sudah digunakan!", "error")
            return False
        id_user_baru = user_baru(nama, username_valid, salt, hash_password_tersimpan, saat_ini)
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


def _sisa_blokir(user):
    """Detik tersisa sampai akun boleh login lagi (0 kalau tidak sedang dibekukan)."""
    sampai = user.get("terkunci_sampai")
    if not sampai:
        return 0
    try:
        selisih = (datetime.datetime.fromisoformat(sampai) - datetime.datetime.now()).total_seconds()
    except ValueError:
        return 0
    return max(0, int(selisih) + (1 if selisih % 1 else 0))


def _perbarui_user(username, perubahan):
    """Ubah field milik satu user di file (baca ulang dulu supaya tidak menimpa data terbaru)."""
    with kunci_data():
        data = baca_json(FILE_AKUN_USER)
        for user in data:
            if user["username"] == username:
                for kunci, nilai in perubahan.items():
                    if nilai is None:
                        user.pop(kunci, None)
                    else:
                        user[kunci] = nilai
                break
        simpan_json(FILE_AKUN_USER, data)


def login_user():
    """Login dengan batas percobaan.

    Salah password MAKS_PERCOBAAN_LOGIN kali berturut-turut -> akun dibekukan
    DURASI_BLOKIR_LOGIN detik. Hitungan tersimpan di data user, jadi keluar-masuk
    aplikasi tidak mereset kesempatan. Berhasil login -> hitungan di-reset.
    Mengembalikan data user kalau berhasil, None kalau tidak.
    """
    tampilkan_judul("Login")
    username = ambil_input("Username: ").strip().lower()

    user = next((u for u in baca_json(FILE_AKUN_USER) if u["username"] == username), None)

    if user is not None:
        sisa = _sisa_blokir(user)
        if sisa > 0:
            tampilkan_pesan(f"Akun dibekukan sementara. Coba lagi dalam {sisa} detik.", "error")
            return None

    tampilkan_pesan("Tips: tekan Tab saat mengetik password untuk melihat isinya.", "info")

    # Username tidak ditemukan tetap minta password, supaya pesannya tidak membocorkan
    # username mana yang terdaftar.
    while True:
        password = ambil_password("Password: ")

        if user is not None and verifikasi_password(password, user["salt"], user["password"]):
            if user.get("gagal_login") or user.get("terkunci_sampai"):
                _perbarui_user(username, {"gagal_login": None, "terkunci_sampai": None})
            return user

        if user is None:
            tampilkan_pesan("Username atau password salah.", "error")
            return None

        gagal = user.get("gagal_login", 0) + 1
        if gagal >= MAKS_PERCOBAAN_LOGIN:
            sampai = datetime.datetime.now() + datetime.timedelta(seconds=DURASI_BLOKIR_LOGIN)
            _perbarui_user(username, {"gagal_login": None, "terkunci_sampai": sampai.isoformat()})
            tampilkan_pesan(
                f"Password salah {MAKS_PERCOBAAN_LOGIN} kali. Akun dibekukan selama {DURASI_BLOKIR_LOGIN} detik.",
                "error"
            )
            return None

        _perbarui_user(username, {"gagal_login": gagal, "terkunci_sampai": None})
        user["gagal_login"] = gagal
        tampilkan_pesan(f"Password salah. Sisa kesempatan: {MAKS_PERCOBAAN_LOGIN - gagal}.", "warning")


def _cari_user_by_id(id_user):
    return next((u for u in baca_json(FILE_AKUN_USER) if u["user_id"] == id_user), None)


def lihat_profil(id_user):
    """Tampilkan data profil user yang sedang login."""
    user = _cari_user_by_id(id_user)
    if user is None:
        tampilkan_pesan("Data user tidak ditemukan.", "error")
        return

    try:
        terdaftar = datetime.datetime.fromisoformat(user["tanggal_pendaftaran"]).strftime("%d-%m-%Y")
    except (KeyError, ValueError):
        terdaftar = "-"
    jumlah_akun = sum(1 for a in baca_json(FILE_AKUN_KEUANGAN) if a["user_id"] == id_user and a["status"] == "AKTIF")

    tampilkan_detail(
        "Profil",
        [
            ("Nama", user["nama"]),
            ("Username", user["username"]),
            ("User ID", user["user_id"]),
            ("Terdaftar", terdaftar),
            ("Akun aktif", jumlah_akun),
        ]
    )


def ubah_password(id_user):
    """Ganti password: verifikasi password lama (3 kesempatan), lalu password baru + konfirmasi."""
    tampilkan_judul("Ubah Password")
    user = _cari_user_by_id(id_user)
    if user is None:
        tampilkan_pesan("Data user tidak ditemukan.", "error")
        return False

    tampilkan_pesan("Tips: tekan Tab saat mengetik password untuk melihat isinya. Enter kosong untuk batal.", "info")

    for percobaan in range(1, MAKS_PERCOBAAN_LOGIN + 1):
        lama = ambil_password("Password lama: ")
        if lama == "":
            tampilkan_pesan("Dibatalkan.", "info")
            return False
        if verifikasi_password(lama, user["salt"], user["password"]):
            break
        sisa = MAKS_PERCOBAAN_LOGIN - percobaan
        if sisa:
            tampilkan_pesan(f"Password lama salah. Sisa kesempatan: {sisa}.", "warning")
    else:
        tampilkan_pesan("Password lama salah terlalu sering. Password tidak diubah.", "error")
        return False

    baru = ambil_password("Password baru (minimal 6 karakter): ")
    if baru == "":
        tampilkan_pesan("Dibatalkan.", "info")
        return False
    if len(baru) < 6:
        tampilkan_pesan("Password harus memiliki minimal 6 karakter.", "error")
        return False
    if baru == lama:
        tampilkan_pesan("Password baru tidak boleh sama dengan password lama.", "error")
        return False
    if ambil_password("Konfirmasi password baru: ") != baru:
        tampilkan_pesan("Password dan konfirmasi password tidak cocok.", "error")
        return False

    salt, hash_baru = hash_password(baru)
    _perbarui_user(user["username"], {
        "salt": salt, "password": hash_baru, "gagal_login": None, "terkunci_sampai": None,
    })
    tampilkan_pesan("Password berhasil diubah. Gunakan password baru saat login berikutnya.", "success")
    return True
