import datetime
from auth import authentication
from modules import akun_keuangan, transaksi, topup, tagihan
from utils.formatter import (
    bersihkan_layar,
    console,
    jeda,
    tampilkan_banner,
    tampilkan_breadcrumb,
    tampilkan_menu,
    tampilkan_pesan,
    tampilkan_ringkasan,
    tanya,
)


# ---------------------------------------------------------------------------
# Alat bantu
# ---------------------------------------------------------------------------

def sapaan():
    """Sapaan sesuai jam."""
    jam = datetime.datetime.now().hour
    if 4 <= jam < 11:
        return "Selamat pagi"
    if 11 <= jam < 15:
        return "Selamat siang"
    if 15 <= jam < 18:
        return "Selamat sore"
    return "Selamat malam"


def aksi(nama, deskripsi, fungsi):
    """Butir menu yang menjalankan SATU aksi, lalu menunggu user membaca hasilnya."""
    return (nama, deskripsi, fungsi, True)


def buka(nama, deskripsi, fungsi):
    """Butir menu yang membuka submenu lain (tidak perlu jeda setelahnya)."""
    return (nama, deskripsi, fungsi, False)


def jalankan(fungsi, tunggu=True):
    """Menjalankan satu aksi di layar bersih, dengan aman.

    Kalau fungsi modul error (misalnya ada data yang tidak terduga), aplikasi
    tidak mati. Pesan errornya ditampilkan, lalu user kembali ke menu.
    Mengembalikan hasil fungsi (None kalau gagal/dibatalkan).
    """
    bersihkan_layar()
    hasil = None
    try:
        hasil = fungsi()
    except KeyboardInterrupt:
        console.print()
        tampilkan_pesan("Proses dibatalkan.", "warning")
    except Exception as e:
        tampilkan_pesan(f"Terjadi kesalahan: {e}", "error")
    if tunggu:
        jeda()
    return hasil


def loop_menu(judul, gambar_header, butir, label_nol, notifikasi=None):
    """Menampilkan menu berulang sampai user memilih 0."""
    while True:
        bersihkan_layar()
        gambar_header()
        tampilkan_menu(
            judul,
            [(str(i), nama, deskripsi) for i, (nama, deskripsi, _, _) in enumerate(butir, 1)]
            + [("0", label_nol, "")],
            petunjuk="Ketik angka lalu Enter"
        )
        if notifikasi:
            tampilkan_pesan(*notifikasi)
            notifikasi = None

        pilihan = tanya(f"Pilih menu (0-{len(butir)})")

        if pilihan == "0":
            return
        if pilihan == "":
            # Enter kosong = gambar ulang layar (berguna setelah ukuran terminal diubah).
            continue
        if pilihan.isdecimal() and 1 <= int(pilihan) <= len(butir):
            _, _, fungsi, tunggu = butir[int(pilihan) - 1]
            if tunggu:
                jalankan(fungsi)
            else:
                fungsi()
        else:
            notifikasi = (f"Pilihan '{pilihan}' tidak ada. Ketik angka 0 sampai {len(butir)}.", "error")


# ---------------------------------------------------------------------------
# Submenu
# ---------------------------------------------------------------------------

def menu_akun(user_id):
    loop_menu(
        "AKUN KEUANGAN",
        lambda: tampilkan_breadcrumb("DompetKu", "Akun Keuangan"),
        [
            aksi("Lihat Akun", "Daftar akun beserta saldo terkini",
                 lambda: akun_keuangan.lihat_akun_keuangan(user_id)),
            aksi("Tambah Akun", "Rekening bank, e-wallet, tunai, dll.",
                 lambda: akun_keuangan.tambah_akun_keuangan(user_id)),
            aksi("Ubah Nama Akun", "Ganti nama akun yang sudah ada",
                 lambda: akun_keuangan.edit_akun_keuangan(user_id)),
            aksi("Nonaktifkan Akun", "Sembunyikan akun yang tidak dipakai",
                 lambda: akun_keuangan.nonaktifkan_akun(user_id)),
        ],
        "Kembali"
    )


def menu_transaksi(user_id):
    loop_menu(
        "TRANSAKSI",
        lambda: tampilkan_breadcrumb("DompetKu", "Transaksi"),
        [
            aksi("Catat Pemasukan", "Gaji, uang saku, dan lainnya",
                 lambda: transaksi.tambah_pemasukan(user_id)),
            aksi("Catat Pengeluaran", "Belanja, makan, transport, dan lainnya",
                 lambda: transaksi.tambah_pengeluaran(user_id)),
            aksi("Riwayat Transaksi", "Semua mutasi, terbaru di atas",
                 lambda: transaksi.lihat_transaksi(user_id)),
            aksi("Saldo per Akun", "Ringkasan saldo semua akun aktif",
                 lambda: transaksi.lihat_saldo(user_id)),
        ],
        "Kembali"
    )


def menu_dompet(user_id):
    loop_menu(
        "DOMPET & TRANSFER",
        lambda: tampilkan_breadcrumb("DompetKu", "Dompet & Transfer"),
        [
            aksi("Top-up Saldo", "Isi saldo Dompet Utama",
                 lambda: topup.topup(user_id)),
            aksi("Transfer Antar Akun", "Pindahkan dana antar akun milikmu",
                 lambda: topup.transfer_antar_akun(user_id)),
            aksi("Kirim ke User Lain", "Transfer lewat username",
                 lambda: topup.transfer_ke_user(user_id)),
        ],
        "Kembali"
    )


