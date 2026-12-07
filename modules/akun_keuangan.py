import uuid
from config.settings import FILE_AKUN_KEUANGAN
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
    tampilkan_menu,
    tampilkan_pesan,
)
from modules.transaksi import hitung_saldo_akun, kunci_data


def lihat_akun_keuangan(user_id):
    """Fungsi untuk melihat semua akun keuangan beserta saldo terkininya."""
    akun_keuangan = baca_json(FILE_AKUN_KEUANGAN)

    akun_user = [akun for akun in akun_keuangan if akun["user_id"] == user_id]

    if not akun_user:
        tampilkan_pesan("Belum ada akun keuangan yang terdaftar.", "info")
        return

    tabel = buat_tabel(
        "DAFTAR AKUN KEUANGAN",
        ["No", "Nama Akun", "Jenis", "Saldo", "Status"],
        rata_kanan=("Saldo",)
    )
    for nomor, akun in enumerate(akun_user, 1):
        # Saldo = saldo awal + semua transaksi, bukan sekadar saldo_awal.
        saldo = hitung_saldo_akun(user_id, akun["akun_id"])
        aktif = akun["status"] == "AKTIF"
        tambah_baris(
            tabel,
            nomor,
            akun["nama_akun"],
            akun["jenis_akun"],
            format_rupiah(saldo),
            berwarna(akun["status"], "green" if aktif else "dim"),
            gaya=None if aktif else "dim"
        )
    cetak(tabel)


def ringkasan_saldo(user_id):
    """Mengembalikan (total saldo semua akun AKTIF, jumlah akun aktif)."""
    data_akun = baca_json(FILE_AKUN_KEUANGAN)
    akun_aktif = [a for a in data_akun if a["user_id"] == user_id and a["status"] == "AKTIF"]
    total = sum(hitung_saldo_akun(user_id, a["akun_id"]) for a in akun_aktif)
    return total, len(akun_aktif)


def tambah_akun_keuangan(user_id):
    """Fungsi untuk menambahkan akun keuangan baru."""
    tampilkan_judul("Tambah Akun Keuangan")
    nama_akun = ambil_input("Nama akun: ").strip()
    if not nama_akun:
        tampilkan_pesan("Nama akun tidak boleh kosong.", "error")
        return

    tampilkan_menu(
        "JENIS AKUN",
        [("1", "Tunai"), ("2", "Bank"), ("3", "E-Wallet"), ("4", "Lainnya")]
    )
    tipe_input = ambil_input("Pilih jenis akun (1-4): ").strip()

    if tipe_input == "1":
        jenis_akun = "Tunai"
    elif tipe_input == "2":
        jenis_akun = "Bank"
    elif tipe_input == "3":
        jenis_akun = "E-Wallet"
    elif tipe_input == "4":
        jenis_akun = ambil_input("Tulis jenis akun: ").strip()
        if not jenis_akun:
            tampilkan_pesan("Jenis akun tidak boleh kosong.", "error")
            return
    else:
        tampilkan_pesan("Pilihan tidak valid.", "error")
        return

    while True:
        teks = ambil_input("Saldo awal (Enter = Rp0): Rp").strip().lower()
        if teks == "":
            saldo_awal = 0
            break
        teks = teks.replace("rp", "").replace(".", "").replace(",", "").replace(" ", "")
        if not teks.isdecimal():
            tampilkan_pesan("Harap masukkan angka yang valid (tanpa minus).", "error")
            continue
        saldo_awal = int(teks)
        break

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

    with kunci_data():
        data_akun = baca_json(FILE_AKUN_KEUANGAN)
        data_akun.append(akun_baru)
        simpan_json(FILE_AKUN_KEUANGAN, data_akun)

    tampilkan_detail(
        "Akun Berhasil Ditambahkan",
        [
            ("ID Akun", akun_id),
            ("Nama", nama_akun),
            ("Jenis", jenis_akun),
            ("Saldo awal", format_rupiah(saldo_awal)),
        ],
        warna="green"
    )


