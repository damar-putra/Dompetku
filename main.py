from auth import authentication
from modules import akun_keuangan, transaksi

from utils.formatter import (
    console,
    tampilkan_header,
    tampilkan_menu,
    tampilkan_pesan
)

def menu_sebelum_login():
    """Menu yang muncul sebelum pengguna login."""

    tampilkan_header(
        "DOMPETKU",
        "Selamat datang di Aplikasi DompetKu! Silakan pilih menu di bawah ini."
    )

    tampilkan_menu(
        "MENU UTAMA",
        [
            ("1", "Registrasi User"),
            ("2", "Login User"),
            ("3", "Keluar")
        ]
    )

def menu_dashboard(user):
    while True:
        tampilkan_header(
            "DOMPETKU",
            f"Dashboard Pengguna | Halo, {user['nama']}"
        )

        tampilkan_menu(
            "DASHBOARD",
            [
                ("1", "Lihat Akun Keuangan"),
                ("2", "Tambah Akun Keuangan"),
                ("3", "Edit Nama Akun Keuangan"),
                ("4", "Manajemen Transaksi"),
                ("5", "Nonaktifkan Akun"),
                ("6", "Logout")
            ]
        )


        pilihan = console.input("\n[bold cyan]Pilihan menu[/bold cyan] [dim]>> [/dim]")

        if pilihan == "1":
            akun_keuangan.lihat_akun_keuangan(user["user_id"])
        elif pilihan == "2":
            akun_keuangan.tambah_akun_keuangan(user["user_id"])
        elif pilihan == "3":
            akun_keuangan.edit_nama_akun(user["user_id"])
        elif pilihan == "4":
            print("\n --- Menu Transaksi ---")
            print("1. Tambah Pemasukan")
            print("2. Tambah Pengeluaran")
            sub_pilihan = input("Pilih menu transaksi: ")
            if sub_pilihan == "1":
                transaksi.tambah_pemasukan(user["user_id"])
            elif sub_pilihan == "2":
                transaksi.tambah_pengeluaran(user["user_id"])
            else:
                print("\n>> Pilihan tidak valid!")
                continue
        elif pilihan == "5":
            akun_keuangan.nonaktifkan_akun(user["user_id"])
        elif pilihan == "6":
            print("\n[INFO] Anda telah logout.")
            break
        else:
            print("\n>> Pilihan tidak valid!")
            continue

def main():
    while True:
        menu_sebelum_login()
        pilihan = input("Pilih menu (1-3): ")

        if pilihan == "1":
            authentication.registrasi_user()

        elif pilihan == "2":
            user_aktif = authentication.login_user()
            if user_aktif:
                menu_dashboard(user_aktif)
            else:
                input("\nTekan Enter untuk mencoba lagi...")

        elif pilihan == "3":
            print("Terima kasih telah menggunakan Aplikasi DompetKu. Sampai jumpa!")
            break
        else:
            print(">> Pilihan tidak valid. Silakan coba lagi.")
            continue

if __name__ == "__main__":
    main()
    from auth import authentication
from modules import akun_keuangan, transaksi, topup

from utils.formatter import (
    console,
    tampilkan_header,
    tampilkan_menu,
    tampilkan_pesan
)

def jalankan_aman(fungsi, *args):
    """Menjalankan satu fitur; jika terjadi error tak terduga (misalnya data JSON tidak lengkap),
    tampilkan pesan lalu kembali ke menu, bukan menutup aplikasi."""
    try:
        fungsi(*args)
    except (KeyboardInterrupt, EOFError):
        print()
        tampilkan_pesan("Proses dibatalkan.", "warning")
    except Exception as e:
        tampilkan_pesan(
            f"Terjadi kesalahan tak terduga: {type(e).__name__}: {e}\n"
            "Data yang belum tersimpan tidak diubah. Silakan coba lagi.",
            "error"
        )

