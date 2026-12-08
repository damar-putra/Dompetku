import re
import uuid
from utils.storage import baca_json
from utils.formatter import (
    ambil_input,
    buat_tabel,
    cetak,
    konfirmasi,
    panah,
    pilih_opsi,
    tambah_baris,
    tampilkan_detail,
    tampilkan_judul,
    tampilkan_pesan,
)
from auth.authentication import minta_password_pengguna
from config.settings import FILE_AKUN_USER, FILE_AKUN_KEUANGAN, PASSWORD_UNTUK_TRANSFER
from modules.akun_keuangan import tambah_akun_keuangan
from modules.transaksi import (
    JENIS_TOPUP_MASUK,
    JENIS_TOPUP_KELUAR,
    JENIS_TRANSFER_MASUK,
    JENIS_TRANSFER_KELUAR,
    akun_lengkap,
    buat_mutasi,
    format_rupiah,
    hitung_saldo_akun,
    kunci_data,
    simpan_mutasi,
)

# Batas nominal (dalam Rupiah). Silakan sesuaikan.
MIN_TOPUP = 10_000
MAX_TOPUP = 20_000_000
MIN_TRANSFER_USER = 1_000
MAX_TRANSFER_USER = 25_000_000

METODE_TOPUP = {
    "1": "Transfer Bank",
    "2": "E-Wallet",
    "3": "Kartu Debit",
    "4": "Gerai/Minimarket",
}

JENIS_DOMPETKU = "DOMPETKU"


# ---------------------------------------------------------------------------
# Tampilan
# ---------------------------------------------------------------------------

def _password_transfer_ok(user_id):
    """True kalau transfer boleh dilanjutkan: password benar, atau pengaturan wajib-password dimatikan."""
    if not PASSWORD_UNTUK_TRANSFER:
        return True
    return minta_password_pengguna(user_id, "mengonfirmasi transfer")


def _error(pesan):
    tampilkan_pesan(pesan, "error")


def _info(pesan):
    tampilkan_pesan(pesan, "info")


def _sukses(pesan):
    tampilkan_pesan(pesan, "success")


# ---------------------------------------------------------------------------
# Akses data yang tahan terhadap JSON tidak lengkap
# ---------------------------------------------------------------------------

def _muat_daftar(file_path):
    data = baca_json(file_path)
    return data if isinstance(data, list) else []


def ambil_akun_aktif(user_id):
    return [
        a for a in _muat_daftar(FILE_AKUN_KEUANGAN)
        if akun_lengkap(a) and a["user_id"] == user_id and a["status"] == "AKTIF"
    ]


def cari_akun_by_id(akun_id):
    """Akun berdasarkan akun_id dari file terbaru; None jika tidak ada atau datanya tidak lengkap."""
    for akun in _muat_daftar(FILE_AKUN_KEUANGAN):
        if akun_lengkap(akun) and akun["akun_id"] == akun_id:
            return akun
    return None


def cari_dompet_utama(user_id):
    """Dompet Utama (jenis DOMPETKU) aktif milik user, atau None. Baris data rusak dilewati."""
    for akun in ambil_akun_aktif(user_id):
        if akun["jenis_akun"] == JENIS_DOMPETKU:
            return akun
    return None


def cari_user(kunci, nilai):
    """Cari user berdasarkan field tertentu, misalnya cari_user("username", "budi")."""
    for user in _muat_daftar(FILE_AKUN_USER):
        if isinstance(user, dict) and user.get(kunci) == nilai:
            return user
    return None


# ---------------------------------------------------------------------------
# Input
# ---------------------------------------------------------------------------