def menu_tagihan(user_id):
    loop_menu(
        "TAGIHAN & RUTIN",
        lambda: tampilkan_breadcrumb("DompetKu", "Tagihan & Rutin"),
        [
            aksi("Tambah Tagihan", "Catat tagihan dan jatuh temponya",
                 lambda: tagihan.tambah_tagihan(user_id)),
            aksi("Daftar Tagihan", "Urut jatuh tempo, lengkap dengan status",
                 lambda: tagihan.tampilkan_tagihan(user_id)),
            aksi("Bayar Tagihan", "Bayar dari saldo salah satu akunmu",
                 lambda: tagihan.bayar_tagihan(user_id)),
            aksi("Hapus Tagihan", "Hapus tagihan dari daftar",
                 lambda: tagihan.hapus_tagihan(user_id)),
            aksi("Tambah Transaksi Rutin", "Gaji bulanan, langganan, dll.",
                 lambda: tagihan.tambah_transaksi_rutin(user_id)),
            aksi("Daftar Transaksi Rutin", "Lihat semua transaksi rutinmu",
                 lambda: tagihan.tampilkan_transaksi_rutin(user_id)),
            aksi("Hapus Transaksi Rutin", "Hapus transaksi rutin",
                 lambda: tagihan.hapus_transaksi_rutin(user_id)),
        ],
        "Kembali"
    )


# ---------------------------------------------------------------------------
# Dashboard & layar awal
# ---------------------------------------------------------------------------

def dashboard(user, notifikasi=None):
    """Layar utama setelah login. Kembali ke pemanggil saat user memilih Keluar Akun."""
    user_id = user["user_id"]

    def gambar_header():
        total, jumlah_akun = akun_keuangan.ringkasan_saldo(user_id)
        tampilkan_ringkasan(sapaan(), user["nama"], total, jumlah_akun)
        if total == 0:
            tampilkan_pesan("Saldo masih kosong. Isi dulu lewat Dompet & Transfer > Top-up Saldo.", "info")
        # Pengingat tagihan: muncul di bawah ringkasan selama ada yang terlambat / segera jatuh tempo.
        terlambat, segera = tagihan.hitung_tagihan_mendesak(user_id)
        if terlambat:
            tampilkan_pesan(f"{terlambat} tagihan sudah lewat jatuh tempo. Buka Tagihan & Rutin untuk membayar.", "error")
        if segera:
            tampilkan_pesan(f"{segera} tagihan akan jatuh tempo dalam waktu dekat.", "warning")

    loop_menu(
        "MENU UTAMA",
        gambar_header,
        [
            buka("Akun Keuangan", "Kelola akun bank, e-wallet, dan tunai",
                 lambda: menu_akun(user_id)),
            buka("Transaksi", "Catat pemasukan, pengeluaran, riwayat",
                 lambda: menu_transaksi(user_id)),
            buka("Dompet & Transfer", "Top-up dan kirim uang",
                 lambda: menu_dompet(user_id)),
            buka("Tagihan & Rutin", "Tagihan dan transaksi berulang",
                 lambda: menu_tagihan(user_id)),
        ],
        "Keluar Akun (Logout)",
        notifikasi=notifikasi
    )


def halaman_awal():
    """Layar pertama: Masuk, Daftar, atau Keluar."""
    notifikasi = None

    while True:
        bersihkan_layar()
        tampilkan_banner("Catat, simpan, dan kirim uang langsung dari terminal.")
        tampilkan_menu(
            "MULAI",
            [
                ("1", "Masuk", "Login dengan username & password"),
                ("2", "Daftar", "Buat akun DompetKu baru"),
                ("0", "Keluar", "Tutup aplikasi"),
            ],
            petunjuk="Ketik angka lalu Enter"
        )
        if notifikasi:
            tampilkan_pesan(*notifikasi)
            notifikasi = None

        pilihan = tanya("Pilih menu (0-2)")

        if pilihan == "1":
            user = jalankan(authentication.login_user, tunggu=False)
            if user:
                dashboard(user, notifikasi=(f"Login berhasil. Selamat datang, {user['nama']}!", "success"))
                notifikasi = ("Anda telah keluar dari akun. Sampai jumpa lagi!", "info")
            else:
                jeda()
        elif pilihan == "2":
            jalankan(authentication.registrasi_user)
        elif pilihan == "0":
            return
        elif pilihan == "":
            continue  # Enter kosong = gambar ulang layar
        else:
            notifikasi = (f"Pilihan '{pilihan}' tidak ada. Ketik 1, 2, atau 0.", "error")


def main():
    try:
        halaman_awal()
    except (KeyboardInterrupt, EOFError):
        # Ctrl+C / Ctrl+D di mana pun: keluar dengan rapi, bukan traceback panjang.
        console.print()
    tampilkan_pesan("Terima kasih telah menggunakan DompetKu. Sampai jumpa!", "success")


if __name__ == "__main__":
    main()
