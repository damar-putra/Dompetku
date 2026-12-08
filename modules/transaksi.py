import os
import time
import uuid
import datetime
from contextlib import contextmanager
from utils.storage import baca_json, simpan_json
from utils.formatter import (
    ambil_input,
    berwarna,
    buat_tabel,
    cetak,
    format_rupiah,
    konfirmasi,
    tambah_baris,
    tampilkan_detail,
    tampilkan_judul,
    tampilkan_pesan,
)
from config.settings import BATAS_RIWAYAT, DATA_DIR, FILE_TRANSAKSI, FILE_AKUN_KEUANGAN

# --- Kunci data antar-proses -------------------------------------------------

FILE_KUNCI = os.path.join(DATA_DIR, ".dompetku.lock")
_kedalaman_kunci = 0


@contextmanager
def kunci_data(timeout=5.0, usia_basi=30.0):
    """Kunci eksklusif untuk blok baca-cek-tulis data.

    Contoh:
        with kunci_data():
            saldo = hitung_saldo_akun(...)
            ...cek saldo, lalu simpan mutasi...

    - Aman dipanggil bersarang (kunci yang sama dipakai ulang di proses yang sama).
    - Kunci yang tertinggal lebih dari `usia_basi` detik (misalnya karena crash) dianggap basi
      dan diambil alih.
    - Melempar TimeoutError jika kunci tidak didapat dalam `timeout` detik.
    """
    global _kedalaman_kunci

    if _kedalaman_kunci > 0:
        _kedalaman_kunci += 1
        try:
            yield
        finally:
            _kedalaman_kunci -= 1
        return

    os.makedirs(DATA_DIR, exist_ok=True)
    batas_waktu = time.monotonic() + timeout
    while True:
        try:
            fd = os.open(FILE_KUNCI, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            os.write(fd, str(os.getpid()).encode())
            os.close(fd)
            break
        except FileExistsError:
            try:
                if time.time() - os.path.getmtime(FILE_KUNCI) > usia_basi:
                    os.remove(FILE_KUNCI)
                    continue
            except OSError:
                pass
            if time.monotonic() >= batas_waktu:
                raise TimeoutError("Data sedang dipakai proses lain. Coba lagi sebentar lagi.")
            time.sleep(0.05)

    _kedalaman_kunci = 1
    try:
        yield
    finally:
        _kedalaman_kunci = 0
        try:
            os.remove(FILE_KUNCI)
        except OSError:
            pass


# --- Standar jenis transaksi -------------------------------------------------
JENIS_PEMASUKAN = "PEMASUKAN"
JENIS_PENGELUARAN = "PENGELUARAN"
JENIS_TOPUP_MASUK = "TOPUP_MASUK"
JENIS_TOPUP_KELUAR = "TOPUP_KELUAR"
JENIS_TRANSFER_MASUK = "TRANSFER_MASUK"
JENIS_TRANSFER_KELUAR = "TRANSFER_KELUAR"
JENIS_TOPUP_LAMA = "TOPUP"


JENIS_MASUK = frozenset({JENIS_PEMASUKAN, JENIS_TOPUP_MASUK, JENIS_TOPUP_LAMA, JENIS_TRANSFER_MASUK})
JENIS_KELUAR = frozenset({JENIS_PENGELUARAN, JENIS_TOPUP_KELUAR, JENIS_TRANSFER_KELUAR})

KUNCI_AKUN = ("akun_id", "user_id", "nama_akun", "jenis_akun", "status")
KUNCI_TRANSAKSI = ("transaksi_id", "user_id", "akun_id", "jenis", "nominal")


# --- Fungsi bantu ------------------------------------------------------------

def buat_id_transaksi():
    return "TRX-" + str(uuid.uuid4())[:8]


def _adalah_angka(nilai):
    return isinstance(nilai, int) and not isinstance(nilai, bool)


def akun_lengkap(akun):
    """True jika `akun` adalah dict dengan seluruh field wajib (data JSON tidak setengah rusak)."""
    return isinstance(akun, dict) and all(k in akun for k in KUNCI_AKUN)


def _transaksi_lengkap(trx):
    return isinstance(trx, dict) and all(k in trx for k in KUNCI_TRANSAKSI) and _adalah_angka(trx["nominal"])


def _muat_daftar(file_path):
    data = baca_json(file_path)
    return data if isinstance(data, list) else []


def buat_mutasi(user_id, akun_id, jenis, kategori, nominal, keterangan, waktu=None, referensi_id=None):
    """Membentuk satu baris transaksi. Skema ini dipakai oleh SEMUA jenis transaksi.

    `user_id` harus pemilik `akun_id`. `referensi_id` mengikat dua mutasi yang
    merupakan pasangan (keluar dan masuk) pada top-up/transfer.
    """
    mutasi = {
        "transaksi_id": buat_id_transaksi(),
        "user_id": user_id,
        "akun_id": akun_id,
        "jenis": jenis,
        "kategori": kategori,
        "nominal": nominal,
        "keterangan": keterangan,
        "tanggal": waktu or datetime.datetime.now().isoformat(),
    }
    if referensi_id:
        mutasi["referensi_id"] = referensi_id
    return mutasi


def simpan_mutasi(daftar_mutasi):
    """Menyimpan satu atau beberapa mutasi dalam SATU kali penulisan file."""

    with kunci_data():
        data = baca_json(FILE_TRANSAKSI)
        if not isinstance(data, list):
            raise ValueError("Format transaksi.json tidak valid (harus berupa list).")
        data.extend(daftar_mutasi)
        simpan_json(FILE_TRANSAKSI, data)


def hitung_saldo_akun(user_id, akun_id):
    """Saldo = saldo_awal + semua mutasi masuk - semua mutasi keluar pada akun tersebut.

    Baris data yang tidak lengkap dilewati, bukan membuat program berhenti.
    """
    saldo = 0

    for akun in _muat_daftar(FILE_AKUN_KEUANGAN):
        if akun_lengkap(akun) and akun["akun_id"] == akun_id and akun["user_id"] == user_id:
            awal = akun.get("saldo_awal", 0)
            saldo = awal if _adalah_angka(awal) else 0
            break

    for trx in _muat_daftar(FILE_TRANSAKSI):
        if not _transaksi_lengkap(trx):
            continue
        if trx["user_id"] == user_id and trx["akun_id"] == akun_id:
            if trx["jenis"] in JENIS_MASUK:
                saldo += trx["nominal"]
            elif trx["jenis"] in JENIS_KELUAR:
                saldo -= trx["nominal"]

    return saldo


def _akun_aktif_milik(user_id):
    return [
        a for a in _muat_daftar(FILE_AKUN_KEUANGAN)
        if akun_lengkap(a) and a["user_id"] == user_id and a["status"] == "AKTIF"
    ]


def pilih_akun(user_id, tipe_akun="sumber"):
    """Tampilkan akun aktif lalu minta user memilih. Mengembalikan akun_id, atau None jika batal."""
    akun_user = _akun_aktif_milik(user_id)

    if not akun_user:
        tampilkan_pesan("Anda belum memiliki akun keuangan yang aktif.", "error")
        tampilkan_pesan("Silakan tambah akun keuangan terlebih dahulu di menu Akun Keuangan.", "info")
        return None

    tabel = buat_tabel(
        f"PILIH AKUN {tipe_akun.upper()}",
        ["No", "Nama Akun", "Jenis", "Saldo"],
        rata_kanan=("Saldo",)
    )
    tabel.show_lines = False
    for i, akun in enumerate(akun_user, 1):
        saldo = hitung_saldo_akun(user_id, akun["akun_id"])
        tambah_baris(tabel, i, akun["nama_akun"], akun["jenis_akun"], format_rupiah(saldo))
    cetak(tabel)

    while True:
        jawaban = ambil_input(f"Pilih nomor akun (1-{len(akun_user)}, Enter untuk batal): ").strip()
        if jawaban == "":
            tampilkan_pesan("Dibatalkan.", "info")
            return None
        if jawaban.isdecimal() and 1 <= int(jawaban) <= len(akun_user):
            return akun_user[int(jawaban) - 1]["akun_id"]
        tampilkan_pesan("Nomor tidak valid.", "error")


def _baca_nominal(prompt):
    """Minta nominal > 0. Mengembalikan None jika user mengosongkan input (batal)."""
    while True:
        teks = ambil_input(prompt).strip()
        if teks == "":
            return None
        try:
            nominal = int(teks.replace(".", "").replace(",", ""))
        except ValueError:
            tampilkan_pesan("Harap masukkan angka yang valid.", "error")
            continue
        if nominal <= 0:
            tampilkan_pesan("Nominal harus lebih dari 0.", "error")
            continue
        return nominal


# --- Pemasukan & pengeluaran --------------------------------------------------

def tambah_pemasukan(user_id):
    tampilkan_judul("Catat Pemasukan", batal=True)
    akun_id = pilih_akun(user_id, "tujuan")
    if not akun_id:
        return

    nominal = _baca_nominal("\nNominal pemasukan (Enter untuk batal): Rp")
    if nominal is None:
        tampilkan_pesan("Pemasukan dibatalkan.", "info")
        return
    kategori = ambil_input("Kategori (misal: Uang saku, Gaji): ").strip()
    keterangan = ambil_input("Keterangan (opsional): ").strip()

    mutasi = buat_mutasi(user_id, akun_id, JENIS_PEMASUKAN, kategori, nominal, keterangan)

    try:
        simpan_mutasi([mutasi])
    except Exception as e:
        tampilkan_pesan(f"Pemasukan gagal disimpan, tidak ada perubahan data. ({e})", "error")
        return

    tampilkan_detail(
        "Pemasukan Berhasil Dicatat",
        [
            ("Nominal", berwarna("+" + format_rupiah(nominal), "bold green")),
            ("Kategori", kategori or "-"),
            ("Saldo akun sekarang", format_rupiah(hitung_saldo_akun(user_id, akun_id))),
        ],
        warna="green"
    )


def tambah_pengeluaran(user_id):
    tampilkan_judul("Catat Pengeluaran", batal=True)
    akun_id = pilih_akun(user_id, "sumber")
    if not akun_id:
        return

    saldo_saat_ini = hitung_saldo_akun(user_id, akun_id)
    if saldo_saat_ini <= 0:
        tampilkan_pesan(
            "Saldo akun ini Rp0, belum bisa dipakai untuk pengeluaran. "
            "Isi dulu lewat Top-up Saldo atau Catat Pemasukan, atau pilih akun lain.",
            "error"
        )
        return
    tampilkan_pesan(f"Saldo saat ini di akun tersebut: {format_rupiah(saldo_saat_ini)}", "info")

    # Nominal kelebihan diminta ulang di tempat, bukan membatalkan seluruh proses.
    while True:
        nominal = _baca_nominal("\nNominal pengeluaran (Enter untuk batal): Rp")
        if nominal is None:
            tampilkan_pesan("Pengeluaran dibatalkan.", "info")
            return
        if nominal > saldo_saat_ini:
            tampilkan_pesan(f"Saldo tidak mencukupi! (Kurang {format_rupiah(nominal - saldo_saat_ini)}). Isi nominal lebih kecil.", "error")
            continue
        break

    kategori = ambil_input("Kategori (misal: Makanan, Transportasi): ").strip()
    keterangan = ambil_input("Keterangan (opsional): ").strip()

    mutasi = buat_mutasi(user_id, akun_id, JENIS_PENGELUARAN, kategori, nominal, keterangan)

    try:
        # Saldo dicek ulang di dalam kunci, tepat sebelum menyimpan.
        with kunci_data():
            saldo_terbaru = hitung_saldo_akun(user_id, akun_id)
            if nominal > saldo_terbaru:
                tampilkan_pesan(f"Saldo berubah dan tidak lagi mencukupi ({format_rupiah(saldo_terbaru)}).", "error")
                return
            simpan_mutasi([mutasi])
    except Exception as e:
        tampilkan_pesan(f"Pengeluaran gagal disimpan, tidak ada perubahan data. ({e})", "error")
        return

    tampilkan_detail(
        "Pengeluaran Berhasil Dicatat",
        [
            ("Nominal", berwarna("-" + format_rupiah(nominal), "bold red")),
            ("Kategori", kategori or "-"),
            ("Saldo akun sekarang", format_rupiah(hitung_saldo_akun(user_id, akun_id))),
        ],
        warna="green"
    )


# --- Tampilan ----------------------------------------------------------------

LABEL_JENIS = {
    JENIS_PEMASUKAN: "Pemasukan",
    JENIS_PENGELUARAN: "Pengeluaran",
    JENIS_TOPUP_MASUK: "Top-up",
    JENIS_TOPUP_LAMA: "Top-up",
    JENIS_TOPUP_KELUAR: "Top-up Keluar",
    JENIS_TRANSFER_MASUK: "Transfer Masuk",
    JENIS_TRANSFER_KELUAR: "Transfer Keluar",
}


def lihat_saldo(user_id):
    akun_user = _akun_aktif_milik(user_id)

    if not akun_user:
        tampilkan_pesan("Belum ada akun keuangan yang aktif.", "info")
        return

    tabel = buat_tabel(
        "SALDO AKUN KEUANGAN",
        ["ID Akun", "Nama Akun", "Saldo"],
        rata_kanan=("Saldo",)
    )
    tabel.show_lines = False
    total = 0
    for akun in akun_user:
        saldo = hitung_saldo_akun(user_id, akun["akun_id"])
        total += saldo
        tambah_baris(tabel, akun["akun_id"], akun["nama_akun"], format_rupiah(saldo))
    tabel.caption = f"Total: {format_rupiah(total)}"
    cetak(tabel)


def lihat_transaksi(user_id, batas=BATAS_RIWAYAT, tawarkan_semua=True):
    """Riwayat transaksi, terbaru di atas. `batas` = jumlah maksimum baris; None = tampilkan semuanya.

    Kalau ada yang tidak tertampil dan tawarkan_semua=True, user ditanya apakah mau melihat semuanya.
    """
    trx_user = [
        t for t in _muat_daftar(FILE_TRANSAKSI)
        if _transaksi_lengkap(t) and t["user_id"] == user_id
    ]

    if not trx_user:
        tampilkan_pesan("Belum ada transaksi.", "info")
        return

    # akun_id -> nama akun, supaya tabel menampilkan nama, bukan kode ACC-xxxx
    nama_akun = {
        a["akun_id"]: a["nama_akun"]
        for a in _muat_daftar(FILE_AKUN_KEUANGAN) if akun_lengkap(a)
    }

    tabel = buat_tabel(
        "RIWAYAT TRANSAKSI",
        ["Tanggal", "Akun", "Jenis", "Nominal", "Kategori", "Keterangan"],
        rata_kanan=("Nominal",)
    )
    tabel.show_lines = False      # riwayat bisa panjang, garis antar baris dimatikan
    tabel.columns[0].no_wrap = True  # Tanggal dan Jenis jangan dipotong
    tabel.columns[2].no_wrap = True  # walau terminal sempit

    # Terbaru di atas. Format tanggal ISO bisa diurutkan sebagai teks biasa.
    urut = sorted(trx_user, key=lambda x: str(x.get("tanggal", "")), reverse=True)
    if batas is not None and len(urut) > batas:
        tabel.caption = f"Menampilkan {batas} dari {len(urut)} transaksi terbaru."
        tabel.caption_style = "dim"
        terpotong = len(urut)
        urut = urut[:batas]
    else:
        terpotong = 0

    for t in urut:
        masuk = t["jenis"] in JENIS_MASUK
        warna = "green" if masuk else "red"
        tanda = "+" if masuk else "-"
        tambah_baris(
            tabel,
            str(t.get("tanggal", ""))[:10],
            nama_akun.get(t["akun_id"], "-"),
            LABEL_JENIS.get(t["jenis"], t["jenis"].replace("_", " ").title()),
            berwarna(f"{tanda}{format_rupiah(t['nominal'])}", warna),
            t.get("kategori") or "-",
            t.get("keterangan") or "-"
        )
    cetak(tabel)

    if terpotong and tawarkan_semua and konfirmasi(f"Tampilkan semua {terpotong} transaksi?"):
        lihat_transaksi(user_id, batas=None, tawarkan_semua=False)
