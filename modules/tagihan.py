import json
import os
from datetime import datetime

FILE_DATA = "data/tagihan.json"
FORMAT_TANGGAL = "%d-%m-%Y"

def data_kosong():
    return {"tagihan": [], "transaksi_rutin": []}


def muat_data():
    if not os.path.exists(FILE_DATA):
        os.makedirs("data", exist_ok=True)
        simpan_data(data_kosong())

    try:
        with open(FILE_DATA, "r", encoding="utf-8") as file:
            data = json.load(file)
    except (json.JSONDecodeError, FileNotFoundError):
        return data_kosong()

    data.setdefault("tagihan", [])
    data.setdefault("transaksi_rutin", [])
    return data


def simpan_data(data):
    os.makedirs("data", exist_ok=True)

    file_sementara = FILE_DATA + ".tmp"
    with open(file_sementara, "w", encoding="utf-8") as file:
        json.dump(data, file, indent=4, ensure_ascii=False)
    os.replace(file_sementara, FILE_DATA)

def buat_id_baru(daftar):
    """ID baru = ID terbesar + 1 (aman walaupun ada data yang dihapus)."""
    if not daftar:
        return 1
    return max(item["id"] for item in daftar) + 1


def tagihan_milik(data, user_id):
    return [t for t in data["tagihan"] if t.get("user_id") == user_id]


def transaksi_milik(data, user_id):
    return [t for t in data["transaksi_rutin"] if t.get("user_id") == user_id]


def input_angka_positif(prompt):
    """Minta angka > 0 berulang kali sampai valid. Return None jika dibatalkan."""
    while True:
        teks = input(prompt).strip()
        if teks == "":
            print("Dibatalkan.")
            return None
        try:
            angka = int(teks)
        except ValueError:
            print("Jumlah harus berupa angka! (kosongkan untuk batal)")
            continue
        if angka <= 0:
            print("Jumlah harus lebih dari 0!")
            continue
        return angka


def input_tanggal(prompt):
    """Minta tanggal format DD-MM-YYYY. Return None jika dibatalkan."""
    while True:
        teks = input(prompt).strip()
        if teks == "":
            print("Dibatalkan.")
            return None
        try:
            datetime.strptime(teks, FORMAT_TANGGAL)
            return teks
        except ValueError:
            print("Format tanggal salah! Contoh: 25-12-2026 (kosongkan untuk batal)")

def tambah_tagihan(user_id):
    data = muat_data()

    print("\n=== TAMBAH TAGIHAN ===")

    nama = input("Nama tagihan       : ").strip()
    if not nama:
        print("Nama tagihan tidak boleh kosong!")
        return

    jumlah = input_angka_positif("Jumlah tagihan     : Rp")
    if jumlah is None:
        return

    tanggal = input_tanggal("Tanggal jatuh tempo (DD-MM-YYYY): ")
    if tanggal is None:
        return

    tagihan = {
        "id": buat_id_baru(data["tagihan"]),
        "user_id": user_id,
        "nama": nama,
        "jumlah": jumlah,
        "jatuh_tempo": tanggal,
        "status": "Belum Dibayar",
    }

    data["tagihan"].append(tagihan)
    simpan_data(data)

    print("\nTagihan berhasil ditambahkan!")


def tampilkan_tagihan(user_id):
    """Tampilkan tagihan milik user. Return daftar tagihan yang ditampilkan."""
    data = muat_data()
    daftar = tagihan_milik(data, user_id)

    print("\n=== DAFTAR TAGIHAN ===")

    if not daftar:
        print("Belum ada tagihan.")
        return daftar

    for item in daftar:
        print("-" * 40)
        print(f"ID           : {item['id']}")
        print(f"Nama         : {item['nama']}")
        print(f"Jumlah       : Rp{item['jumlah']:,}")
        print(f"Jatuh Tempo  : {item['jatuh_tempo']}")
        print(f"Status       : {item['status']}")
        if item.get("tanggal_bayar"):
            print(f"Tgl Bayar    : {item['tanggal_bayar']}")

    return daftar