def input_nominal(prompt, minimum=1, maksimum=None):
    """Meminta nominal bulat positif. Mengembalikan None jika user mengosongkan input (batal)."""
    while True:
        teks = ambil_input(prompt).strip().lower()
        if teks == "":
            return None

        # Format Indonesia: titik/koma sebagai pemisah ribuan, boleh diawali "Rp".
        teks = teks.replace("rp", "").replace(".", "").replace(",", "").replace(" ", "")
        if not re.fullmatch(r"[0-9]+", teks):
            _error("Harap masukkan angka yang valid.")
            continue

        nominal = int(teks)
        if nominal < minimum:
            _error(f"Nominal minimal {format_rupiah(minimum)}.")
            continue
        if maksimum is not None and nominal > maksimum:
            _error(f"Nominal maksimal {format_rupiah(maksimum)} per transaksi.")
            continue
        return nominal


def pilih_dari_daftar(daftar_akun, judul):
    """Menampilkan daftar akun beserta saldonya. Mengembalikan dict akun, atau None jika batal."""
    tabel = buat_tabel(judul, ["No", "Nama Akun", "Jenis", "Saldo"], rata_kanan=("Saldo",))
    tabel.show_lines = False
    for i, akun in enumerate(daftar_akun, 1):
        saldo = hitung_saldo_akun(akun["user_id"], akun["akun_id"])
        tambah_baris(tabel, i, akun["nama_akun"], akun["jenis_akun"], format_rupiah(saldo))
    cetak(tabel)

    while True:
        pilihan = ambil_input(f"\nPilih nomor akun (1-{len(daftar_akun)}, Enter untuk batal): ").strip()
        if pilihan == "":
            return None
        if pilihan.isdecimal() and 1 <= int(pilihan) <= len(daftar_akun):
            return daftar_akun[int(pilihan) - 1]
        _error("Nomor tidak valid.")


# ---------------------------------------------------------------------------
# Validasi dan eksekusi (inti keamanan data)
# ---------------------------------------------------------------------------

def validasi_akun(akun_id, pemilik_id, peran, wajib_dompetku=False):
    akun = cari_akun_by_id(akun_id)
    if akun is None:
        return None, f"Akun {peran} tidak ditemukan atau datanya tidak lengkap."
    if akun["user_id"] != pemilik_id:
        return None, f"Akun {peran} bukan milik pengguna yang bersangkutan."
    if akun["status"] != "AKTIF":
        return None, f"Akun {peran} tidak aktif."
    if wajib_dompetku and akun["jenis_akun"] != JENIS_DOMPETKU:
        return None, f"Akun {peran} harus berupa Dompet Utama."
    return akun, None


def _nominal_valid(nominal):
    return isinstance(nominal, int) and not isinstance(nominal, bool) and nominal > 0


def eksekusi_transfer(
    pemilik_sumber, akun_sumber_id, pemilik_tujuan, akun_tujuan_id, nominal,
    kategori, ket_keluar, ket_masuk,
    jenis_keluar=JENIS_TRANSFER_KELUAR, jenis_masuk=JENIS_TRANSFER_MASUK,
    prefix_ref="TRF", tujuan_wajib_dompetku=False,
):
    """Memindahkan dana dari akun sumber ke akun tujuan secara aman."""

    if not _nominal_valid(nominal):
        _error("Nominal tidak valid.")
        return None
    if akun_sumber_id == akun_tujuan_id:
        _error("Akun sumber dan akun tujuan tidak boleh sama.")
        return None

    try:
        with kunci_data():
            sumber, err = validasi_akun(akun_sumber_id, pemilik_sumber, "sumber")
            if err:
                _error(err)
                return None
            tujuan, err = validasi_akun(akun_tujuan_id, pemilik_tujuan, "tujuan", tujuan_wajib_dompetku)
            if err:
                _error(err)
                return None

            saldo = hitung_saldo_akun(pemilik_sumber, akun_sumber_id)
            if nominal > saldo:
                _error(f"Saldo tidak mencukupi! (Kurang {format_rupiah(nominal - saldo)})")
                return None

            referensi_id = f"{prefix_ref}-" + str(uuid.uuid4())[:8]
            mutasi_keluar = buat_mutasi(
                pemilik_sumber, sumber["akun_id"], jenis_keluar,
                kategori, nominal, ket_keluar, referensi_id=referensi_id
            )
            mutasi_masuk = buat_mutasi(
                pemilik_tujuan, tujuan["akun_id"], jenis_masuk,
                kategori, nominal, ket_masuk, referensi_id=referensi_id
            )
            simpan_mutasi([mutasi_keluar, mutasi_masuk])
    except Exception as e:
        _error(f"Transaksi gagal dan tidak ada dana yang berpindah. Penyebab: {e}")
        return None

    return referensi_id


