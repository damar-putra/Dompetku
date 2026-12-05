import re
import uuid
from utils.storage import baca_json
from utils.formatter import console, tampilkan_header, tampilkan_pesan, buat_tabel
from config.settings import FILE_AKUN_USER, FILE_AKUN_KEUANGAN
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
        teks = input(prompt).strip().lower()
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


def konfirmasi(pesan):
    jawaban = input(f"{pesan} (y/n): ").strip().lower()
    return jawaban in ("y", "ya")


def pilih_dari_daftar(daftar_akun, judul):
    """Menampilkan daftar akun beserta saldonya. Mengembalikan dict akun, atau None jika batal."""
    tabel = buat_tabel(judul, ["No", "Nama Akun", "Jenis", "Saldo"])
    for i, akun in enumerate(daftar_akun, 1):
        saldo = hitung_saldo_akun(akun["user_id"], akun["akun_id"])
        tabel.add_row(str(i), str(akun["nama_akun"]), str(akun["jenis_akun"]), format_rupiah(saldo))
    console.print(tabel)

    while True:
        pilihan = input(f"Pilih nomor akun (1-{len(daftar_akun)}, Enter untuk batal): ").strip()
        if pilihan == "":
            return None
        if pilihan.isdecimal() and 1 <= int(pilihan) <= len(daftar_akun):
            return daftar_akun[int(pilihan) - 1]
        _error("Nomor tidak valid.")


# ---------------------------------------------------------------------------
# Validasi dan eksekusi (inti keamanan data)
# ---------------------------------------------------------------------------

def validasi_akun(akun_id, pemilik_id, peran, wajib_dompetku=False):
    """Memeriksa akun dari file terbaru: ada, lengkap, milik `pemilik_id`, aktif (dan Dompet Utama bila diminta).

    Mengembalikan (akun, None) jika valid, atau (None, pesan_error).
    """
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
    """Memindahkan dana dari akun sumber ke akun tujuan secara aman.

    Sebelum menyimpan (di dalam kunci data) fungsi ini memastikan:
      - nominal bulat positif dan akun sumber != akun tujuan,
      - akun sumber DAN akun tujuan ada, lengkap, aktif, dan milik pemilik yang benar,
      - saldo akun sumber (dihitung ulang dari file) mencukupi.
    Kedua mutasi disimpan dalam satu kali tulis; jika gagal, tidak ada yang tersimpan.

    Mengembalikan referensi_id jika berhasil, atau None jika gagal (pesan error sudah ditampilkan).
    """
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
    tampilkan_header("TOP-UP DOMPETKU")

    dompet = cari_dompet_utama(user_id)
    if not dompet:
        _error("Akun Dompet Utama yang aktif tidak ditemukan.")
        return

    saldo_awal = hitung_saldo_akun(user_id, dompet["akun_id"])
    print(f"Akun tujuan    : {dompet['nama_akun']}")
    print(f"Saldo saat ini : {format_rupiah(saldo_awal)}")

    akun_sendiri = [a for a in ambil_akun_aktif(user_id) if a["jenis_akun"] != JENIS_DOMPETKU]

    print("\nSumber dana top-up:")
    if akun_sendiri:
        print("1. Dari akun keuangan saya (saldo akun sumber akan berkurang)")
    print("2. Dari luar aplikasi (simulasi, tidak ada akun yang dikurangi)")

    while True:
        pilihan = input("Pilih sumber dana (Enter untuk batal): ").strip()
        if pilihan == "":
            _info("Top-up dibatalkan.")
            return
        if pilihan == "2" or (pilihan == "1" and akun_sendiri):
            break
        _error("Pilihan tidak valid.")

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

        print("\n--- Konfirmasi Top-up ---")
        print(f"Dari akun      : {sumber['nama_akun']}")
        print(f"Ke akun        : {dompet['nama_akun']}")
        print(f"Nominal        : {format_rupiah(nominal)}")
        print(f"Saldo sumber   : {format_rupiah(saldo_sumber)} -> {format_rupiah(saldo_sumber - nominal)}")
        print(f"Saldo Dompetku : {format_rupiah(saldo_awal)} -> {format_rupiah(saldo_awal + nominal)}")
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

        _sukses(
            f"Top-up {format_rupiah(nominal)} berhasil! (Ref: {referensi_id})\n"
            f"Saldo {sumber['nama_akun']}: {format_rupiah(hitung_saldo_akun(user_id, sumber['akun_id']))}\n"
            f"Saldo {dompet['nama_akun']}: {format_rupiah(hitung_saldo_akun(user_id, dompet['akun_id']))}"
        )
        return

    # --- Top-up dari luar aplikasi (simulasi) ---
    print("\nMetode Top-up:")
    for kode, nama in METODE_TOPUP.items():
        print(f"{kode}. {nama}")

    while True:
        pilihan_metode = input("Pilih metode (Enter untuk batal): ").strip()
        if pilihan_metode == "":
            _info("Top-up dibatalkan.")
            return
        if pilihan_metode in METODE_TOPUP:
            metode = METODE_TOPUP[pilihan_metode]
            break
        _error("Metode tidak valid.")

    nominal = input_nominal(
        f"\nMasukkan nominal top-up (min {format_rupiah(MIN_TOPUP)}, Enter untuk batal): Rp",
        MIN_TOPUP, MAX_TOPUP
    )
    if nominal is None:
        _info("Top-up dibatalkan.")
        return

    print("\n--- Konfirmasi Top-up ---")
    print(f"Metode         : {metode} (simulasi)")
    print(f"Nominal        : {format_rupiah(nominal)}")
    print(f"Saldo Dompetku : {format_rupiah(saldo_awal)} -> {format_rupiah(saldo_awal + nominal)}")
    if not konfirmasi("Lanjutkan top-up?"):
        _info("Top-up dibatalkan.")
        return

    referensi_id = eksekusi_topup_eksternal(user_id, dompet["akun_id"], nominal, metode)
    if referensi_id is None:
        return

    _sukses(
        f"Top-up {format_rupiah(nominal)} berhasil! (Ref: {referensi_id})\n"
        f"Saldo {dompet['nama_akun']}: {format_rupiah(hitung_saldo_akun(user_id, dompet['akun_id']))}"
    )


