import uuid
from config.settings import FILE_AKUN_KEUANGAN
from utils.storage import baca_json, simpan_json

def lihat_akun_keuangan(user_id):
    """Fungsi untuk melihat semua akun keuangan."""
    print("\n=== Daftar Akun Keuangan ===")
    akun_keuangan = baca_json(FILE_AKUN_KEUANGAN)

    akun_user = [akun for akun in akun_keuangan if akun["user_id"] == user_id]

    if not akun_user:
        print("Belum ada akun keuangan yang terdaftar.")
        return

    print(f"{'ID AKUN':<12} | {'NAMA AKUN':<20} | {'SALDO AWAL':<15}")
    print("-" * 60)
    for akun in akun_user:
        saldo_format = f"Rp {akun['saldo_awal']:,}".replace(",", ".")
        print(f"{akun['akun_id']:<12} | {akun['nama_akun']:<20} | {saldo_format:<15}")

def tambah_akun_keuangan(user_id):
    """Fungsi untuk menambahkan akun keuangan baru."""
    print("\n=== Tambah Akun Keuangan ===")
    nama_akun = input("Masukkan nama akun: ")
    if not nama_akun:
        print(">> Error: Nama akun tidak boleh kosong.")
        return

    print("Jenis Akun: 1. Tunai | 2. Bank | 3. E-Wallet | 4. Lainnya")
    tipe_input = input("Pilih Jenis akun: ").strip()

    if tipe_input == "1":
        jenis_akun = "Tunai"
    elif tipe_input == "2":
        jenis_akun = "Bank"
    elif tipe_input == "3":
        jenis_akun = "E-Wallet"
    elif tipe_input == "4":
        jenis_akun = input("Tipe Akun: ")
    else:
        print(">> Error: Pilihan tidak valid")
        return

    while True:
        try:
            saldo_awal = int(input("Masukkan Saldo Awal: Rp").replace(".", "").replace(",", ""))
            if saldo_awal < 0:
                print(">> Error: Saldo awal tidak boleh minus.")
                continue
            break
        except ValueError:
            print(">> Error: Harap masukkan angka yang valid.")

    # Membuat ID unik untuk akun keuangan baru
    akun_id = "ACC-" + str(uuid.uuid4())[:8]

    akun_baru = {
        "akun_id": akun_id,
        "user_id": user_id,
        "nama_akun": nama_akun,
        "jenis_akun": jenis_akun,
        "saldo_awal": saldo_awal,
        "status": "AKTIF"
    }

    data_akun = baca_json(FILE_AKUN_KEUANGAN)
    data_akun.append(akun_baru)
    simpan_json(FILE_AKUN_KEUANGAN, data_akun)

    print(f"Akun keuangan '{nama_akun}' berhasil ditambahkan dengan ID: {akun_id}.")

def cari_akun(akun_id, user_id):
    data_akun = baca_json(FILE_AKUN_KEUANGAN)
    for akun in data_akun:
        if akun["akun_id"] == akun_id and akun["user_id"] == user_id:
            return akun
    return None

def edit_akun_keuangan(user_id):
    print("\n=== Edit Akun Keuangan ===")
    akun_id = input("Masukkan ID Akun yang ingin di edit.").strip()

    akun = cari_akun(akun_id, user_id)

    if not akun:
        print(">> Error: Akun tidak ditemukan atau bukan milik anda.")
        return

    if akun["jenis_akun"] == "DOMPETKU":
        print(">> Error: Akun Dompet Utama tidak boleh diubah!")
        return

    nama_baru = input(f"Masukkan Nama Akun Baru (sebelumnya '{akun['nama_akun']}'): ").strip()
    if not nama_baru:
        print(">> Error: Nama akun tidak boleh kosong.")
        return

    data_akun = baca_json(FILE_AKUN_KEUANGAN)
    for a in data_akun:
        if a["akun_id"] == akun_id:
            a["nama_akun"] = nama_baru
            break

    simpan_json(FILE_AKUN_KEUANGAN, data_akun)
    print(f"\n[INFO] Nama akun berhasil diubah menjadi '{nama_baru}'.")

def nonaktifkan_akun(user_id):
    print("\n=== Nonaktikan Akun ===")
    akun_id = input("Masukkan ID Akun yang ingin dinonaktifkan.").strip()

    akun = cari_akun(user_id, akun_id)

    if not akun:
        print(">> Error: Akun tidak ditemukan.")
        return

    if akun["jenis_akun"] == "DOMPETKU":
        print(">> Error: Akun Dompet Utama tidak boleh dnonaktifkan.")
        return

    if akun["status"] == "NONAKTIF":
        print(">> Error: Akun ini sudah nonaktif.")
        return

    data_akun = baca_json(FILE_AKUN_KEUANGAN)
    for a in data_akun:
        if a["akun_id"] == akun_id:
            a["status"] = "NONAKTIF"
            break

    simpan_json(FILE_AKUN_KEUANGAN, data_akun)
    print(f"\n[INFO] Akun '{akun['nama_akun']}' berhasi dinonaktifkan.")