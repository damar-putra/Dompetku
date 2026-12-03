import re
import uuid
import datetime
from utils.storage import baca_json, simpan_json
from config.settings import FILE_AKUN_USER, FILE_AKUN_KEUANGAN, FILE_TRANSAKSI
from modules.transaksi import buat_id_transaksi, hitung_saldo_akun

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


# ---------------------------------------------------------------------------
# Fungsi bantu
# ---------------------------------------------------------------------------

def format_rupiah(angka):
    return f"Rp{angka:,}".replace(",", ".")


def input_nominal(prompt, minimum=1, maksimum=None):
    """Meminta nominal bulat positif. Mengembalikan None jika user mengosongkan input (batal)."""
    while True:
        teks = input(prompt).strip().lower()
        if teks == "":
            return None

        # Format Indonesia: titik/koma sebagai pemisah ribuan, boleh diawali "Rp".
        teks = teks.replace("rp", "").replace(".", "").replace(",", "").replace(" ", "")
        if not re.fullmatch(r"[0-9]+", teks):
            print(">> Error: Harap masukkan angka yang valid.")
            continue

        nominal = int(teks)
        if nominal < minimum:
            print(f">> Error: Nominal minimal {format_rupiah(minimum)}.")
            continue
        if maksimum is not None and nominal > maksimum:
            print(f">> Error: Nominal maksimal {format_rupiah(maksimum)} per transaksi.")
            continue
        return nominal


def konfirmasi(pesan):
    jawaban = input(f"{pesan} (y/n): ").strip().lower()
    return jawaban in ("y", "ya")


def ambil_akun_aktif(user_id):
    data_akun = baca_json(FILE_AKUN_KEUANGAN)
    return [a for a in data_akun if a["user_id"] == user_id and a["status"] == "AKTIF"]


def cari_dompet_utama(user_id):
    """Dompet Utama (jenis DOMPETKU) aktif milik user, atau None."""
    for akun in baca_json(FILE_AKUN_KEUANGAN):
        if (akun["user_id"] == user_id
                and akun["jenis_akun"] == "DOMPETKU"
                and akun["status"] == "AKTIF"):
            return akun
    return None


def cari_user(kunci, nilai):
    """Cari user berdasarkan field tertentu, misalnya cari_user("username", "budi")."""
    for user in baca_json(FILE_AKUN_USER):
        if user.get(kunci) == nilai:
            return user
    return None


def pilih_dari_daftar(daftar_akun, judul):
    """Menampilkan daftar akun beserta saldonya. Mengembalikan dict akun, atau None jika batal."""
    print(f"\n--- {judul} ---")
    for i, akun in enumerate(daftar_akun, 1):
        saldo = hitung_saldo_akun(akun["user_id"], akun["akun_id"])
        print(f"{i}. {akun['nama_akun']} ({akun['jenis_akun']}) - Saldo: {format_rupiah(saldo)}")

    while True:
        pilihan = input(f"Pilih nomor akun (1-{len(daftar_akun)}, Enter untuk batal): ").strip()
        if pilihan == "":
            return None
        if pilihan.isdecimal() and 1 <= int(pilihan) <= len(daftar_akun):
            return daftar_akun[int(pilihan) - 1]
        print(">> Error: Nomor tidak valid.")


def buat_mutasi(user_id, akun_id, jenis, kategori, nominal, keterangan, waktu, referensi_id=None):
    """Membentuk satu baris transaksi dengan skema yang sama seperti transaksi.py."""
    mutasi = {
        "transaksi_id": buat_id_transaksi(),
        "user_id": user_id,
        "akun_id": akun_id,
        "jenis": jenis,
        "kategori": kategori,
        "nominal": nominal,
        "keterangan": keterangan,
        "tanggal": waktu,
    }
    if referensi_id:
        mutasi["referensi_id"] = referensi_id
    return mutasi


def simpan_mutasi(daftar_mutasi):
    """Menyimpan satu atau beberapa mutasi sekaligus dalam SATU kali tulis file."""
    data_transaksi = baca_json(FILE_TRANSAKSI)
    data_transaksi.extend(daftar_mutasi)
    simpan_json(FILE_TRANSAKSI, data_transaksi)


def eksekusi_transfer(sumber, tujuan, nominal, kategori, ket_keluar, ket_masuk):
    """Memindahkan dana dari akun sumber ke akun tujuan.

    Saldo dicek ulang tepat sebelum menyimpan. Mengembalikan referensi_id jika
    berhasil, atau None jika gagal.
    """
    if sumber["akun_id"] == tujuan["akun_id"]:
        print(">> Error: Akun sumber dan akun tujuan tidak boleh sama.")
        return None

    saldo = hitung_saldo_akun(sumber["user_id"], sumber["akun_id"])
    if nominal > saldo:
        print(f">> Error: Saldo tidak mencukupi! (Kurang {format_rupiah(nominal - saldo)})")
        return None

    waktu = datetime.datetime.now().isoformat()
    referensi_id = "TRF-" + str(uuid.uuid4())[:8]

    mutasi_keluar = buat_mutasi(
        sumber["user_id"], sumber["akun_id"], "TRANSFER_KELUAR",
        kategori, nominal, ket_keluar, waktu, referensi_id
    )
    mutasi_masuk = buat_mutasi(
        tujuan["user_id"], tujuan["akun_id"], "TRANSFER_MASUK",
        kategori, nominal, ket_masuk, waktu, referensi_id
    )
    simpan_mutasi([mutasi_keluar, mutasi_masuk])
    return referensi_id


