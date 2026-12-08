import getpass
import os
import sys

from rich import box
from rich.cells import cell_len
from rich.console import Console, Group
from rich.constrain import Constrain
from rich.markup import escape
from rich.panel import Panel
from rich.rule import Rule
from rich.table import Table
from rich.text import Text


# Console utama Dompetku. 
console = Console(highlight=False)

LEBAR_MAKS = 90

LOGO = (
    "╔╦╗╔═╗╔╦╗╔═╗╔═╗╔╦╗╦╔═╦ ╦\n"
    " ║║║ ║║║║╠═╝║╣  ║ ╠╩╗║ ║\n"
    "═╩╝╚═╝╩ ╩╩  ╚═╝ ╩ ╩ ╩╚═╝"
)

GAYA_PESAN = {
    "success": ("✔", "green"),
    "error": ("✖", "red"),
    "warning": ("!", "yellow"),
    "info": ("i", "cyan"),
}

# Pengganti ASCII untuk simbol di atas, dipakai kalau terminal tidak mendukung UTF-8.
# Tanpa ini, simbol seperti ✔ bisa membuat program berhenti dengan UnicodeEncodeError.
IKON_ASCII = {"✔": "+", "✖": "x"}


# ---------------------------------------------------------------------------
# Dasar: lebar, cetak, bersihkan layar
# ---------------------------------------------------------------------------

def utf8_didukung():
    """True kalau terminal bisa menampilkan simbol Unicode (✔ › → dan garis kotak)."""
    return (console.encoding or "").lower().replace("-", "").startswith("utf")


def panah():
    """Panah untuk teks perubahan nilai, misal 'Rp1.000 → Rp500'."""
    return "→" if utf8_didukung() else "->"


def lebar():
    """Lebar konten saat ini (mengikuti ukuran terminal pada saat dipanggil)."""
    return max(20, min(console.width, LEBAR_MAKS))


def cetak(renderable):
    """Cetak apa pun (panel, tabel, teks) dengan lebar dibatasi lebar()."""
    if isinstance(renderable, TabelData) and renderable.lebar_minimum() > lebar():
        renderable = renderable.sebagai_kartu()
    console.print(Constrain(renderable, lebar()))


def bersihkan_layar():
    """Bersihkan layar. Tidak berefek kalau output bukan terminal (misal di-pipe)."""
    console.clear()


# ---------------------------------------------------------------------------
# Format & teks aman
# ---------------------------------------------------------------------------

def format_rupiah(angka):
    """1500000 -> 'Rp1.500.000' (negatif: '-Rp20.000')."""
    angka = int(angka)
    tanda = "-" if angka < 0 else ""
    return f"{tanda}Rp{abs(angka):,}".replace(",", ".")


def aman(teks):
    """Netralkan tanda [ ] pada teks user kalau terpaksa dimasukkan ke string markup."""
    return escape(str(teks))


def berwarna(teks, gaya):
    """Teks berwarna yang aman (tidak membaca markup). Contoh: berwarna('AKTIF', 'green')."""
    return Text(str(teks), style=gaya)


# ---------------------------------------------------------------------------
# Blok tampilan
# ---------------------------------------------------------------------------

def tampilkan_header(judul, subjudul=""):
    """Panel judul halaman."""
    teks = Text(justify="center")
    teks.append(judul, style="bold white")
    if subjudul:
        teks.append(f"\n{subjudul}", style="dim")

    console.print()
    cetak(Panel(teks, border_style="bright_blue", box=box.DOUBLE, padding=(0, 2)))


def tampilkan_banner(tagline=""):
    """Banner layar awal. Logo diganti teks biasa kalau terminal terlalu sempit."""
    teks = Text(justify="center")
    lebar_logo = max(len(baris) for baris in LOGO.splitlines())
    if utf8_didukung() and lebar() >= lebar_logo + 8:
        teks.append(LOGO, style="bold cyan")
    else:
        teks.append("DOMPETKU", style="bold cyan")
    if tagline:
        teks.append(f"\n\n{tagline}", style="dim")

    console.print()
    cetak(Panel(teks, border_style="bright_blue", box=box.DOUBLE, padding=(1, 2)))


def tampilkan_breadcrumb(*bagian):
    """Penunjuk posisi satu baris, misal: DOMPETKU › Dompet & Transfer."""
    teks = Text()
    for i, nama in enumerate(bagian):
        if i:
            teks.append("  ›  " if utf8_didukung() else "  >  ", style="dim")
        teks.append(nama, style="bold cyan" if i == len(bagian) - 1 else "dim")
    console.print()
    cetak(teks)


