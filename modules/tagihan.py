from datetime import datetime
from config.settings import FILE_TAGIHAN, FORMAT_TANGGAL, HARI_PENGINGAT_TAGIHAN
from modules.transaksi import (
    JENIS_PENGELUARAN,
    buat_mutasi,
    hitung_saldo_akun,
    kunci_data,
    pilih_akun,
    simpan_mutasi,
)
from utils.formatter import (
    ambil_input,
    berwarna,
    buat_tabel,
    cetak,
    format_rupiah,
    konfirmasi,
    panah,
    tambah_baris,
    tampilkan_detail,
    tampilkan_judul,
    tampilkan_pesan,
)
from utils.storage import baca_json, simpan_json

JENIS_RUTIN = ("Pemasukan", "Pengeluaran")
PERIODE_RUTIN = ("Harian", "Mingguan", "Bulanan")

STATUS_BELUM = "Belum Dibayar"
STATUS_LUNAS = "Lunas"


# ---------------------------------------------------------------------------
# Data
# ---------------------------------------------------------------------------

def data_kosong():
    return {"tagihan": [], "transaksi_rutin": []}


def muat_data():
    """Baca file tagihan. File belum ada / rusak / bentuknya salah -> data kosong."""
    data = baca_json(FILE_TAGIHAN)
    if not isinstance(data, dict):
        return data_kosong()
    for kunci in ("tagihan", "transaksi_rutin"):
        if not isinstance(data.get(kunci), list):
            data[kunci] = []
    return data


def simpan_data(data):
    simpan_json(FILE_TAGIHAN, data)


def buat_id_baru(daftar):
    """ID baru = ID terbesar + 1 (aman walaupun ada data yang dihapus)."""
    return max((item.get("id", 0) for item in daftar), default=0) + 1


def tagihan_milik(data, user_id):
    return [t for t in data["tagihan"] if t.get("user_id") == user_id]


def transaksi_milik(data, user_id):
    return [t for t in data["transaksi_rutin"] if t.get("user_id") == user_id]


def _cari(daftar, user_id, id_item):
    """Satu item berdasarkan id, hanya kalau milik user ini."""
    return next(
        (item for item in daftar if item.get("user_id") == user_id and item.get("id") == id_item),
        None,
    )


# ---------------------------------------------------------------------------
# Input
# ---------------------------------------------------------------------------

def input_angka_positif(prompt):
    """Minta angka > 0 sampai valid. Boleh '150.000' atau 'Rp150.000'. None = dibatalkan (Enter kosong)."""
    while True:
        teks = ambil_input(prompt).strip().lower()
        if teks == "":
            tampilkan_pesan("Dibatalkan.", "info")
            return None
        teks = teks.replace("rp", "").replace(".", "").replace(",", "").replace(" ", "")
        if not teks.isdecimal():
            tampilkan_pesan("Jumlah harus berupa angka! (kosongkan untuk batal)", "error")
            continue
        angka = int(teks)
        if angka <= 0:
            tampilkan_pesan("Jumlah harus lebih dari 0!", "error")
            continue
        return angka


def input_tanggal(prompt):
    """Minta tanggal DD-MM-YYYY sampai valid. None = dibatalkan (Enter kosong)."""
    while True:
        teks = ambil_input(prompt).strip()
        if teks == "":
            tampilkan_pesan("Dibatalkan.", "info")
            return None
        try:
            datetime.strptime(teks, FORMAT_TANGGAL)
            return teks
        except ValueError:
            tampilkan_pesan("Format tanggal salah! Contoh: 25-12-2026 (kosongkan untuk batal)", "error")


def input_pilihan(prompt, pilihan):
    """Minta salah satu dari `pilihan` (tidak peka huruf besar/kecil). None = dibatalkan."""
    while True:
        teks = ambil_input(prompt).strip().capitalize()
        if teks == "":
            tampilkan_pesan("Dibatalkan.", "info")
            return None
        if teks in pilihan:
            return teks
        tampilkan_pesan(f"Pilihan harus salah satu dari: {', '.join(pilihan)}.", "error")