def menu_sebelum_login():
    """Menu yang muncul sebelum pengguna login."""

    tampilkan_header(
        "DOMPETKU",
        "Selamat datang di Aplikasi DompetKu! Silakan pilih menu di bawah ini."
    )

    tampilkan_menu(
        "MENU UTAMA",
        [
            ("1", "Registrasi User"),
            ("2", "Login User"),
            ("3", "Keluar")
        ]
    )

def menu_transaksi(user):
    """Submenu transaksi: saldo, pemasukan/pengeluaran, top-up, transfer, dan riwayat."""
    user_id = user["user_id"]

    while True:
        tampilkan_menu(
            "MANAJEMEN TRANSAKSI",
            [
                ("1", "Lihat Saldo Akun"),
                ("2", "Tambah Pemasukan"),
                ("3", "Tambah Pengeluaran"),
                ("4", "Top-up Dompetku"),
                ("5", "Transfer Antar Akun Sendiri"),
                ("6", "Transfer ke User Lain (Username)"),
                ("7", "Riwayat Transaksi"),
                ("8", "Kembali")
            ]
        )

        pilihan = console.input("\n[bold cyan]Pilihan menu[/bold cyan] [dim]>> [/dim]").strip()

        if pilihan == "1":
            jalankan_aman(transaksi.lihat_saldo, user_id)
        elif pilihan == "2":
            jalankan_aman(transaksi.tambah_pemasukan, user_id)
        elif pilihan == "3":
            jalankan_aman(transaksi.tambah_pengeluaran, user_id)
        elif pilihan == "4":
            jalankan_aman(topup.topup, user_id)
        elif pilihan == "5":
            jalankan_aman(topup.transfer_antar_akun, user_id)
        elif pilihan == "6":
            jalankan_aman(topup.transfer_ke_user, user_id)
        elif pilihan == "7":
            jalankan_aman(transaksi.lihat_transaksi, user_id)
        elif pilihan == "8":
            break
        else:
            tampilkan_pesan("Pilihan tidak valid!", "error")

def menu_dashboard(user):
    while True:
        tampilkan_header(
            "DOMPETKU",
            f"Dashboard Pengguna | Halo, {user['nama']}"
        )

        tampilkan_menu(
            "DASHBOARD",
            [
                ("1", "Lihat Akun Keuangan"),
                ("2", "Tambah Akun Keuangan"),
                ("3", "Edit Nama Akun Keuangan"),
                ("4", "Manajemen Transaksi"),
                ("5", "Nonaktifkan Akun"),
                ("6", "Logout")
            ]
        )


        pilihan = console.input("\n[bold cyan]Pilihan menu[/bold cyan] [dim]>> [/dim]")

        if pilihan == "1":
            jalankan_aman(akun_keuangan.lihat_akun_keuangan, user["user_id"])
        elif pilihan == "2":
            jalankan_aman(akun_keuangan.tambah_akun_keuangan, user["user_id"])
        elif pilihan == "3":
            jalankan_aman(akun_keuangan.edit_akun_keuangan, user["user_id"])
        elif pilihan == "4":
            menu_transaksi(user)
        elif pilihan == "5":
            jalankan_aman(akun_keuangan.nonaktifkan_akun, user["user_id"])
        elif pilihan == "6":
            print("\n[INFO] Anda telah logout.")
            break
        else:
            print("\n>> Pilihan tidak valid!")
            continue

def main():
    while True:
        menu_sebelum_login()
        pilihan = input("Pilih menu (1-3): ")

        if pilihan == "1":
            authentication.registrasi_user()

        elif pilihan == "2":
            user_aktif = authentication.login_user()
            if user_aktif:
                menu_dashboard(user_aktif)
            else:
                input("\nTekan Enter untuk mencoba lagi...")

        elif pilihan == "3":
            print("Terima kasih telah menggunakan Aplikasi DompetKu. Sampai jumpa!")
            break
        else:
            print(">> Pilihan tidak valid. Silakan coba lagi.")
            continue

if __name__ == "__main__":
    main()