def tampilkan_ringkasan(sapaan, nama, total, jumlah_akun):
    """Panel dashboard: sapaan + total saldo."""
    isi = Text()
    isi.append(f"{sapaan}, ", style="white")
    isi.append(nama, style="bold white")
    isi.append("\n\nTotal saldo\n", style="dim")
    isi.append(format_rupiah(total), style="bold green" if total >= 0 else "bold red")
    isi.append(f"\n{jumlah_akun} akun aktif", style="dim")

    console.print()
    cetak(Panel(
        isi,
        title=Text("DOMPETKU", style="bold white"),
        border_style="bright_blue",
        box=box.DOUBLE,
        padding=(0, 2)
    ))


# Terminal setinggi ini (baris) atau lebih akan menampilkan judul kelompok di menu utama.
TINGGI_MIN_KELOMPOK = 32


def tampilkan_menu(judul, daftar_menu, petunjuk=None):
    """Panel menu.

    Butir dengan nomor None adalah judul kelompok: (None, "UANG")."""
    # Di terminal sempit, kolom deskripsi hanya akan terpotong jadi "Ke…", jadi disembunyikan.
    pakai_deskripsi = lebar() >= 56

    tabel = Table.grid(padding=(0, 2), expand=True)
    tabel.add_column(style="bold cyan", justify="right", no_wrap=True)
    tabel.add_column(style="white", no_wrap=True, ratio=None if pakai_deskripsi else 1)
    if pakai_deskripsi:
        tabel.add_column(style="dim", ratio=1)

    # Judul kelompok (nomor None) hanya ditampilkan kalau terminal cukup tinggi,
    # supaya menu panjang tidak terpotong di terminal yang pendek.
    pakai_kelompok = console.size.height >= TINGGI_MIN_KELOMPOK
    sudah_ada_isi = False

    for butir in daftar_menu:
        nomor, nama = butir[0], butir[1]
        if nomor is None:
            if pakai_kelompok:
                if sudah_ada_isi:
                    tabel.add_row(Text(""), Text(""), *([Text("")] if pakai_deskripsi else []))
                judul_kelompok = [Text(""), Text(nama.upper(), style="bold yellow")]
                if pakai_deskripsi:
                    judul_kelompok.append(Text(""))
                tabel.add_row(*judul_kelompok)
            continue
        sudah_ada_isi = True
        deskripsi = butir[2] if len(butir) > 2 else ""
        sel = [Text(f"[{nomor}]"), Text(nama)]
        if pakai_deskripsi:
            sel.append(Text(deskripsi))
        tabel.add_row(*sel)

    cetak(Panel(
        tabel,
        title=Text(judul, style="bold cyan"),
        subtitle=Text(petunjuk, style="dim") if petunjuk else None,
        border_style="bright_blue",
        box=box.ROUNDED,
        padding=(0, 2)
    ))


def tampilkan_pesan(pesan, jenis="info"):
    """Satu baris pesan berwarna dengan ikon. jenis: success | error | warning | info."""
    ikon, warna = GAYA_PESAN.get(jenis, GAYA_PESAN["info"])
    if not utf8_didukung():
        ikon = IKON_ASCII.get(ikon, ikon)

    baris = Table.grid(padding=(0, 1), expand=True)
    baris.add_column(no_wrap=True)
    baris.add_column(ratio=1)
    baris.add_row(Text(f" {ikon}", style=f"bold {warna}"), Text(str(pesan), style=warna))
    cetak(baris)


def tampilkan_judul(teks, batal=False):
    """Judul bagian: garis dengan teks di tengah.

    batal=True menambahkan petunjuk kecil bahwa mengosongkan isian lalu Enter = batal.
    Dipakai pada layar berisi isian (form), supaya user tahu cara keluar di tengah jalan.
    """
    console.print()
    cetak(Rule(Text(teks, style="bold cyan"), style="bright_blue"))
    if batal:
        cetak(Text("Kosongkan isian lalu tekan Enter untuk membatalkan.", style="dim", justify="center"))
    console.print()


def tampilkan_detail(judul, baris, warna="bright_blue"):
    """Panel berisi pasangan label-nilai (konfirmasi, struk, detail)."""
    grid = Table.grid(padding=(0, 2), expand=True)
    grid.add_column(style="dim", no_wrap=True)
    grid.add_column(ratio=1)
    for label, nilai in baris:
        grid.add_row(Text(str(label)), nilai if isinstance(nilai, Text) else Text(str(nilai)))

    console.print()
    cetak(Panel(
        grid,
        title=Text(judul, style=f"bold {warna}"),
        border_style=warna,
        box=box.ROUNDED,
        padding=(0, 2)
    ))


# ---------------------------------------------------------------------------
# Tabel
# ---------------------------------------------------------------------------