def input_id(prompt):
    """Minta ID berupa angka. None kalau kosong (batal) atau bukan angka."""
    teks = ambil_input(prompt).strip()
    if teks == "":
        tampilkan_pesan("Dibatalkan.", "info")
        return None
    if not teks.isdecimal():
        tampilkan_pesan("ID harus berupa angka!", "error")
        return None
    return int(teks)


# ---------------------------------------------------------------------------
# Status jatuh tempo
# ---------------------------------------------------------------------------

def _sisa_hari(item):
    """Hari sampai jatuh tempo (negatif = sudah lewat). None kalau tanggalnya tidak terbaca."""
    try:
        tempo = datetime.strptime(item["jatuh_tempo"], FORMAT_TANGGAL).date()
    except (KeyError, ValueError, TypeError):
        return None
    return (tempo - datetime.now().date()).days


def status_tampil(item):
    """(teks, warna) untuk kolom Status. Terlambat / Segera dihitung dari tanggal hari ini."""
    if item.get("status") == STATUS_LUNAS:
        return STATUS_LUNAS, "green"
    sisa = _sisa_hari(item)
    if sisa is not None and sisa < 0:
        return f"Terlambat {-sisa} hari", "bold red"
    if sisa is not None and sisa <= HARI_PENGINGAT_TAGIHAN:
        return ("Jatuh tempo hari ini" if sisa == 0 else f"Segera ({sisa} hari lagi)"), "yellow"
    return STATUS_BELUM, "white"


def hitung_tagihan_mendesak(user_id):
    """(jumlah terlambat, jumlah segera jatuh tempo) untuk tagihan yang belum lunas. Dipakai pengingat dashboard."""
    terlambat = segera = 0
    for item in tagihan_milik(muat_data(), user_id):
        if item.get("status") == STATUS_LUNAS:
            continue
        sisa = _sisa_hari(item)
        if sisa is None:
            continue
        if sisa < 0:
            terlambat += 1
        elif sisa <= HARI_PENGINGAT_TAGIHAN:
            segera += 1
    return terlambat, segera


def _urutan(item):
    """Belum lunas dulu (jatuh tempo terdekat di atas), lalu yang sudah lunas."""
    sisa = _sisa_hari(item)
    return (item.get("status") == STATUS_LUNAS, sisa if sisa is not None else 10 ** 9, item.get("id", 0))


# ---------------------------------------------------------------------------
# Tagihan
# ---------------------------------------------------------------------------

def tambah_tagihan(user_id):
    tampilkan_judul("Tambah Tagihan")

    nama = ambil_input("Nama tagihan: ").strip()
    if not nama:
        tampilkan_pesan("Nama tagihan tidak boleh kosong!", "error")
        return

    jumlah = input_angka_positif("Jumlah tagihan: Rp")
    if jumlah is None:
        return

    tanggal = input_tanggal("Tanggal jatuh tempo (DD-MM-YYYY): ")
    if tanggal is None:
        return

    # Baca-ubah-simpan dalam satu kunci supaya tidak menimpa perubahan proses lain.
    with kunci_data():
        data = muat_data()
        data["tagihan"].append({
            "id": buat_id_baru(data["tagihan"]),
            "user_id": user_id,
            "nama": nama,
            "jumlah": jumlah,
            "jatuh_tempo": tanggal,
            "status": STATUS_BELUM,
        })
        simpan_data(data)

    tampilkan_pesan("Tagihan berhasil ditambahkan!", "success")


def tampilkan_tagihan(user_id):
    """Tampilkan tagihan milik user. Mengembalikan daftar tagihan yang ditampilkan."""
    daftar = sorted(tagihan_milik(muat_data(), user_id), key=_urutan)

    if not daftar:
        tampilkan_pesan("Belum ada tagihan.", "info")
        return daftar

    tabel = buat_tabel(
        "DAFTAR TAGIHAN",
        ["ID", "Nama", "Jumlah", "Jatuh Tempo", "Status"],
        rata_kanan=("Jumlah",)
    )
    tabel.show_lines = False
    belum_lunas = 0
    for item in daftar:
        teks_status, warna = status_tampil(item)
        if item.get("status") != STATUS_LUNAS:
            belum_lunas += item["jumlah"]
        tambah_baris(
            tabel,
            item["id"],
            item["nama"],
            format_rupiah(item["jumlah"]),
            item["jatuh_tempo"],
            berwarna(teks_status, warna)
        )
    tabel.caption = f"Belum dibayar: {format_rupiah(belum_lunas)}"
    tabel.caption_style = "dim"
    cetak(tabel)
    return daftar


