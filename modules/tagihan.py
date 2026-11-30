
import json
import os
from datetime import datetime

FILE_DATA = "data/tagihan.json"


def muat_data():
    if not os.path.exists(FILE_DATA):
        os.makedirs("data", exist_ok=True)
        simpan_data({"tagihan": [], "transaksi_rutin": []})

    try:
        with open(FILE_DATA, "r") as file:
            return json.load(file)
    except (json.JSONDecodeError, FileNotFoundError):
        return {"tagihan": [], "transaksi_rutin": []}


def simpan_data(data):
    os.makedirs("data", exist_ok=True)

    with open(FILE_DATA, "w") as file:
        json.dump(data, file, indent=4)


def tambah_tagihan():
    data = muat_data()

    print("\n=== TAMBAH TAGIHAN ===")

    nama = input("Nama tagihan       : ")
    jumlah = int(input("Jumlah tagihan     : Rp"))
    tanggal = input("Tanggal jatuh tempo (DD-MM-YYYY): ")

    tagihan = {
        "id": len(data["tagihan"]) + 1,
        "nama": nama,
        "jumlah": jumlah,
        "jatuh_tempo": tanggal,
        "status": "Belum Dibayar"
    }

    data["tagihan"].append(tagihan)
    simpan_data(data)

    print("\nTagihan berhasil ditambahkan!")


def tampilkan_tagihan():
    data = muat_data()

    print("\n=== DAFTAR TAGIHAN ===")

    if not data["tagihan"]:
        print("Belum ada tagihan.")
        return

    for item in data["tagihan"]:
        print("-" * 40)
        print(f"ID           : {item['id']}")
        print(f"Nama         : {item['nama']}")
        print(f"Jumlah       : Rp{item['jumlah']:,}")
        print(f"Jatuh Tempo  : {item['jatuh_tempo']}")
        print(f"Status       : {item['status']}")


def bayar_tagihan():
    data = muat_data()

    tampilkan_tagihan()

    if not data["tagihan"]:
        return

    try:
        id_tagihan = int(input("\nMasukkan ID tagihan yang dibayar: "))
    except ValueError:
        print("ID harus berupa angka!")
        return

    for item in data["tagihan"]:
        if item["id"] == id_tagihan:
            if item["status"] == "Lunas":
                print("Tagihan sudah dibayar!")
                return

            item["status"] = "Lunas"
            item["tanggal_bayar"] = datetime.now().strftime("%d-%m-%Y")

            simpan_data(data)
            print("Tagihan berhasil dibayar!")
            return

    print("Tagihan tidak ditemukan!")


def tambah_transaksi_rutin():
    data = muat_data()

    print("\n=== TAMBAH TRANSAKSI RUTIN ===")

    nama = input("Nama transaksi : ")
    jenis = input("Jenis (Pemasukan/Pengeluaran): ").capitalize()

    if jenis not in ["Pemasukan", "Pengeluaran"]:
        print("Jenis transaksi tidak valid!")
        return

    try:
        jumlah = int(input("Jumlah        : Rp"))
    except ValueError:
        print("Jumlah harus berupa angka!")
        return

    periode = input("Periode (Harian/Mingguan/Bulanan): ").capitalize()

    if periode not in ["Harian", "Mingguan", "Bulanan"]:
        print("Periode tidak valid!")
        return

    transaksi = {
        "id": len(data["transaksi_rutin"]) + 1,
        "nama": nama,
        "jenis": jenis,
        "jumlah": jumlah,
        "periode": periode
    }

    data["transaksi_rutin"].append(transaksi)
    simpan_data(data)

    print("\nTransaksi rutin berhasil ditambahkan!")


def tampilkan_transaksi_rutin():
    data = muat_data()

    print("\n=== DAFTAR TRANSAKSI RUTIN ===")

    if not data["transaksi_rutin"]:
        print("Belum ada transaksi rutin.")
        return

    for item in data["transaksi_rutin"]:
        print("-" * 40)
        print(f"ID       : {item['id']}")
        print(f"Nama     : {item['nama']}")
        print(f"Jenis    : {item['jenis']}")
        print(f"Jumlah   : Rp{item['jumlah']:,}")
        print(f"Periode  : {item['periode']}")


def hapus_tagihan():
    data = muat_data()

    tampilkan_tagihan()

    try:
        id_tagihan = int(input("\nMasukkan ID tagihan yang dihapus: "))
    except ValueError:
        print("ID harus berupa angka!")
        return

    data["tagihan"] = [
        item for item in data["tagihan"]
        if item["id"] != id_tagihan
    ]

    simpan_data(data)
    print("Proses penghapusan selesai!")


def hapus_transaksi_rutin():
    data = muat_data()

    tampilkan_transaksi_rutin()

    try:
        id_transaksi = int(input("\nMasukkan ID transaksi yang dihapus: "))
    except ValueError:
        print("ID harus berupa angka!")
        return

    jumlah_awal = len(data["transaksi_rutin"])

    data["transaksi_rutin"] = [
        item for item in data["transaksi_rutin"]
        if item["id"] != id_transaksi
    ]

    if len(data["transaksi_rutin"]) == jumlah_awal:
        print("Transaksi tidak ditemukan!")
        return

    simpan_data(data)
    print("Transaksi berhasil dihapus!")