class TabelData(Table):
    """Table yang mengingat isi barisnya."""


    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.data = []  # list of (daftar Text, gaya_baris)

    def lebar_minimum(self):
        """Lebar terkecil yang dibutuhkan agar tidak ada isi yang terpotong."""
        total = 0
        for i, kolom in enumerate(self.columns):
            teks_sel = [str(kolom.header)] + [sel[i].plain for sel, _ in self.data]
            if kolom.no_wrap:
                # Kolom no_wrap harus muat utuh.
                total += max(cell_len(t) for t in teks_sel)
            else:
                # Kolom lain boleh membungkus, tapi tidak boleh memecah satu kata.
                total += max(cell_len(kata) for t in teks_sel for kata in (t.split() or [""]))
        n = len(self.columns)
        return total + 3 * n + 1  # padding 2 per kolom + garis pemisah (n + 1)

    def sebagai_kartu(self):
        """Satu panel berisi setiap baris sebagai daftar 'label  nilai'."""
        isi = []
        for i, (sel, gaya) in enumerate(self.data):
            if i:
                isi.append(Rule(style="dim"))
            grid = Table.grid(padding=(0, 2), expand=True)
            grid.add_column(style="dim", no_wrap=True)
            grid.add_column(ratio=1)
            for kolom, nilai in zip(self.columns, sel):
                grid.add_row(Text(str(kolom.header)), nilai, style=gaya)
            isi.append(grid)
        if self.caption:
            isi.append(Text(str(self.caption), style="dim", justify="center"))

        return Panel(
            Group(*isi),
            title=Text(str(self.title), style="bold cyan") if self.title else None,
            border_style="bright_blue",
            box=box.ROUNDED,
            padding=(0, 1)
        )


def buat_tabel(judul, kolom, rata_kanan=()):
    """Membuat tabel Rich."""
    tabel = TabelData(
        title=judul,
        title_style="bold cyan",
        box=box.ROUNDED,
        header_style="bold cyan",
        border_style="bright_blue",
        show_lines=True
    )

    for nama_kolom in kolom:
        angka = nama_kolom in rata_kanan
        tabel.add_column(
            nama_kolom,
            justify="right" if angka else "left",
            no_wrap=angka
        )

    return tabel


def tambah_baris(tabel, *sel, gaya=None):
    """Tambah satu baris ke tabel. str biasa dianggap teks polos (aman dari markup)."""
    sel = [s if isinstance(s, Text) else Text(str(s)) for s in sel]
    tabel.add_row(*sel, style=gaya)
    if isinstance(tabel, TabelData):
        tabel.data.append((sel, gaya))


# ---------------------------------------------------------------------------
# Input
# ---------------------------------------------------------------------------

def ambil_input(pesan):
    """Input bergaya. Mengembalikan teks apa adanya (belum di-strip)."""
    return console.input(Text(pesan, style="bold cyan"))


def _baca_tombol():
    """Baca satu tombol dari keyboard tanpa menampilkannya.

    Mengembalikan: karakter biasa, atau salah satu dari
    "ENTER", "BACKSPACE", "TAB", "BATAL" (Ctrl+C), "EOF" (Ctrl+D / Ctrl+Z),
    atau None untuk tombol yang diabaikan (panah, F1, dst).
    """
    if os.name == "nt":
        import msvcrt
        ch = msvcrt.getwch()
        if ch in ("\x00", "\xe0"):   
            msvcrt.getwch()
            return None
        if ch in ("\r", "\n"):
            return "ENTER"
        if ch in ("\x08", "\x7f"):
            return "BACKSPACE"
        if ch == "\t":
            return "TAB"
        if ch == "\x03":
            return "BATAL"
        if ch == "\x1a":
            return "EOF"
        return ch if ch.isprintable() else None

    import select
    fd = sys.stdin.fileno()
    byte = os.read(fd, 1)
    if not byte:
        return "EOF"
    b = byte[0]
    if b in (10, 13):
        return "ENTER"
    if b in (8, 127):
        return "BACKSPACE"
    if b == 9:
        return "TAB"
    if b == 3:
        return "BATAL"
    if b == 4:
        return "EOF"
    if b == 27:
        # Urutan escape (panah, Home, dst): buang sisanya.
        while select.select([fd], [], [], 0.02)[0]:
            os.read(fd, 32)
        return None
    if b < 32:
        return None
    # Karakter UTF-8 multi-byte: baca byte lanjutannya.
    if b >= 0xF0:
        panjang = 4
    elif b >= 0xE0:
        panjang = 3
    elif b >= 0xC0:
        panjang = 2
    else:
        panjang = 1
    data = byte
    while len(data) < panjang:
        sisa = os.read(fd, 1)
        if not sisa:
            break
        data += sisa
    ch = data.decode("utf-8", errors="ignore")
    return ch if ch and ch.isprintable() else None


