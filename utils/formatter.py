from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.text import Text
from rich import box
from rich.markup import escape


# Console utama Dompetku
console = Console()


def tampilkan_header(judul, subjudul=""):
    """Menampilkan judul halaman."""

    teks = Text()
    teks.append(judul, style="bold white")

    if subjudul:
        teks.append(f"\n{subjudul}", style="dim")

    console.print()
    console.print(
        Panel.fit(
            teks,
            border_style="bright_blue",
            box=box.DOUBLE,
            padding=(1, 4)
        )
    )


def tampilkan_menu(judul, daftar_menu):
    """Menampilkan daftar menu dalam panel."""

    tabel = Table.grid(padding=(0, 2))
    tabel.add_column(style="bold cyan", justify="right")
    tabel.add_column(style="white")

    for nomor, nama_menu in daftar_menu:
        tabel.add_row(f"[{nomor}]", nama_menu)

    console.print(
        Panel(
            tabel,
            title=f"[bold cyan]{judul}[/bold cyan]",
            border_style="bright_blue",
            box=box.ROUNDED,
            padding=(1, 2)
        )
    )


def tampilkan_pesan(pesan, jenis="info"):
    """Menampilkan pesan berdasarkan jenisnya."""

    warna = {
        "success": "green",
        "error": "red",
        "warning": "yellow",
        "info": "cyan"
    }

    ikon = {
        "success": "SUCCESS",
        "error": "ERROR",
        "warning": "WARNING",
        "info": "INFO"
    }

    warna_pesan = warna.get(jenis, "cyan")
    judul = ikon.get(jenis, "INFO")

    console.print(
        Panel.fit(
            Text(str(pesan)),
            title=f"[bold {warna_pesan}]{judul}[/bold {warna_pesan}]",
            border_style=warna_pesan,
            box=box.ROUNDED
        )
    )


def buat_tabel(judul, kolom, rata_kanan=()):
    """Membuat tabel Rich yang dapat digunakan modul lain."""

    tabel = Table(
        title=judul,
        box=box.ROUNDED,
        header_style="bold cyan",
        border_style="bright_blue",
        show_lines=True
    )

    for nama_kolom in kolom:
        tabel.add_column(
            nama_kolom,
            justify="right" if nama_kolom in rata_kanan else "left"
        )

    return tabel