def eksekusi_topup_eksternal(user_id, akun_dompet_id, nominal, metode):
    """Top-up dari luar aplikasi (simulasi): hanya mutasi masuk ke Dompetku, tidak ada akun yang dikurangi.

    Di aplikasi nyata, bagian ini menunggu konfirmasi payment gateway. Mengembalikan referensi_id atau None.
    """
    if not _nominal_valid(nominal):
        _error("Nominal tidak valid.")
        return None

    try:
        with kunci_data():
            dompet, err = validasi_akun(akun_dompet_id, user_id, "Dompetku", wajib_dompetku=True)
            if err:
                _error(err)
                return None

            referensi_id = "TOP-" + str(uuid.uuid4())[:8]
            mutasi = buat_mutasi(
                user_id, dompet["akun_id"], JENIS_TOPUP_MASUK, "Top-up", nominal,
                f"Top-up via {metode}", referensi_id=referensi_id
            )
            simpan_mutasi([mutasi])
    except Exception as e:
        _error(f"Top-up gagal dan saldo tidak berubah. Penyebab: {e}")
        return None

    return referensi_id


# ---------------------------------------------------------------------------
# 1. Top-up
# ---------------------------------------------------------------------------

def topup(user_id):
    """Top-up Dompetku.

    - Dari akun keuangan sendiri (Bank/E-Wallet/Tunai/dll yang tercatat): saldo akun sumber
      berkurang (TOPUP_KELUAR) dan saldo Dompetku bertambah (TOPUP_MASUK).
    - Dari luar aplikasi (simulasi): hanya TOPUP_MASUK karena tidak ada akun sumber yang dilacak.
    """
    tampilkan_judul("Top-up Dompetku", batal=True)

    dompet = cari_dompet_utama(user_id)
    if not dompet:
        _error("Akun Dompet Utama yang aktif tidak ditemukan.")
        return

    saldo_awal = hitung_saldo_akun(user_id, dompet["akun_id"])
    tampilkan_detail("Akun Tujuan", [
        ("Akun", dompet["nama_akun"]),
        ("Saldo saat ini", format_rupiah(saldo_awal)),
    ])

    akun_sendiri = [a for a in ambil_akun_aktif(user_id) if a["jenis_akun"] != JENIS_DOMPETKU]

    if akun_sendiri:
        pilihan = pilih_opsi(
            "SUMBER DANA",
            [("1", "Dari akun saya", "Saldo akun sumber berkurang"),
             ("2", "Dari luar aplikasi", "Simulasi, tidak ada akun yang dikurangi")],
            pesan="Pilih sumber dana"
        )
        if pilihan is None:
            return
    else:
        # Belum punya akun lain: tidak ada yang perlu dipilih.
        pilihan = "2"
        _info("Sumber dana: dari luar aplikasi (simulasi), karena kamu belum punya akun lain.")

    # --- Top-up dari akun sendiri ---
    if pilihan == "1":
        sumber = pilih_dari_daftar(akun_sendiri, "Pilih Akun Sumber")
        if sumber is None:
            _info("Top-up dibatalkan.")
            return

        saldo_sumber = hitung_saldo_akun(user_id, sumber["akun_id"])
        if saldo_sumber < MIN_TOPUP:
            _error(f"Saldo akun '{sumber['nama_akun']}' ({format_rupiah(saldo_sumber)}) "
                   f"kurang dari minimal top-up {format_rupiah(MIN_TOPUP)}.")
            return

        while True:
            nominal = input_nominal(
                f"\nMasukkan nominal top-up (min {format_rupiah(MIN_TOPUP)}, Enter untuk batal): Rp",
                MIN_TOPUP, MAX_TOPUP
            )
            if nominal is None:
                _info("Top-up dibatalkan.")
                return
            if nominal > saldo_sumber:
                _error(f"Saldo tidak mencukupi! (Kurang {format_rupiah(nominal - saldo_sumber)})")
                continue
            break

        tampilkan_detail("Konfirmasi Top-up", [
            ("Dari akun", sumber["nama_akun"]),
            ("Ke akun", dompet["nama_akun"]),
            ("Nominal", format_rupiah(nominal)),
            ("Saldo sumber", f"{format_rupiah(saldo_sumber)} {panah()} {format_rupiah(saldo_sumber - nominal)}"),
            ("Saldo Dompetku", f"{format_rupiah(saldo_awal)} {panah()} {format_rupiah(saldo_awal + nominal)}"),
        ], warna="yellow")
        if not konfirmasi("Lanjutkan top-up?"):
            _info("Top-up dibatalkan.")
            return

        referensi_id = eksekusi_transfer(
            user_id, sumber["akun_id"], user_id, dompet["akun_id"], nominal,
            "Top-up",
            f"Top-up ke {dompet['nama_akun']}",
            f"Top-up dari {sumber['nama_akun']}",
            jenis_keluar=JENIS_TOPUP_KELUAR, jenis_masuk=JENIS_TOPUP_MASUK,
            prefix_ref="TOP", tujuan_wajib_dompetku=True,
        )
        if referensi_id is None:
            return

        tampilkan_detail("Top-up Berhasil", [
            ("Referensi", referensi_id),
            ("Nominal", format_rupiah(nominal)),
            (f"Saldo {sumber['nama_akun']}", format_rupiah(hitung_saldo_akun(user_id, sumber["akun_id"]))),
            (f"Saldo {dompet['nama_akun']}", format_rupiah(hitung_saldo_akun(user_id, dompet["akun_id"]))),
        ], warna="green")
        return

    # --- Top-up dari luar aplikasi (simulasi) ---
    metode = pilih_opsi("METODE TOP-UP", list(METODE_TOPUP.values()), pesan="Pilih metode")
    if metode is None:
        return

    nominal = input_nominal(
        f"\nMasukkan nominal top-up (min {format_rupiah(MIN_TOPUP)}, Enter untuk batal): Rp",
        MIN_TOPUP, MAX_TOPUP
    )
    if nominal is None:
        _info("Top-up dibatalkan.")
        return

    tampilkan_detail("Konfirmasi Top-up", [
        ("Metode", f"{metode} (simulasi)"),
        ("Nominal", format_rupiah(nominal)),
        ("Saldo Dompetku", f"{format_rupiah(saldo_awal)} {panah()} {format_rupiah(saldo_awal + nominal)}"),
    ], warna="yellow")
    if not konfirmasi("Lanjutkan top-up?"):
        _info("Top-up dibatalkan.")
        return

    referensi_id = eksekusi_topup_eksternal(user_id, dompet["akun_id"], nominal, metode)
    if referensi_id is None:
        return

    tampilkan_detail("Top-up Berhasil", [
        ("Referensi", referensi_id),
        ("Nominal", format_rupiah(nominal)),
        (f"Saldo {dompet['nama_akun']}", format_rupiah(hitung_saldo_akun(user_id, dompet["akun_id"]))),
    ], warna="green")