# ---------------------------------------------------------------------------
# 1. Top-up
# ---------------------------------------------------------------------------

def topup(user_id):
    """Top-up saldo ke Dompet Utama (simulasi pembayaran)."""
    print("\n=== Top-up Dompetku ===")

    dompet = cari_dompet_utama(user_id)
    if not dompet:
        print(">> Error: Akun Dompet Utama yang aktif tidak ditemukan.")
        return

    saldo_awal = hitung_saldo_akun(user_id, dompet["akun_id"])
    print(f"Akun tujuan    : {dompet['nama_akun']}")
    print(f"Saldo saat ini : {format_rupiah(saldo_awal)}")

    print("\nMetode Top-up:")
    for kode, nama in METODE_TOPUP.items():
        print(f"{kode}. {nama}")

    while True:
        pilihan = input("Pilih metode (Enter untuk batal): ").strip()
        if pilihan == "":
            print("[INFO] Top-up dibatalkan.")
            return
        if pilihan in METODE_TOPUP:
            metode = METODE_TOPUP[pilihan]
            break
        print(">> Error: Metode tidak valid.")

    nominal = input_nominal(
        f"\nMasukkan nominal top-up (min {format_rupiah(MIN_TOPUP)}, Enter untuk batal): Rp",
        MIN_TOPUP, MAX_TOPUP
    )
    if nominal is None:
        print("[INFO] Top-up dibatalkan.")
        return

    print("\n--- Konfirmasi Top-up ---")
    print(f"Metode         : {metode}")
    print(f"Nominal        : {format_rupiah(nominal)}")
    print(f"Saldo setelah  : {format_rupiah(saldo_awal + nominal)}")
    if not konfirmasi("Lanjutkan top-up?"):
        print("[INFO] Top-up dibatalkan.")
        return

    # SIMULASI: di aplikasi nyata, bagian ini menunggu konfirmasi dari payment gateway.
    mutasi = buat_mutasi(
        user_id, dompet["akun_id"], "TOPUP", "Top-up", nominal,
        f"Top-up via {metode}", datetime.datetime.now().isoformat()
    )
    simpan_mutasi([mutasi])

    saldo_baru = hitung_saldo_akun(user_id, dompet["akun_id"])
    print(f"\n[INFO] Top-up {format_rupiah(nominal)} berhasil! (ID: {mutasi['transaksi_id']})")
    print(f"[INFO] Saldo {dompet['nama_akun']} sekarang: {format_rupiah(saldo_baru)}")


# ---------------------------------------------------------------------------
# 2. Transfer antar akun sendiri
# ---------------------------------------------------------------------------

def transfer_antar_akun(user_id):
    """Memindahkan dana antar dua akun keuangan milik user yang sama."""
    print("\n=== Transfer Antar Akun Sendiri ===")

    akun_aktif = ambil_akun_aktif(user_id)
    if len(akun_aktif) < 2:
        print(">> Error: Anda membutuhkan minimal 2 akun keuangan aktif untuk transfer antar akun.")
        print(">> Silakan tambah akun keuangan terlebih dahulu.")
        return

    sumber = pilih_dari_daftar(akun_aktif, "Pilih Akun Sumber")
    if sumber is None:
        print("[INFO] Transfer dibatalkan.")
        return

    saldo_sumber = hitung_saldo_akun(user_id, sumber["akun_id"])
    if saldo_sumber <= 0:
        print(f">> Error: Saldo akun '{sumber['nama_akun']}' kosong.")
        return

    kandidat_tujuan = [a for a in akun_aktif if a["akun_id"] != sumber["akun_id"]]
    tujuan = pilih_dari_daftar(kandidat_tujuan, "Pilih Akun Tujuan")
    if tujuan is None:
        print("[INFO] Transfer dibatalkan.")
        return

    print(f"\n(Saldo {sumber['nama_akun']}: {format_rupiah(saldo_sumber)})")
    while True:
        nominal = input_nominal("Masukkan nominal transfer (Enter untuk batal): Rp")
        if nominal is None:
            print("[INFO] Transfer dibatalkan.")
            return
        if nominal > saldo_sumber:
            print(f">> Error: Saldo tidak mencukupi! (Kurang {format_rupiah(nominal - saldo_sumber)})")
            continue
        break

    catatan = input("Catatan (Opsional): ").strip()

    print("\n--- Konfirmasi Transfer ---")
    print(f"Dari akun      : {sumber['nama_akun']}")
    print(f"Ke akun        : {tujuan['nama_akun']}")
    print(f"Nominal        : {format_rupiah(nominal)}")
    print(f"Catatan        : {catatan or '-'}")
    if not konfirmasi("Lanjutkan transfer?"):
        print("[INFO] Transfer dibatalkan.")
        return

    ket_keluar = f"Transfer ke {tujuan['nama_akun']}"
    ket_masuk = f"Transfer dari {sumber['nama_akun']}"
    if catatan:
        ket_keluar += f" - {catatan}"
        ket_masuk += f" - {catatan}"

    referensi_id = eksekusi_transfer(
        sumber, tujuan, nominal, "Transfer Antar Akun", ket_keluar, ket_masuk
    )
    if referensi_id is None:
        return

    print(f"\n[INFO] Transfer {format_rupiah(nominal)} berhasil! (Ref: {referensi_id})")
    print(f"[INFO] Saldo {sumber['nama_akun']}: {format_rupiah(hitung_saldo_akun(user_id, sumber['akun_id']))}")
    print(f"[INFO] Saldo {tujuan['nama_akun']}: {format_rupiah(hitung_saldo_akun(user_id, tujuan['akun_id']))}")