def _gambar_password(pesan, isi, tampil, terakhir):
    """Gambar ulang satu baris input password. Mengembalikan panjang baris yang tergambar."""
    petunjuk = "  [Tab: sembunyikan]" if tampil else "  [Tab: lihat]"
    sisa = console.width - cell_len(pesan) - 1
    if sisa < len(petunjuk) + 8:
        petunjuk = ""   # terminal sempit: buang petunjuk supaya baris tidak membungkus
    ruang = max(1, sisa - len(petunjuk))

    tampilan = isi if tampil else "*" * len(isi)
    while cell_len(tampilan) > ruang:
        tampilan = tampilan[1:]   # tampilkan ujung kanan saja agar tetap satu baris

    sys.stdout.write("\r" + " " * max(0, terakhir) + "\r")
    sys.stdout.flush()
    teks = Text(pesan, style="bold cyan")
    teks.append(tampilan, style="white")
    teks.append(petunjuk, style="dim")
    console.print(teks, end="", soft_wrap=True, overflow="ignore", no_wrap=True)
    return cell_len(pesan) + cell_len(tampilan) + len(petunjuk)


def ambil_password(pesan):
    """Input password: tiap huruf tampil sebagai *. Tekan Tab untuk melihat / menyembunyikan isinya.

    Kalau input bukan terminal asli (misal di-pipe), dipakai getpass biasa.
    """
    interaktif = sys.stdin.isatty() and sys.stdout.isatty()
    if not interaktif:
        console.print(Text(pesan, style="bold cyan"), end="")
        return getpass.getpass("")

    if os.name != "nt":
        import termios
        import tty
        fd = sys.stdin.fileno()
        lama = termios.tcgetattr(fd)
        tty.setcbreak(fd)   # baca per tombol, tanpa echo
    else:
        lama = None

    isi = ""
    tampil = False
    panjang_baris = 0
    try:
        panjang_baris = _gambar_password(pesan, isi, tampil, panjang_baris)
        while True:
            tombol = _baca_tombol()
            if tombol == "ENTER":
                break
            if tombol == "BATAL":
                raise KeyboardInterrupt
            if tombol == "EOF":
                raise EOFError
            if tombol is None:
                continue
            if tombol == "TAB":
                tampil = not tampil
            elif tombol == "BACKSPACE":
                isi = isi[:-1]
            else:
                isi += tombol
            panjang_baris = _gambar_password(pesan, isi, tampil, panjang_baris)
    finally:
        if lama is not None:
            termios.tcsetattr(fd, termios.TCSADRAIN, lama) # type: ignore
        # Setelah selesai: sembunyikan petunjuk dan isi, lalu pindah baris.
        sys.stdout.write("\r" + " " * panjang_baris + "\r")
        sys.stdout.flush()
        console.print(Text(pesan, style="bold cyan"), Text("*" * len(isi) if isi else "", style="dim"), sep="")
    return isi


def pilih_opsi(judul, opsi, pesan="Pilih nomor"):
    """Menu pilihan bernomor sebagai pengganti mengetik teks. Mengembalikan nilai pilihan, atau None kalau batal."""
    rinci = []
    for butir in opsi:
        if isinstance(butir, str):
            rinci.append((butir, butir, ""))
        elif len(butir) == 2:
            rinci.append((butir[0], butir[1], ""))
        else:
            rinci.append(tuple(butir[:3]))

    tampilkan_menu(judul, [(str(i), label, desk) for i, (_, label, desk) in enumerate(rinci, 1)],
                   petunjuk="Enter untuk batal")
    while True:
        jawaban = ambil_input(f"{pesan} (1-{len(rinci)}, Enter untuk batal): ").strip()
        if jawaban == "":
            tampilkan_pesan("Dibatalkan.", "info")
            return None
        if jawaban.isdecimal() and 1 <= int(jawaban) <= len(rinci):
            return rinci[int(jawaban) - 1][0]
        tampilkan_pesan(f"Pilihan tidak ada. Ketik angka 1 sampai {len(rinci)}.", "error")


def tanya(pesan="Pilihan menu"):
    """Prompt pilihan menu. Mengembalikan teks yang sudah di-strip."""
    return console.input(
        Text.assemble(("\n" + pesan, "bold cyan"), (" › " if utf8_didukung() else " > ", "dim"))
    ).strip()


def konfirmasi(pesan):
    """Pertanyaan ya/tidak. True kalau user menjawab y / ya."""
    jawaban = ambil_input(f"{pesan} (y/n): ").strip().lower()
    return jawaban in ("y", "ya")


def jeda(pesan="Tekan Enter untuk kembali ke menu..."):
    """Tahan layar supaya hasil sebuah aksi sempat dibaca."""
    console.input(Text("\n" + pesan, style="dim"))