# ---------------------------------------------------------------------------
# 2. Transfer antar akun sendiri
# ---------------------------------------------------------------------------

def transfer_antar_akun(user_id):
    """Memindahkan dana antar dua akun keuangan milik user yang sama."""
    tampilkan_judul("Transfer Antar Akun Sendiri", batal=True)

    akun_aktif = ambil_akun_aktif(user_id)
    if len(akun_aktif) < 2:
        _info("Transfer antar akun membutuhkan minimal 2 akun aktif, sedangkan kamu baru punya "
              f"{len(akun_aktif)}.")
        if not konfirmasi("Buat akun baru sekarang?"):
            _info("Transfer dibatalkan.")
            return
        tambah_akun_keuangan(user_id)
        akun_aktif = ambil_akun_aktif(user_id)
        if len(akun_aktif) < 2:
            _info("Akun belum cukup untuk transfer. Silakan coba lagi setelah menambah akun.")
            return
        tampilkan_judul("Transfer Antar Akun Sendiri", batal=True)

    sumber = pilih_dari_daftar(akun_aktif, "Pilih Akun Sumber")
    if sumber is None:
        _info("Transfer dibatalkan.")
        return

    saldo_sumber = hitung_saldo_akun(user_id, sumber["akun_id"])
    if saldo_sumber <= 0:
        _error(f"Saldo akun '{sumber['nama_akun']}' kosong.")
        return

    kandidat_tujuan = [a for a in akun_aktif if a["akun_id"] != sumber["akun_id"]]
    tujuan = pilih_dari_daftar(kandidat_tujuan, "Pilih Akun Tujuan")
    if tujuan is None:
        _info("Transfer dibatalkan.")
        return

    _info(f"Saldo {sumber['nama_akun']}: {format_rupiah(saldo_sumber)}")
    while True:
        nominal = input_nominal("Masukkan nominal transfer (Enter untuk batal): Rp")
        if nominal is None:
            _info("Transfer dibatalkan.")
            return
        if nominal > saldo_sumber:
            _error(f"Saldo tidak mencukupi! (Kurang {format_rupiah(nominal - saldo_sumber)})")
            continue
        break

    catatan = ambil_input("Catatan (Opsional): ").strip()

    tampilkan_detail("Konfirmasi Transfer", [
        ("Dari akun", sumber["nama_akun"]),
        ("Ke akun", tujuan["nama_akun"]),
        ("Nominal", format_rupiah(nominal)),
        ("Catatan", catatan or "-"),
    ], warna="yellow")
    if not konfirmasi("Lanjutkan transfer?"):
        _info("Transfer dibatalkan.")
        return
    if not _password_transfer_ok(user_id):
        _info("Transfer dibatalkan, tidak ada dana yang berpindah.")
        return

    ket_keluar = f"Transfer ke {tujuan['nama_akun']}"
    ket_masuk = f"Transfer dari {sumber['nama_akun']}"
    if catatan:
        ket_keluar += f" - {catatan}"
        ket_masuk += f" - {catatan}"

    referensi_id = eksekusi_transfer(
        user_id, sumber["akun_id"], user_id, tujuan["akun_id"], nominal,
        "Transfer Antar Akun", ket_keluar, ket_masuk
    )
    if referensi_id is None:
        return

    # Kedua akun milik sendiri, jadi menampilkan kedua saldo aman.
    tampilkan_detail("Transfer Berhasil", [
        ("Referensi", referensi_id),
        ("Nominal", format_rupiah(nominal)),
        (f"Saldo {sumber['nama_akun']}", format_rupiah(hitung_saldo_akun(user_id, sumber["akun_id"]))),
        (f"Saldo {tujuan['nama_akun']}", format_rupiah(hitung_saldo_akun(user_id, tujuan["akun_id"]))),
    ], warna="green")


