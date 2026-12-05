import getpass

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


# ---------------------------------------------------------------------------
# Dasar: lebar, cetak, bersihkan layar
# ---------------------------------------------------------------------------

def lebar():
    """Lebar konten saat ini (mengikuti ukuran terminal pada saat dipanggil)."""
    return max(20, min(console.width, LEBAR_MAKS))


def cetak(renderable):
    """Cetak apa pun (panel, tabel, teks) dengan lebar dibatasi lebar().

    Tabel yang tidak mungkin muat tanpa memotong isinya otomatis ditampilkan
    sebagai kartu bertumpuk (lihat TabelData.sebagai_kartu).
    """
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
    if lebar() >= lebar_logo + 8:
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
            teks.append("  ›  ", style="dim")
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


def tampilkan_menu(judul, daftar_menu, petunjuk=None):
    """Panel menu.

    daftar_menu: list berisi (nomor, nama) atau (nomor, nama, deskripsi).
    petunjuk   : teks kecil di tepi bawah panel (opsional).
    """
    # Di terminal sempit, kolom deskripsi hanya akan terpotong jadi "Ke…", jadi disembunyikan.
    pakai_deskripsi = lebar() >= 56

    tabel = Table.grid(padding=(0, 2), expand=True)
    tabel.add_column(style="bold cyan", justify="right", no_wrap=True)
    tabel.add_column(style="white", no_wrap=True, ratio=None if pakai_deskripsi else 1)
    if pakai_deskripsi:
        tabel.add_column(style="dim", ratio=1)

    for butir in daftar_menu:
        nomor, nama = butir[0], butir[1]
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

    baris = Table.grid(padding=(0, 1), expand=True)
    baris.add_column(no_wrap=True)
    baris.add_column(ratio=1)
    baris.add_row(Text(f" {ikon}", style=f"bold {warna}"), Text(str(pesan), style=warna))
    cetak(baris)


def tampilkan_judul(teks):
    """Judul bagian: garis dengan teks di tengah."""
    console.print()
    cetak(Rule(Text(teks, style="bold cyan"), style="bright_blue"))
    console.print()


def tampilkan_detail(judul, baris, warna="bright_blue"):
    """Panel berisi pasangan label-nilai (konfirmasi, struk, detail).

    baris: list (label, nilai). Nilai boleh str atau Text berwarna.
    warna: warna garis tepi, misal 'green' untuk berhasil, 'yellow' untuk konfirmasi.
    """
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
    """Membuat tabel Rich. Isi dengan tambah_baris(), tampilkan dengan cetak(tabel).

    rata_kanan: nama kolom angka (nominal, saldo). Isinya dirata-kanankan dan
                TIDAK PERNAH dipotong.
    """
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


def ambil_password(pesan):
    """Input password tersembunyi dengan label bergaya."""
    console.print(Text(pesan, style="bold cyan"), end="")
    return getpass.getpass("")


def tanya(pesan="Pilihan menu"):
    """Prompt pilihan menu. Mengembalikan teks yang sudah di-strip."""
    return console.input(
        Text.assemble(("\n" + pesan, "bold cyan"), (" › ", "dim"))
    ).strip()


def konfirmasi(pesan):
    """Pertanyaan ya/tidak. True kalau user menjawab y / ya."""
    jawaban = ambil_input(f"{pesan} (y/n): ").strip().lower()
    return jawaban in ("y", "ya")


def jeda(pesan="Tekan Enter untuk kembali ke menu..."):
    """Tahan layar supaya hasil sebuah aksi sempat dibaca."""
    console.input(Text("\n" + pesan, style="dim"))
