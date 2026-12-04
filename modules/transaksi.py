import os
import time
import uuid
import datetime
from contextlib import contextmanager
from utils.storage import baca_json, simpan_json
from config.settings import DATA_DIR, FILE_TRANSAKSI, FILE_AKUN_KEUANGAN

# --- Kunci data antar-proses -------------------------------------------------
# File penanda "data sedang dipakai". Mencegah dua proses DompetKu menulis
# transaksi.json bersamaan (misalnya dua terminal) sehingga saldo bisa lolos dua kali.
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
# Nama lama dari versi awal topup; tetap dihitung agar data lama tidak hilang.
JENIS_TOPUP_LAMA = "TOPUP"

# Jenis yang menambah dan mengurangi saldo. Top-up dan transfer dipisah dari
# PEMASUKAN/PENGELUARAN supaya perpindahan dana tidak terhitung sebagai pendapatan/belanja.
JENIS_MASUK = frozenset({JENIS_PEMASUKAN, JENIS_TOPUP_MASUK, JENIS_TOPUP_LAMA, JENIS_TRANSFER_MASUK})
JENIS_KELUAR = frozenset({JENIS_PENGELUARAN, JENIS_TOPUP_KELUAR, JENIS_TRANSFER_KELUAR})

# Field minimal agar sebuah baris data dianggap lengkap.
KUNCI_AKUN = ("akun_id", "user_id", "nama_akun", "jenis_akun", "status")
KUNCI_TRANSAKSI = ("transaksi_id", "user_id", "akun_id", "jenis", "nominal")


# --- Fungsi bantu ------------------------------------------------------------

def format_rupiah(angka):
    return f"Rp{angka:,}".replace(",", ".")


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
    """Menyimpan satu atau beberapa mutasi dalam SATU kali penulisan file.

    Seluruh isi transaksi.json ditulis ke file sementara lalu menggantikan file asli,
    sehingga dua mutasi pasangan transfer akan tersimpan keduanya atau tidak sama sekali.
    Melempar exception jika gagal (tidak ada perubahan yang tersimpan).
    """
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
    akun_user = _akun_aktif_milik(user_id)

    if not akun_user:
        print("\n>> Error: Anda belum memiliki akun keuangan yang aktif.")
        print(">> Silahkan tambah akun keuangan terlebih dahulu di menu Manajemen Akun.")
        return None

    print(f"\n--- Pilih Akun {tipe_akun.capitalize()} ---")
    for i, akun in enumerate(akun_user, 1):
        print(f"{i}. {akun['nama_akun']} ({akun['jenis_akun']})")

    while True:
        try:
            pilihan = int(input(f"Pilih nomor akun (1-{len(akun_user)}): "))
            if 1 <= pilihan <= len(akun_user):
                return akun_user[pilihan - 1]["akun_id"]
            else:
                print(">> Error: Nomor tidak valid.")
        except ValueError:
            print(">> Error: Harap masukkan angka.")


def _baca_nominal(prompt):
    while True:
        try:
            nominal = int(input(prompt).replace(".", "").replace(",", ""))
            if nominal <= 0:
                print(">> Error: Nominal harus lebih dari 0.")
                continue
            return nominal
        except ValueError:
            print(">> Error: Harap masukkan angka yang valid.")


# --- Pemasukan & pengeluaran --------------------------------------------------

def tambah_pemasukan(user_id):
    print("\n=== Tambah Pemasukan ===")
    akun_id = pilih_akun(user_id, "tujuan")
    if not akun_id:
        return

    nominal = _baca_nominal("\nMasukkan Nominal Pemasukan: Rp")
    kategori = input("Masukkan Kategori (Misal: Uang saku, Gaji): ").strip()
    keterangan = input("Masukkan Keterangan (Opsional): ").strip()

    mutasi = buat_mutasi(user_id, akun_id, JENIS_PEMASUKAN, kategori, nominal, keterangan)

    try:
        simpan_mutasi([mutasi])
    except Exception as e:
        print(f">> Error: Pemasukan gagal disimpan, tidak ada perubahan data. ({e})")
        return

    print(f"\n[INFO] Pemasukan sebesar {format_rupiah(nominal)} berhasil dicatat!")


def tambah_pengeluaran(user_id):
    print("\n=== Tambah Pengeluaran ===")
    akun_id = pilih_akun(user_id, "sumber")
    if not akun_id:
        return

    saldo_saat_ini = hitung_saldo_akun(user_id, akun_id)
    print(f"(Saldo saat ini di akun tersebut: {format_rupiah(saldo_saat_ini)})")

    while True:
        nominal = _baca_nominal("\nMasukkan Nominal Pengeluaran: Rp")
        if nominal > saldo_saat_ini:
            print(f">> Error: Saldo tidak mencukupi! (Kurang {format_rupiah(nominal - saldo_saat_ini)})")
            return
        break

    kategori = input("Masukkan Kategori (Misal: Makanan, Transportasi): ").strip()
    keterangan = input("Masukkan Keterangan (Opsional): ").strip()

    mutasi = buat_mutasi(user_id, akun_id, JENIS_PENGELUARAN, kategori, nominal, keterangan)

    try:
        # Saldo dicek ulang di dalam kunci, tepat sebelum menyimpan.
        with kunci_data():
            saldo_terbaru = hitung_saldo_akun(user_id, akun_id)
            if nominal > saldo_terbaru:
                print(f">> Error: Saldo berubah dan tidak lagi mencukupi ({format_rupiah(saldo_terbaru)}).")
                return
            simpan_mutasi([mutasi])
    except Exception as e:
        print(f">> Error: Pengeluaran gagal disimpan, tidak ada perubahan data. ({e})")
        return

    print(f"\n[INFO] Pengeluaran sebesar {format_rupiah(nominal)} berhasil dicatat!")


# --- Tampilan ----------------------------------------------------------------

def lihat_saldo(user_id):
    print("\n=== Saldo Akun Keuangan ===")
    akun_user = _akun_aktif_milik(user_id)

    if not akun_user:
        print("[INFO] Belum ada akun keuangan yang aktif.")
        return

    print(f"{'ID AKUN':<12} | {'NAMA AKUN':<20} | {'SALDO'}")
    print("-" * 60)
    for akun in akun_user:
        saldo = hitung_saldo_akun(user_id, akun["akun_id"])
        print(f"{akun['akun_id']:<12} | {akun['nama_akun']:<20} | {format_rupiah(saldo)}")


def lihat_transaksi(user_id):
    print("\n=== Riwayat Transaksi ===")
    trx_user = [
        t for t in _muat_daftar(FILE_TRANSAKSI)
        if _transaksi_lengkap(t) and t["user_id"] == user_id
    ]

    if not trx_user:
        print("[INFO] Belum ada transaksi.")
        return

    print(f"{'TANGGAL':<12} | {'JENIS':<15} | {'NOMINAL':<15} | {'KATEGORI':<20} | {'KETERANGAN'}")
    print("-" * 95)
    for t in trx_user:
        tgl = str(t.get("tanggal", ""))[:10]
        print(
            f"{tgl:<12} | {t['jenis']:<15} | {format_rupiah(t['nominal']):<15} | "
            f"{str(t.get('kategori', '')):<20} | {t.get('keterangan', '')}"
        )