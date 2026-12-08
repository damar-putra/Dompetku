import os

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

DATA_DIR = os.path.join(BASE_DIR, "data")

FILE_AKUN_USER = os.path.join(DATA_DIR, "akun_user.json")

FILE_AKUN_KEUANGAN = os.path.join(DATA_DIR, "akun_keuangan.json")

FILE_TRANSAKSI = os.path.join(DATA_DIR, "transaksi.json")

FILE_TAGIHAN = os.path.join(DATA_DIR, "tagihan.json")

MAKS_PERCOBAAN_LOGIN = 3

DURASI_BLOKIR_LOGIN = 60

FORMAT_TANGGAL = "%d-%m-%Y"

HARI_PENGINGAT_TAGIHAN = 3

BATAS_RIWAYAT = 20

PASSWORD_UNTUK_TRANSFER = True