# ---------------------------------------------------------------------------
# 2. Transfer antar akun sendiri
# ---------------------------------------------------------------------------

def transfer_antar_akun(user_id):
    """Memindahkan dana antar dua akun keuangan milik user yang sama."""
    tampilkan_header("TRANSFER ANTAR AKUN SENDIRI")

    akun_aktif = ambil_akun_aktif(user_id)
    if len(akun_aktif) < 2:
        _error("Anda membutuhkan minimal 2 akun keuangan aktif untuk transfer antar akun.\n"
               "Silakan tambah akun keuangan terlebih dahulu.")
        return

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

    print(f"\n(Saldo {sumber['nama_akun']}: {format_rupiah(saldo_sumber)})")
    while True:
        nominal = input_nominal("Masukkan nominal transfer (Enter untuk batal): Rp")
        if nominal is None:
            _info("Transfer dibatalkan.")
            return
        if nominal > saldo_sumber:
            _error(f"Saldo tidak mencukupi! (Kurang {format_rupiah(nominal - saldo_sumber)})")
            continue
        break

    catatan = input("Catatan (Opsional): ").strip()

    print("\n--- Konfirmasi Transfer ---")
    print(f"Dari akun      : {sumber['nama_akun']}")
    print(f"Ke akun        : {tujuan['nama_akun']}")
    print(f"Nominal        : {format_rupiah(nominal)}")
    print(f"Catatan        : {catatan or '-'}")
    if not konfirmasi("Lanjutkan transfer?"):
        _info("Transfer dibatalkan.")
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
    _sukses(
        f"Transfer {format_rupiah(nominal)} berhasil! (Ref: {referensi_id})\n"
        f"Saldo {sumber['nama_akun']}: {format_rupiah(hitung_saldo_akun(user_id, sumber['akun_id']))}\n"
        f"Saldo {tujuan['nama_akun']}: {format_rupiah(hitung_saldo_akun(user_id, tujuan['akun_id']))}"
    )


# ---------------------------------------------------------------------------
# 3. Transfer ke user lain (via username)
# ---------------------------------------------------------------------------

def transfer_ke_user(user_id):
    """Transfer ke user lain lewat username. Dana masuk ke Dompet Utama penerima."""
    tampilkan_header("TRANSFER KE USER LAIN")

    pengirim = cari_user("user_id", user_id)
    if not pengirim:
        _error("Data pengirim tidak ditemukan.")
        return

    akun_aktif = ambil_akun_aktif(user_id)
    if not akun_aktif:
        _error("Anda belum memiliki akun keuangan yang aktif.")
        return

    # --- Cari penerima ---
    username = input("Masukkan username penerima (Enter untuk batal): ").strip().lower().lstrip("@")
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

    print(f"\n(Saldo {sumber['nama_akun']}: {format_rupiah(saldo_sumber)})")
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

    catatan = input("Catatan (Opsional): ").strip()

    # --- Konfirmasi ---
    print("\n--- Konfirmasi Transfer ---")
    print(f"Penerima       : {nama_penerima} (@{username})")
    print(f"Dari akun      : {sumber['nama_akun']}")
    print(f"Nominal        : {format_rupiah(nominal)}")
    print(f"Catatan        : {catatan or '-'}")
    print(f"Saldo setelah  : {format_rupiah(saldo_sumber - nominal)}")
    if not konfirmasi("Lanjutkan transfer?"):
        _info("Transfer dibatalkan.")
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

    # Sengaja TIDAK menampilkan saldo Dompetku penerima: itu data pribadi user lain.
    # Pengirim cukup tahu bahwa dana sudah masuk; penerima melihat saldonya sendiri.
    _sukses(
        f"Transfer {format_rupiah(nominal)} ke @{username} berhasil! (Ref: {referensi_id})\n"
        f"Dana telah masuk ke Dompetku @{username}.\n"
        f"Saldo {sumber['nama_akun']}: {format_rupiah(hitung_saldo_akun(user_id, sumber['akun_id']))}"
    )