def cari_akun(akun_id, user_id):
    data_akun = baca_json(FILE_AKUN_KEUANGAN)
    for akun in data_akun:
        if akun["akun_id"] == akun_id and akun["user_id"] == user_id:
            return akun
    return None


def pilih_akun_dari_daftar(user_id, judul_aksi):
    """Tampilkan akun milik user bernomor, lalu minta nomornya. Mengembalikan dict akun, atau None jika batal."""
    akun_user = [a for a in baca_json(FILE_AKUN_KEUANGAN) if a["user_id"] == user_id]
    if not akun_user:
        tampilkan_pesan("Belum ada akun keuangan yang terdaftar.", "info")
        return None

    lihat_akun_keuangan(user_id)
    while True:
        jawaban = ambil_input(f"\nNomor akun yang ingin {judul_aksi} (1-{len(akun_user)}, Enter untuk batal): ").strip()
        if jawaban == "":
            tampilkan_pesan("Dibatalkan.", "info")
            return None
        if jawaban.isdecimal() and 1 <= int(jawaban) <= len(akun_user):
            return akun_user[int(jawaban) - 1]
        tampilkan_pesan("Nomor tidak valid.", "error")


def edit_akun_keuangan(user_id):
    tampilkan_judul("Ubah Nama Akun")
    akun = pilih_akun_dari_daftar(user_id, "diubah namanya")
    if akun is None:
        return
    akun_id = akun["akun_id"]

    if akun["jenis_akun"] == "DOMPETKU":
        tampilkan_pesan("Akun Dompet Utama tidak boleh diubah!", "error")
        return

    nama_baru = ambil_input(f"Nama akun baru (sebelumnya '{akun['nama_akun']}', Enter untuk batal): ").strip()
    if not nama_baru:
        tampilkan_pesan("Dibatalkan.", "info")
        return

    with kunci_data():
        data_akun = baca_json(FILE_AKUN_KEUANGAN)
        for a in data_akun:
            if a["akun_id"] == akun_id:
                a["nama_akun"] = nama_baru
                break
        simpan_json(FILE_AKUN_KEUANGAN, data_akun)
    tampilkan_pesan(f"Nama akun berhasil diubah menjadi '{nama_baru}'.", "success")


def nonaktifkan_akun(user_id):
    tampilkan_judul("Nonaktifkan Akun")
    akun = pilih_akun_dari_daftar(user_id, "dinonaktifkan")
    if akun is None:
        return
    akun_id = akun["akun_id"]

    if akun["jenis_akun"] == "DOMPETKU":
        tampilkan_pesan("Akun Dompet Utama tidak boleh dinonaktifkan.", "error")
        return

    if akun["status"] == "NONAKTIF":
        tampilkan_pesan("Akun ini sudah nonaktif.", "error")
        return

    # Saldo akun nonaktif tidak ikut dihitung di total saldo, jadi user diperingatkan dulu.
    saldo = hitung_saldo_akun(user_id, akun_id)
    if saldo != 0:
        tampilkan_pesan(
            f"Akun ini masih bersaldo {format_rupiah(saldo)}. Setelah dinonaktifkan, saldo tidak "
            "ikut dihitung di total. Sebaiknya pindahkan dulu lewat Transfer Antar Akun.",
            "warning"
        )

    if not konfirmasi(f"Nonaktifkan akun '{akun['nama_akun']}'?"):
        tampilkan_pesan("Penonaktifan dibatalkan.", "info")
        return

    with kunci_data():
        data_akun = baca_json(FILE_AKUN_KEUANGAN)
        for a in data_akun:
            if a["akun_id"] == akun_id:
                a["status"] = "NONAKTIF"
                break
        simpan_json(FILE_AKUN_KEUANGAN, data_akun)
    tampilkan_pesan(f"Akun '{akun['nama_akun']}' berhasil dinonaktifkan.", "success")
