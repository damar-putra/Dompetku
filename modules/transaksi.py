import uuid
import datetime
from utils.storage import baca_json, simpan_json
from config.settings import FILE_TRANSAKSI, FILE_AKUN_KEUANGAN


def buat_id_transaksi():
    return "TRX-" + str(uuid.uuid4())[:8]


def pilih_akun(user_id, tipe_akun="sumber"):
    data_akun = baca_json(FILE_AKUN_KEUANGAN)
    akun_user = [a for a in data_akun if a["user_id"] == user_id and a["status"] == "AKTIF"]

    if not akun_user:
        print("\n>> Error: Anda belum memiliki akun keuangan yang aktif.")
        print(">> Silahkan tambah akun keuangan terlebih dahulu di menu Manajemen Akun.")
        return None

    print(f"\n--- Pilih Akun {tipe_akun.cipitalize()} ---")
    for i, akun in enumerate(akun_user, 1):
        print(f"{i}. {akun['nama_akun']} ({akun['jenis_akun']})")

    while True:
        try:
            pilihan = int(input(f"Pilih nomr akun (1-{len(akun_user)}): "))
            if 1 <= pilihan <= len(akun_user):
                return akun_user[pilihan - 1]["akun_id"]
            else:
                print(">> Error: Nomor tidak valid.")
        except ValueError:
            print(">> Error: Harap masukkan angka.")


def hitung_saldo_akun(user_id, akun_id):
    data_akun = baca_json(FILE_AKUN_KEUANGAN)
    saldo_awal = 0

    for akun in data_akun:
        if akun["akun_id"] == akun_id and akun["user_id"] == user_id:
            saldo-awal = akun["saldo_awal"]
            break

    saldo = saldo_awal
    data_transaksi = baca_json(FILE_TRANSAKSI)
    for trx in data_transaksi:
        if trx["user_id"] == user_id and trx["akun_id"] == akun_id:
            if trx["jenis"] == "PEMASUKAN":
                saldo += trx["nominal"]
            elif trx["jenis"] == "PENGELUARAN":
                saldo -= trx["nominal"]

        return saldo


def tambah_pemasukan(user_id):
    print("\n== Tambah Pemasukan ===")
    akun_id = pilih_akun(user_id, "tujuan")
    if not akun_id:
        return

    while True:
        try:
            nominal = int(input("\nMasukan Nominal Pemasukkan: Rp").replace(".", "").replace(",", ""))
            if nominal <= 0:
                print(">> Error: Nominal harus lebih dari 0.")
                continue
            break
        except ValueError:
            print(">> Error: Harap masukkan angka yang valid.")

    kategori = input("Masukkan Kategori (Misal: Uang saku, Gaji): ").strip()
    keterangan = input("Masukkan Keterangan (Opsional): ").strip()

    waktu = datetime.datetime.now().isoformat()

    transaksi_baru = {
        "transaksi_id": buat_id_transaksi(),
        "user_id": user_id,
        "akun_id": akun_id,
        "jenis": "PEMASUKAN",
        "kategori": kategori,
        "nominal": nominal,
        "keterangan": keterangan,
        "tanggal": waktu
    }

    data_transaksi = baca_json(FILE_TRANSAKSI)
    data_transaksi.append(transaksi_baru)
    simpan_json(FILE_TRANSAKSI, data_transaksi)

    print(f"\n[INFO] Penmasukan sebesar Rp{nominal:,} berhasil dicatat!".replace(",", "."))


def tambah_pengeluaran(user_id):
    print("\n=== Tambah Pengeluaran ===")
    akun_id = pilih_akun(user_id, "sumber")
    if not akun_id:
        return

    saldo_saat_ini = hitung_saldo_akun(user_id, akun_id)
    print(f"(Saldo saat ini di akun tersebut: Rp{saldo_saat_ini:,})".replace(",", "."))

    while True:
        try:
            nominal = int(input("\nMasukkan Nominal Pengeluaran: Rp").replace(".", "").replace(",", ""))
            if nominal <= 0:
                print(">> Error: Nominal harus lebih dari 0.")
                continue
            if nominal > saldo_saat_ini:
                print(f">> Error: Saldo tidak mencukupi! (Kurang Rp{(nominal - saldo_saat_ini):,})".replace(",", "."))
                return
            break
        except ValueError:
            print(">> error: Harap masukkan angka yang valid.")

    kategori = input("Masukkan Kategori (Misal: Makanan, Transportasi): ").strip()
    keterangan = input("Masukkan Keterangan (Opsional): ").strip()

    waktu = datetime.datetime.now().isoformat()

    transaksi_baru = {
        "transaksi_id": buat_id_transaksi(),
        "user_id": user_id,
        "akun_id": akun_id,
        "jenis": "PENGELUARAN",
        "kategori": kategori,
        "nominal": nominal,
        "keterangan": keterangan,
        "tanggal": waktu
    }

    data_transaksi = baca_json(FILE_TRANSAKSI)
    data_transaksi.append(transaksi_baru)
    simpan_json(FILE_TRANSAKSI, data_transaksi)

    print(f"\n[INFO] Pengeluaran sebesar Rp{nominal:,} berhasil dicatat!".replace(",", "."))


def lihat_transaksi(user_id):
    print("\n=== Riwayat Transaksi ===")
    data_transaksi = baca_json(FILE_TRANSAKSI)
    trx_user = [t for t in data_transaksi if t["user_id"] == user_id]

    if not trx_user:
        print("[INFO] Belum ada transaksi.")
        return

    print(f"{'TANGGAL':<12} | {'JENIS':<12} | {'NOMINAL':<15} | {'KATEGORI':<15} | {'KATERANGAN'}")
    print("-" * 80)
    for t in trx_user:
        tgl = t["tanggal"][:10]
        nominal_format = f"RP{t['nominal']:,}".replace(",", ".")
        print(f"{tgl:<12} | {t['jenis']:<12} | {nominal_format:<15} | {t['kategori']:<15} | {t['keterangan']}")