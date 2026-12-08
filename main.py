import datetime
from auth import authentication
from modules import akun_keuangan, transaksi, topup, tagihan
from utils.formatter import (
    bersihkan_layar,
    console,
    jeda,
    pilih_opsi,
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
    """Butir menu yang membuka layar lain (tidak perlu jeda setelahnya)."""
    return (nama, deskripsi, fungsi, False)


def kelompok(nama):
    """Judul kelompok di dalam menu (tidak bisa dipilih, tidak diberi nomor)."""
    return (nama, None, None, None)


def jalankan(fungsi, tunggu=True):
    """Menjalankan satu aksi di layar bersih, dengan aman."""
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
    # Hanya butir yang bisa dipilih yang diberi nomor; kelompok hanya judul.
    pilihan_menu = [b for b in butir if b[2] is not None]

    tampil = []
    nomor = 0
    for nama, deskripsi, fungsi, _ in butir:
        if fungsi is None:
            tampil.append((None, nama))
        else:
            nomor += 1
            tampil.append((str(nomor), nama, deskripsi))
    tampil.append(("0", label_nol, ""))

    while True:
        bersihkan_layar()
        gambar_header()
        tampilkan_menu(judul, tampil, petunjuk="Ketik angka lalu Enter")
        if notifikasi:
            tampilkan_pesan(*notifikasi)
            notifikasi = None

        pilihan = tanya(f"Pilih menu (0-{len(pilihan_menu)})")

        if pilihan == "0":
            return
        if pilihan == "":
            # Enter kosong = gambar ulang layar (berguna setelah ukuran terminal diubah).
            continue
        if pilihan.isdecimal() and 1 <= int(pilihan) <= len(pilihan_menu):
            _, _, fungsi, tunggu = pilihan_menu[int(pilihan) - 1]
            if tunggu:
                jalankan(fungsi)
            else:
                fungsi()
        else:
            notifikasi = (f"Pilihan '{pilihan}' tidak ada. Ketik angka 0 sampai {len(pilihan_menu)}.", "error")


# ---------------------------------------------------------------------------
# Layar "tabel dulu": isi di atas, aksi di bawah
# ---------------------------------------------------------------------------

def menu_akun(user_id):
    def gambar():
        tampilkan_breadcrumb("DompetKu", "Akun & Saldo")
        akun_keuangan.lihat_akun_keuangan(user_id)

    loop_menu(
        "KELOLA AKUN",
        gambar,
        [
            aksi("Tambah Akun", "Rekening bank, e-wallet, tunai, dll.",
                 lambda: akun_keuangan.tambah_akun_keuangan(user_id)),
            aksi("Ubah Nama Akun", "Ganti nama akun yang sudah ada",
                 lambda: akun_keuangan.edit_akun_keuangan(user_id)),
            aksi("Nonaktifkan Akun", "Sembunyikan akun yang tidak dipakai",
                 lambda: akun_keuangan.nonaktifkan_akun(user_id)),
        ],
        "Kembali"
    )


def menu_tagihan(user_id):
    # Kalau ada tagihan jatuh tempo, tawarkan langsung untuk dibayar sebelum masuk ke menu.
    ditawarkan = jalankan(lambda: tagihan.tawarkan_bayar_jatuh_tempo(user_id), tunggu=False)
    if ditawarkan:
        jeda()

    def gambar():
        tampilkan_breadcrumb("DompetKu", "Tagihan")
        tagihan.tampilkan_tagihan(user_id)

    loop_menu(
        "TAGIHAN",
        gambar,
        [
            aksi("Tambah Tagihan", "Catat tagihan dan jatuh temponya",
                 lambda: tagihan.tambah_tagihan(user_id)),
            aksi("Bayar Tagihan", "Bayar dari saldo salah satu akunmu",
                 lambda: tagihan.bayar_tagihan(user_id)),
            aksi("Hapus Tagihan", "Hapus tagihan dari daftar",
                 lambda: tagihan.hapus_tagihan(user_id)),
        ],
        "Kembali"
    )


def menu_rutin(user_id):
    def gambar():
        tampilkan_breadcrumb("DompetKu", "Transaksi Rutin")
        tagihan.tampilkan_transaksi_rutin(user_id)

    loop_menu(
        "TRANSAKSI RUTIN",
        gambar,
        [
            aksi("Tambah Transaksi Rutin", "Gaji bulanan, kos, langganan, dll.",
                 lambda: tagihan.tambah_transaksi_rutin(user_id)),
            aksi("Catat Sekarang", "Masukkan yang sudah waktunya ke saldo",
                 lambda: tagihan.catat_transaksi_rutin(user_id)),
            aksi("Hapus Transaksi Rutin", "Hapus dari daftar",
                 lambda: tagihan.hapus_transaksi_rutin(user_id)),
        ],
        "Kembali"
    )


def menu_profil(user_id):
    def gambar():
        tampilkan_breadcrumb("DompetKu", "Profil & Password")
        authentication.lihat_profil(user_id)

    loop_menu(
        "PROFIL",
        gambar,
        [
            aksi("Ubah Password", "Ganti password akunmu",
                 lambda: authentication.ubah_password(user_id)),
        ],
        "Kembali"
    )


def kirim_uang(user_id):
    """Satu pintu untuk semua jenis transfer."""
    tujuan = pilih_opsi(
        "KIRIM UANG",
        [("sendiri", "Ke akun sendiri", "Pindahkan dana antar akun milikmu"),
         ("user", "Ke user lain", "Kirim lewat username")],
        pesan="Kirim ke mana"
    )
    if tujuan == "sendiri":
        topup.transfer_antar_akun(user_id)
    elif tujuan == "user":
        topup.transfer_ke_user(user_id)


# ---------------------------------------------------------------------------
# Menu Utama & layar awal
# ---------------------------------------------------------------------------

def dashboard(user, notifikasi=None):
    """Layar utama setelah login. Kembali ke pemanggil saat user memilih Keluar Akun."""
    user_id = user["user_id"]

    def gambar_header():
        total, jumlah_akun = akun_keuangan.ringkasan_saldo(user_id)
        tampilkan_ringkasan(sapaan(), user["nama"], total, jumlah_akun)
        if total == 0:
            tampilkan_pesan("Saldo masih kosong. Mulai dengan memilih Top-up Saldo.", "info")
        # Pengingat: muncul di bawah ringkasan selama masih relevan.
        terlambat, segera = tagihan.hitung_tagihan_mendesak(user_id)
        if terlambat:
            tampilkan_pesan(f"{terlambat} tagihan sudah lewat jatuh tempo. Buka menu Tagihan untuk membayar.", "error")
        if segera:
            tampilkan_pesan(f"{segera} tagihan akan jatuh tempo dalam waktu dekat.", "warning")
        rutin_siap = tagihan.hitung_rutin_siap(user_id)
        if rutin_siap:
            tampilkan_pesan(f"{rutin_siap} transaksi rutin siap dicatat (Transaksi Rutin > Catat Sekarang).", "info")

    loop_menu(
        "MENU UTAMA",
        gambar_header,
        [
            kelompok("Uang"),
            aksi("Catat Pemasukan", "Uang masuk: gaji, uang saku, dll.",
                 lambda: transaksi.tambah_pemasukan(user_id)),
            aksi("Catat Pengeluaran", "Uang keluar: belanja, makan, transport",
                 lambda: transaksi.tambah_pengeluaran(user_id)),
            aksi("Top-up Saldo", "Isi saldo Dompet Utama",
                 lambda: topup.topup(user_id)),
            aksi("Kirim Uang", "Ke akun sendiri atau ke user lain",
                 lambda: kirim_uang(user_id)),
            kelompok("Lihat"),
            aksi("Riwayat Transaksi", "Semua uang masuk dan keluar",
                 lambda: transaksi.lihat_transaksi(user_id)),
            buka("Akun & Saldo", "Lihat saldo, tambah atau ubah akun",
                 lambda: menu_akun(user_id)),
            kelompok("Tagihan"),
            buka("Tagihan", "Catat, bayar, dan pantau jatuh tempo",
                 lambda: menu_tagihan(user_id)),
            buka("Transaksi Rutin", "Gaji bulanan, kos, langganan",
                 lambda: menu_rutin(user_id)),
            kelompok("Pengaturan"),
            buka("Profil & Password", "Lihat profil dan ganti password",
                 lambda: menu_profil(user_id)),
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
            # Setelah daftar berhasil, langsung masuk ke Menu Utama (tidak perlu login ulang).
            user = jalankan(authentication.registrasi_user, tunggu=False)
            if user:
                dashboard(user, notifikasi=(f"Akun berhasil dibuat. Selamat datang, {user['nama']}!", "success"))
                notifikasi = ("Anda telah keluar dari akun. Sampai jumpa lagi!", "info")
            else:
                jeda()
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