# ---------------------------------------------------------------------------
# 3. Transfer ke user lain (via username)
# ---------------------------------------------------------------------------

def transfer_ke_user(user_id):
    """Transfer ke user lain lewat username. Dana masuk ke Dompet Utama penerima."""
    tampilkan_judul("Kirim ke User Lain", batal=True)

    pengirim = cari_user("user_id", user_id)
    if not pengirim:
        _error("Data pengirim tidak ditemukan.")
        return

    akun_aktif = ambil_akun_aktif(user_id)
    if not akun_aktif:
        _error("Anda belum memiliki akun keuangan yang aktif.")
        return

    # --- Cari penerima ---
    username = ambil_input("Masukkan username penerima (Enter untuk batal): ").strip().lower().lstrip("@")
    if username == "":
        _info("Transfer dibatalkan.")
        return
    if not re.fullmatch(r"[a-z0-9_]+", username):
        _error("Format username tidak valid.")
        return
    if username == pengirim.get("username"):
        _error("Tidak bisa transfer ke diri sendiri. Gunakan menu Transfer Antar Akun Sendiri.")
        return

    penerima = cari_user("username", username)
    if not penerima or "user_id" not in penerima:
        _error("Username tidak ditemukan.")
        return

    dompet_penerima = cari_dompet_utama(penerima["user_id"])
    if not dompet_penerima:
        _error("Penerima saat ini belum dapat menerima transfer.")
        return

    nama_penerima = penerima.get("nama", username)
    nama_pengirim = pengirim.get("nama", pengirim.get("username", "pengguna"))
    _info(f"Penerima ditemukan: {nama_penerima} (@{username})")

    # --- Pilih akun sumber & nominal ---
    sumber = pilih_dari_daftar(akun_aktif, "Pilih Akun Sumber")
    if sumber is None:
        _info("Transfer dibatalkan.")
        return

    saldo_sumber = hitung_saldo_akun(user_id, sumber["akun_id"])
    if saldo_sumber < MIN_TRANSFER_USER:
        _error(f"Saldo tidak mencukupi. Minimal transfer {format_rupiah(MIN_TRANSFER_USER)}.")
        return

    _info(f"Saldo {sumber['nama_akun']}: {format_rupiah(saldo_sumber)}")
    while True:
        nominal = input_nominal(
            f"Masukkan nominal transfer (min {format_rupiah(MIN_TRANSFER_USER)}, Enter untuk batal): Rp",
            MIN_TRANSFER_USER, MAX_TRANSFER_USER
        )
        if nominal is None:
            _info("Transfer dibatalkan.")
            return
        if nominal > saldo_sumber:
            _error(f"Saldo tidak mencukupi! (Kurang {format_rupiah(nominal - saldo_sumber)})")
            continue
        break

    catatan = ambil_input("Catatan (Opsional): ").strip()

    # --- Konfirmasi ---
    tampilkan_detail("Konfirmasi Transfer", [
        ("Penerima", f"{nama_penerima} (@{username})"),
        ("Dari akun", sumber["nama_akun"]),
        ("Nominal", format_rupiah(nominal)),
        ("Catatan", catatan or "-"),
        ("Saldo setelah", format_rupiah(saldo_sumber - nominal)),
    ], warna="yellow")
    if not konfirmasi("Lanjutkan transfer?"):
        _info("Transfer dibatalkan.")
        return
    if not _password_transfer_ok(user_id):
        _info("Transfer dibatalkan, tidak ada dana yang berpindah.")
        return

    ket_keluar = f"Transfer ke {nama_penerima} (@{username})"
    ket_masuk = f"Transfer dari {nama_pengirim} (@{pengirim.get('username', '-')})"
    if catatan:
        ket_keluar += f" - {catatan}"
        ket_masuk += f" - {catatan}"

    referensi_id = eksekusi_transfer(
        user_id, sumber["akun_id"], penerima["user_id"], dompet_penerima["akun_id"], nominal,
        "Transfer User", ket_keluar, ket_masuk,
        tujuan_wajib_dompetku=True,
    )
    if referensi_id is None:
        return


    tampilkan_detail("Transfer Berhasil", [
        ("Referensi", referensi_id),
        ("Penerima", f"@{username}"),
        ("Nominal", format_rupiah(nominal)),
        (f"Saldo {sumber['nama_akun']}", format_rupiah(hitung_saldo_akun(user_id, sumber["akun_id"]))),
    ], warna="green")