# ---------------------------------------------------------------------------
# 3. Transfer ke user lain (via username)
# ---------------------------------------------------------------------------

def transfer_ke_user(user_id):
    """Transfer ke user lain lewat username. Dana masuk ke Dompet Utama penerima."""
    print("\n=== Transfer ke User Lain ===")

    pengirim = cari_user("user_id", user_id)
    if not pengirim:
        print(">> Error: Data pengirim tidak ditemukan.")
        return

    akun_aktif = ambil_akun_aktif(user_id)
    if not akun_aktif:
        print(">> Error: Anda belum memiliki akun keuangan yang aktif.")
        return

    # --- Cari penerima ---
    username = input("Masukkan username penerima (Enter untuk batal): ").strip().lower().lstrip("@")
    if username == "":
        print("[INFO] Transfer dibatalkan.")
        return
    if not re.fullmatch(r"[a-z0-9_]+", username):
        print(">> Error: Format username tidak valid.")
        return
    if username == pengirim["username"]:
        print(">> Error: Tidak bisa transfer ke diri sendiri. Gunakan menu Transfer Antar Akun Sendiri.")
        return

    penerima = cari_user("username", username)
    if not penerima:
        print(">> Error: Username tidak ditemukan.")
        return

    dompet_penerima = cari_dompet_utama(penerima["user_id"])
    if not dompet_penerima:
        print(">> Error: Penerima saat ini belum dapat menerima transfer.")
        return

    print(f"\n[INFO] Penerima ditemukan: {penerima['nama']} (@{penerima['username']})")

    # --- Pilih akun sumber & nominal ---
    sumber = pilih_dari_daftar(akun_aktif, "Pilih Akun Sumber")
    if sumber is None:
        print("[INFO] Transfer dibatalkan.")
        return

    saldo_sumber = hitung_saldo_akun(user_id, sumber["akun_id"])
    if saldo_sumber < MIN_TRANSFER_USER:
        print(f">> Error: Saldo tidak mencukupi. Minimal transfer {format_rupiah(MIN_TRANSFER_USER)}.")
        return

    print(f"\n(Saldo {sumber['nama_akun']}: {format_rupiah(saldo_sumber)})")
    while True:
        nominal = input_nominal(
            f"Masukkan nominal transfer (min {format_rupiah(MIN_TRANSFER_USER)}, Enter untuk batal): Rp",
            MIN_TRANSFER_USER, MAX_TRANSFER_USER
        )
        if nominal is None:
            print("[INFO] Transfer dibatalkan.")
            return
        if nominal > saldo_sumber:
            print(f">> Error: Saldo tidak mencukupi! (Kurang {format_rupiah(nominal - saldo_sumber)})")
            continue
        break

    catatan = input("Catatan (Opsional): ").strip()

    # --- Konfirmasi ---
    print("\n--- Konfirmasi Transfer ---")
    print(f"Penerima       : {penerima['nama']} (@{penerima['username']})")
    print(f"Dari akun      : {sumber['nama_akun']}")
    print(f"Nominal        : {format_rupiah(nominal)}")
    print(f"Catatan        : {catatan or '-'}")
    print(f"Saldo setelah  : {format_rupiah(saldo_sumber - nominal)}")
    if not konfirmasi("Lanjutkan transfer?"):
        print("[INFO] Transfer dibatalkan.")
        return

    ket_keluar = f"Transfer ke {penerima['nama']} (@{penerima['username']})"
    ket_masuk = f"Transfer dari {pengirim['nama']} (@{pengirim['username']})"
    if catatan:
        ket_keluar += f" - {catatan}"
        ket_masuk += f" - {catatan}"

    referensi_id = eksekusi_transfer(
        sumber, dompet_penerima, nominal, "Transfer User", ket_keluar, ket_masuk
    )
    if referensi_id is None:
        return

    print(f"\n[INFO] Transfer {format_rupiah(nominal)} ke @{penerima['username']} berhasil! (Ref: {referensi_id})")
    print(f"[INFO] Saldo {sumber['nama_akun']}: {format_rupiah(hitung_saldo_akun(user_id, sumber['akun_id']))}")