def bayar_tagihan(user_id):
    """Bayar tagihan dari saldo salah satu akun."""
    if not tampilkan_tagihan(user_id):
        return

    id_tagihan = input_id("\nID tagihan yang dibayar (Enter untuk batal): ")
    if id_tagihan is None:
        return

    tagihan = _cari(muat_data()["tagihan"], user_id, id_tagihan)
    if tagihan is None:
        tampilkan_pesan("Tagihan tidak ditemukan!", "error")
        return
    if tagihan.get("status") == STATUS_LUNAS:
        tampilkan_pesan("Tagihan sudah dibayar!", "warning")
        return

    akun_id = pilih_akun(user_id, "pembayaran")
    if not akun_id:
        return

    jumlah = tagihan["jumlah"]
    saldo = hitung_saldo_akun(user_id, akun_id)
    if jumlah > saldo:
        tampilkan_pesan(f"Saldo tidak mencukupi! (Kurang {format_rupiah(jumlah - saldo)})", "error")
        return

    tampilkan_detail(
        "Konfirmasi Pembayaran",
        [
            ("Tagihan", tagihan["nama"]),
            ("Jumlah", format_rupiah(jumlah)),
            ("Saldo akun", f"{format_rupiah(saldo)} {panah()} {format_rupiah(saldo - jumlah)}"),
        ],
        warna="yellow"
    )
    if not konfirmasi("Bayar tagihan ini?"):
        tampilkan_pesan("Pembayaran dibatalkan.", "info")
        return

    mutasi = buat_mutasi(
        user_id, akun_id, JENIS_PENGELUARAN, "Tagihan", jumlah,
        f"Bayar tagihan: {tagihan['nama']}"
    )

    try:
        with kunci_data():
            # Periksa ulang di dalam kunci: saldo / tagihan bisa berubah sejak layar konfirmasi.
            saldo_terbaru = hitung_saldo_akun(user_id, akun_id)
            if jumlah > saldo_terbaru:
                tampilkan_pesan(f"Saldo berubah dan tidak lagi mencukupi ({format_rupiah(saldo_terbaru)}).", "error")
                return

            data = muat_data()
            item = _cari(data["tagihan"], user_id, id_tagihan)
            if item is None or item.get("status") == STATUS_LUNAS:
                tampilkan_pesan("Tagihan sudah berubah (dihapus atau sudah dibayar). Pembayaran dibatalkan.", "error")
                return

            simpan_mutasi([mutasi])
            try:
                item["status"] = STATUS_LUNAS
                item["tanggal_bayar"] = datetime.now().strftime(FORMAT_TANGGAL)
                item["akun_id"] = akun_id
                item["transaksi_id"] = mutasi["transaksi_id"]
                simpan_data(data)
            except Exception as e:
                tampilkan_pesan(
                    f"Saldo sudah terpotong (ID transaksi {mutasi['transaksi_id']}) tetapi status tagihan "
                    f"gagal diperbarui: {e}. Jangan bayar ulang.",
                    "warning"
                )
                return
    except Exception as e:
        tampilkan_pesan(f"Pembayaran gagal, tidak ada perubahan data. ({e})", "error")
        return

    tampilkan_detail(
        "Tagihan Lunas",
        [
            ("ID Transaksi", mutasi["transaksi_id"]),
            ("Tagihan", tagihan["nama"]),
            ("Dibayar", format_rupiah(jumlah)),
            ("Saldo akun sekarang", format_rupiah(hitung_saldo_akun(user_id, akun_id))),
        ],
        warna="green"
    )