def bayar_tagihan(user_id, proses_pembayaran=None):
    """
    proses_pembayaran(user_id, jumlah, keterangan) -> bool
    Fungsi dari modul saldo/transaksi yang mengurangi saldo dan mencatat
    transaksi Pengeluaran. Tagihan hanya jadi 'Lunas' bila fungsi ini
    mengembalikan True.
    """
    if proses_pembayaran is None:
        print("Pembayaran belum terhubung ke modul saldo. "
              "Berikan fungsi proses_pembayaran ke bayar_tagihan().")
        return

    daftar = tampilkan_tagihan(user_id)
    if not daftar:
        return

    try:
        id_tagihan = int(input("\nMasukkan ID tagihan yang dibayar: "))
    except ValueError:
        print("ID harus berupa angka!")
        return

    data = muat_data()

    item = next(
        (t for t in tagihan_milik(data, user_id) if t["id"] == id_tagihan),
        None,
    )

    if item is None:
        print("Tagihan tidak ditemukan!")
        return

    if item["status"] == "Lunas":
        print("Tagihan sudah dibayar!")
        return

    berhasil = proses_pembayaran(
        user_id,
        item["jumlah"],
        f"Bayar tagihan: {item['nama']}",
    )

    if not berhasil:
        print("Pembayaran gagal (mis. saldo tidak cukup). Tagihan tetap belum lunas.")
        return

    item["status"] = "Lunas"
    item["tanggal_bayar"] = datetime.now().strftime(FORMAT_TANGGAL)
    simpan_data(data)

    print("Tagihan berhasil dibayar!")


def hapus_tagihan(user_id):
    daftar = tampilkan_tagihan(user_id)
    if not daftar:
        return

    try:
        id_tagihan = int(input("\nMasukkan ID tagihan yang dihapus: "))
    except ValueError:
        print("ID harus berupa angka!")
        return

    data = muat_data()
    jumlah_awal = len(data["tagihan"])

    data["tagihan"] = [
        t for t in data["tagihan"]
        if not (t["id"] == id_tagihan and t.get("user_id") == user_id)
    ]

    if len(data["tagihan"]) == jumlah_awal:
        print("Tagihan tidak ditemukan!")
        return

    simpan_data(data)
    print("Tagihan berhasil dihapus!")

def tambah_transaksi_rutin(user_id):
    data = muat_data()

    print("\n=== TAMBAH TRANSAKSI RUTIN ===")

    nama = input("Nama transaksi : ").strip()
    if not nama:
        print("Nama transaksi tidak boleh kosong!")
        return

    jenis = input("Jenis (Pemasukan/Pengeluaran): ").strip().capitalize()

    if jenis not in ["Pemasukan", "Pengeluaran"]:
        print("Jenis transaksi tidak valid!")
        return

    jumlah = input_angka_positif("Jumlah        : Rp")
    if jumlah is None:
        return

    periode = input("Periode (Harian/Mingguan/Bulanan): ").strip().capitalize()

    if periode not in ["Harian", "Mingguan", "Bulanan"]:
        print("Periode tidak valid!")
        return

    transaksi = {
        "id": buat_id_baru(data["transaksi_rutin"]),
        "user_id": user_id,
        "nama": nama,
        "jenis": jenis,
        "jumlah": jumlah,
        "periode": periode,
    }

    data["transaksi_rutin"].append(transaksi)
    simpan_data(data)

    print("\nTransaksi rutin berhasil ditambahkan!")


def tampilkan_transaksi_rutin(user_id):
    """Tampilkan transaksi rutin milik user. Return daftar yang ditampilkan."""
    data = muat_data()
    daftar = transaksi_milik(data, user_id)

    print("\n=== DAFTAR TRANSAKSI RUTIN ===")

    if not daftar:
        print("Belum ada transaksi rutin.")
        return daftar

    for item in daftar:
        print("-" * 40)
        print(f"ID       : {item['id']}")
        print(f"Nama     : {item['nama']}")
        print(f"Jenis    : {item['jenis']}")
        print(f"Jumlah   : Rp{item['jumlah']:,}")
        print(f"Periode  : {item['periode']}")

    return daftar


def hapus_transaksi_rutin(user_id):
    daftar = tampilkan_transaksi_rutin(user_id)
    if not daftar:
        return

    try:
        id_transaksi = int(input("\nMasukkan ID transaksi yang dihapus: "))
    except ValueError:
        print("ID harus berupa angka!")
        return

    data = muat_data()
    jumlah_awal = len(data["transaksi_rutin"])

    data["transaksi_rutin"] = [
        t for t in data["transaksi_rutin"]
        if not (t["id"] == id_transaksi and t.get("user_id") == user_id)
    ]

    if len(data["transaksi_rutin"]) == jumlah_awal:
        print("Transaksi tidak ditemukan!")
        return

    simpan_data(data)
    print("Transaksi berhasil dihapus!")