def hapus_tagihan(user_id):
    if not tampilkan_tagihan(user_id):
        return

    id_tagihan = input_id("\nID tagihan yang dihapus (Enter untuk batal): ")
    if id_tagihan is None:
        return

    tagihan = _cari(muat_data()["tagihan"], user_id, id_tagihan)
    if tagihan is None:
        tampilkan_pesan("Tagihan tidak ditemukan!", "error")
        return

    peringatan = ""
    if tagihan.get("status") != STATUS_LUNAS:
        peringatan = " (belum dibayar)"
    if not konfirmasi(f"Hapus tagihan '{tagihan['nama']}'{peringatan}?"):
        tampilkan_pesan("Penghapusan dibatalkan.", "info")
        return

    with kunci_data():
        data = muat_data()
        item = _cari(data["tagihan"], user_id, id_tagihan)
        if item is None:
            tampilkan_pesan("Tagihan sudah tidak ada.", "error")
            return
        data["tagihan"].remove(item)
        simpan_data(data)

    tampilkan_pesan("Tagihan berhasil dihapus! Riwayat transaksi pembayarannya (jika ada) tetap tersimpan.", "success")


# ---------------------------------------------------------------------------
# Transaksi rutin
# ---------------------------------------------------------------------------

def tambah_transaksi_rutin(user_id):
    tampilkan_judul("Tambah Transaksi Rutin")

    nama = ambil_input("Nama transaksi: ").strip()
    if not nama:
        tampilkan_pesan("Nama transaksi tidak boleh kosong!", "error")
        return

    jenis = input_pilihan("Jenis (Pemasukan/Pengeluaran): ", JENIS_RUTIN)
    if jenis is None:
        return

    jumlah = input_angka_positif("Jumlah: Rp")
    if jumlah is None:
        return

    periode = input_pilihan("Periode (Harian/Mingguan/Bulanan): ", PERIODE_RUTIN)
    if periode is None:
        return

    with kunci_data():
        data = muat_data()
        data["transaksi_rutin"].append({
            "id": buat_id_baru(data["transaksi_rutin"]),
            "user_id": user_id,
            "nama": nama,
            "jenis": jenis,
            "jumlah": jumlah,
            "periode": periode,
        })
        simpan_data(data)

    tampilkan_pesan("Transaksi rutin berhasil ditambahkan!", "success")


def tampilkan_transaksi_rutin(user_id):
    """Tampilkan transaksi rutin milik user. Mengembalikan daftar yang ditampilkan."""
    daftar = transaksi_milik(muat_data(), user_id)

    if not daftar:
        tampilkan_pesan("Belum ada transaksi rutin.", "info")
        return daftar

    tabel = buat_tabel(
        "DAFTAR TRANSAKSI RUTIN",
        ["ID", "Nama", "Jenis", "Jumlah", "Periode"],
        rata_kanan=("Jumlah",)
    )
    tabel.show_lines = False
    for item in daftar:
        masuk = item.get("jenis") == "Pemasukan"
        tambah_baris(
            tabel,
            item["id"],
            item["nama"],
            berwarna(item["jenis"], "green" if masuk else "red"),
            format_rupiah(item["jumlah"]),
            item["periode"]
        )
    cetak(tabel)
    return daftar


def hapus_transaksi_rutin(user_id):
    if not tampilkan_transaksi_rutin(user_id):
        return

    id_transaksi = input_id("\nID transaksi yang dihapus (Enter untuk batal): ")
    if id_transaksi is None:
        return

    transaksi = _cari(muat_data()["transaksi_rutin"], user_id, id_transaksi)
    if transaksi is None:
        tampilkan_pesan("Transaksi tidak ditemukan!", "error")
        return
    if not konfirmasi(f"Hapus transaksi rutin '{transaksi['nama']}'?"):
        tampilkan_pesan("Penghapusan dibatalkan.", "info")
        return

    with kunci_data():
        data = muat_data()
        item = _cari(data["transaksi_rutin"], user_id, id_transaksi)
        if item is None:
            tampilkan_pesan("Transaksi sudah tidak ada.", "error")
            return
        data["transaksi_rutin"].remove(item)
        simpan_data(data)

    tampilkan_pesan("Transaksi berhasil dihapus!", "success")
