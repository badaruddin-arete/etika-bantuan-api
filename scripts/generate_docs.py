"""Membuat diagram PNG 240 DPI untuk dokumentasi dan portal statis.

Jalankan dari direktori mana pun:

    python scripts/generate_docs.py

Keluaran ditulis ke docs/ lalu disalin ke _site/docs/. Angka pada grafik alokasi
dihitung oleh mesin etika dan pengalokasi yang sama dengan API, memakai
parameter .env.example, sehingga .env lokal tidak memengaruhi hasil. Keluaran
deterministik pada mesin dengan berkas fon dan versi Pillow yang sama.
"""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

from dotenv import dotenv_values
from PIL import Image, ImageDraw, ImageFont

AKAR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(AKAR))

from config import KonfigurasiEtika  # noqa: E402
from models.allocator import PengalokasiAnggaran  # noqa: E402
from models.ethical_engine import MesinEtika  # noqa: E402
from models.formatting import rupiah  # noqa: E402
from schemas import BatchInput, PemohonInput, StatusAlokasi  # noqa: E402

DPI = 240
# Gambar dirender dua kali ukuran lalu diperkecil: Pillow tidak menghaluskan
# tepi garis dan poligon.
SKALA = 2

# Palet Arsip Sipil dan Hukum Administrasi.
KERTAS = "#F6F5F0"
MAP = "#EBE9E1"
TINTA = "#18181B"
TINTA_REDUP = "#52525B"
GARIS = "#D4D2C8"
HIJAU = "#1B4332"
COKELAT = "#92400E"
MERAH = "#991B1B"

_FON = {
    "judul": ("georgiab.ttf", "DejaVuSerif-Bold.ttf"),
    "tebal": ("segoeuib.ttf", "DejaVuSans-Bold.ttf"),
    "biasa": ("segoeui.ttf", "DejaVuSans.ttf"),
    "kode": ("consola.ttf", "DejaVuSansMono.ttf"),
}


def _fon(jenis: str, ukuran: int) -> ImageFont.FreeTypeFont:
    for nama in _FON[jenis]:
        try:
            return ImageFont.truetype(nama, ukuran * SKALA)
        except OSError:
            continue
    return ImageFont.load_default(ukuran * SKALA)


class Kanvas:
    """Lapisan tipis di atas ImageDraw dengan koordinat dalam piksel akhir."""

    def __init__(self, lebar: int, tinggi: int) -> None:
        self.lebar, self.tinggi = lebar, tinggi
        self.citra = Image.new("RGB", (lebar * SKALA, tinggi * SKALA), KERTAS)
        self.gambar = ImageDraw.Draw(self.citra)

    def kotak(self, x, y, w, h, isi=None, garis=None, tebal=3) -> None:
        self.gambar.rectangle(
            [x * SKALA, y * SKALA, (x + w) * SKALA, (y + h) * SKALA],
            fill=isi,
            outline=garis,
            width=tebal * SKALA,
        )

    def garis(self, titik, warna=TINTA, tebal=3) -> None:
        self.gambar.line(
            [(x * SKALA, y * SKALA) for x, y in titik], fill=warna, width=tebal * SKALA
        )

    def putus(self, awal, akhir, warna=TINTA, tebal=3, panjang=18, jeda=12) -> None:
        (x1, y1), (x2, y2) = awal, akhir
        total = ((x2 - x1) ** 2 + (y2 - y1) ** 2) ** 0.5
        arah_x, arah_y = (x2 - x1) / total, (y2 - y1) / total
        jarak = 0.0
        while jarak < total:
            ujung = min(jarak + panjang, total)
            self.garis(
                [
                    (x1 + arah_x * jarak, y1 + arah_y * jarak),
                    (x1 + arah_x * ujung, y1 + arah_y * ujung),
                ],
                warna,
                tebal,
            )
            jarak += panjang + jeda

    def panah(self, titik, warna=TINTA) -> None:
        self.garis(titik, warna, 4)
        (x1, y1), (x2, y2) = titik[-2], titik[-1]
        total = ((x2 - x1) ** 2 + (y2 - y1) ** 2) ** 0.5
        ux, uy = (x2 - x1) / total, (y2 - y1) / total
        dasar_x, dasar_y = x2 - ux * 22, y2 - uy * 22
        self.gambar.polygon(
            [
                (x2 * SKALA, y2 * SKALA),
                ((dasar_x - uy * 12) * SKALA, (dasar_y + ux * 12) * SKALA),
                ((dasar_x + uy * 12) * SKALA, (dasar_y - ux * 12) * SKALA),
            ],
            fill=warna,
        )

    def teks(self, x, y, isi, jenis="biasa", ukuran=32, warna=TINTA, jangkar="la") -> None:
        self.gambar.text(
            (x * SKALA, y * SKALA), isi, font=_fon(jenis, ukuran), fill=warna, anchor=jangkar
        )

    def panel(self, x, y, w, h, judul, baris, aksen=TINTA, ukuran=31) -> None:
        self.kotak(x, y, w, h, isi=MAP, garis=GARIS, tebal=2)
        self.kotak(x, y, 12, h, isi=aksen)
        self.teks(x + 40, y + 28, judul, "tebal", 38, aksen)
        posisi = y + 96
        for butir in baris:
            if isinstance(butir, tuple):
                jenis, isi = butir
            else:
                jenis, isi = "biasa", butir
            self.teks(x + 40, posisi, isi, jenis, ukuran if jenis != "kode" else ukuran - 2)
            posisi += 48

    def simpan(self, tujuan: Path) -> None:
        kecil = self.citra.resize((self.lebar, self.tinggi), Image.Resampling.LANCZOS)
        tujuan.parent.mkdir(parents=True, exist_ok=True)
        kecil.save(tujuan, "PNG", dpi=(DPI, DPI), optimize=True)


def diagram_arsitektur(tujuan: Path) -> None:
    k = Kanvas(2880, 2470)
    k.teks(80, 60, "Arsitektur keputusan etis", "judul", 68)
    k.teks(
        80,
        156,
        "Pagar startup, veto deontologis Kant, kalkulus utilitarian Bentham, dan deteksi bias heuristik",
        ukuran=36,
        warna=TINTA_REDUP,
    )
    k.garis([(80, 232), (2800, 232)], GARIS, 3)

    k.teks(80, 268, "Tahap 1: pagar etika startup", "tebal", 36)
    k.panel(
        80, 330, 720, 210, "Parameter kebijakan",
        ["Dibaca dari .env saat startup:", ("kode", "bobot_ml, ambang_kuota, dst.")],
    )
    k.panel(
        1030, 330, 820, 210, "Pemeriksaan pagar",
        [("kode", "bobot_ml × 100 < ambang_kuota"), "Skor ML saja tidak boleh meloloskan."],
    )
    k.panel(
        2080, 330, 720, 210, "Startup ditolak",
        [("kode", "KonfigurasiTidakValid"), "Server tidak menyala."], MERAH,
    )
    k.panah([(800, 435), (1030, 435)])
    k.panah([(1850, 435), (2080, 435)], MERAH)
    k.teks(1965, 420, "tidak", "tebal", 30, MERAH, "mb")
    k.panah([(1440, 540), (1440, 660)])
    k.teks(1464, 600, "ya", "tebal", 30, TINTA, "lm")

    k.panel(
        1030, 660, 820, 160, "Data pemohon",
        ["Pendapatan, tanggungan, penyakit kronis, skor ML"],
    )
    k.panah([(1440, 820), (1440, 870), (730, 870), (730, 940)])
    k.panah([(1440, 870), (2150, 870), (2150, 940)])

    k.panel(
        80, 940, 1300, 340, "Tahap 2: veto deontologis Kant",
        [
            ("kode", "pendapatan_bulanan < batas_kemiskinan"),
            ("kode", "DAN kondisi_kesehatan_kronis"),
            "Terpenuhi berarti bantuan wajib diberikan.",
            "Tanpa bobot dan tanpa ambang skor.",
        ],
        HIJAU,
    )
    k.panel(
        1500, 940, 1300, 340, "Tahap 3: kalkulus Bentham dan skor ML",
        [
            ("kode", "U = (tanggungan + 1) × kebutuhan × pengali − pendapatan"),
            ("kode", "U_norm = 50 + U / skala × 50, dijepit 0..100"),
            ("kode", "gabungan = bobot_utilitas × U_norm + bobot_ml × skor_ML"),
            ("kode", "lolos bila gabungan >= ambang_kuota"),
        ],
        COKELAT,
    )
    k.panah([(730, 1280), (730, 1420)], HIJAU)
    k.panah([(2150, 1280), (2150, 1420)], COKELAT)
    k.panel(
        480, 1420, 1920, 160, "Resolusi: kewajiban Kant mendahului hasil Bentham",
        ["Keduanya selalu dihitung; konflik dicatat sebagai sinyal audit."],
    )
    for x in (510, 1440, 2370):
        k.panah([(x, 1580), (x, 1680)])

    k.panel(
        80, 1680, 860, 210, "WAJIB_KANT",
        ["Kant terpicu: LAYAK", ("kode", "dasar: DEONTOLOGI_KANT")], HIJAU,
    )
    k.panel(
        1010, 1680, 860, 210, "LOLOS_AMBANG",
        ["Skor gabungan >= ambang: LAYAK", ("kode", "dasar: UTILITARIAN_BENTHAM")], COKELAT,
    )
    k.panel(
        1940, 1680, 860, 210, "DITOLAK",
        ["Skor gabungan < ambang: TIDAK_LAYAK", ("kode", "dasar: UTILITARIAN_BENTHAM")], MERAH,
    )

    k.panel(
        80, 1950, 1300, 450, "Deteksi bias heuristik (setiap analisis)",
        [
            "Konflik Bentham dan Kant: +0,35",
            "Divergensi ML dan kebutuhan: +0,05 sampai +0,30",
            "ML meremehkan kondisi kronis: +0,20",
            "Jarak ke ambang di bawah 5 poin: +0,15",
            "Efek tebing batas kemiskinan: +0,15",
            ("kode", "RENDAH < 0,25 <= SEDANG < 0,50 <= TINGGI"),
        ],
    )
    k.panel(
        1500, 1950, 1300, 450, "Alokasi bertingkat (POST /analisis-batch)",
        [
            "Tingkat 1: wajib Kant, didanai lebih dulu",
            "Tingkat 2: lolos ambang",
            "Tingkat 3: di bawah ambang, tidak didanai",
            "Dalam tingkat: skor tertinggi, lalu pendapatan terendah",
            ("kode", "kapasitas = floor(anggaran / besaran)"),
            "Dana wajib Kant kurang: respons memuat peringatan",
        ],
    )
    k.simpan(tujuan)


ANGGARAN = 8_000_000
BESARAN = 2_000_000

# Data rekaan untuk memperlihatkan ketiga tingkat sekaligus.
_STUDI_KASUS = [
    ("Pemohon A", 150_000, 0, True, 10),
    ("Pemohon B", 400_000, 3, True, 55),
    ("Pemohon C", 3_000_000, 5, False, 45),
    ("Pemohon D", 2_500_000, 2, False, 60),
    ("Pemohon E", 1_200_000, 3, False, 72),
    ("Pemohon F", 2_000_000, 3, True, 64),
    ("Pemohon G", 4_000_000, 1, False, 50),
    ("Pemohon H", 75_000_000, 1, False, 99),
]


def studi_kasus():
    env = dotenv_values(AKAR / ".env.example")
    konfigurasi = KonfigurasiEtika(
        **{nama: float(env[nama.upper()]) for nama in KonfigurasiEtika.__dataclass_fields__}
    )
    pemohon = [
        PemohonInput(
            nama=nama,
            pendapatan_bulanan=pendapatan,
            jumlah_tanggungan=tanggungan,
            kondisi_kesehatan_kronis=kronis,
            skor_kelayakan_ml=ml,
        )
        for nama, pendapatan, tanggungan, kronis, ml in _STUDI_KASUS
    ]
    hasil = PengalokasiAnggaran(MesinEtika(konfigurasi)).alokasikan(
        BatchInput(
            kuota_anggaran_maksimal=ANGGARAN,
            besaran_bantuan_per_pemohon=BESARAN,
            pemohon=pemohon,
        )
    )
    return konfigurasi, pemohon, hasil


def diagram_alokasi(tujuan: Path) -> None:
    konfigurasi, pemohon, hasil = studi_kasus()
    ambang = konfigurasi.ambang_kuota

    k = Kanvas(2880, 1700)
    k.teks(80, 60, "Studi kasus ilustratif: alokasi anggaran bertingkat", "judul", 64)
    k.teks(
        80,
        152,
        f"POST /analisis-batch, anggaran {rupiah(ANGGARAN)}, bantuan {rupiah(BESARAN)} per penerima, "
        "parameter .env.example",
        ukuran=34,
        warna=TINTA_REDUP,
    )

    x = 80
    for warna, isi, penuh in (
        (HIJAU, "Tingkat 1: wajib Kant", True),
        (COKELAT, "Tingkat 2: lolos ambang", True),
        (MERAH, "Tingkat 3: di bawah ambang", False),
        (TINTA_REDUP, "Arsir: tidak terdanai", False),
    ):
        _batang(k, x, 228, 48, 32, warna, penuh)
        k.teks(x + 68, 244, isi, ukuran=30, jangkar="lm")
        x += 620

    nol, lebar_skala = 760, 1440

    def posisi(skor: float) -> float:
        return nol + lebar_skala * skor / 100.0

    k.teks(posisi(ambang), 316, f"ambang skor {ambang:.0f}", "tebal", 30, TINTA, "ms")
    k.teks(2320, 316, "Status alokasi", "tebal", 30, TINTA, "ls")

    judul_tingkat = {
        0: ("Tingkat 1: kewajiban mutlak Kant", HIJAU),
        1: ("Tingkat 2: lolos ambang kuota", COKELAT),
        2: ("Tingkat 3: di bawah ambang kuota", MERAH),
    }
    y = 340
    tingkat_sebelumnya = None
    terdanai = 0
    y_batas = None
    for item in hasil.alokasi:
        if item.wajib_kant:
            tingkat = 0
        else:
            tingkat = 1 if item.status_alokasi != StatusAlokasi.TIDAK_LAYAK else 2

        # Garis batas anggaran diletakkan tepat setelah penerima terakhir.
        if terdanai == hasil.ringkasan.kapasitas_penerima and y_batas is None:
            y_batas = y + 38
            y += 104
        if tingkat != tingkat_sebelumnya:
            judul, warna = judul_tingkat[tingkat]
            k.kotak(80, y, 2720, 56, isi=MAP)
            k.teks(104, y + 28, judul, "tebal", 30, warna, "lm")
            y += 68
            tingkat_sebelumnya = tingkat

        warna = judul_tingkat[tingkat][1]
        p = pemohon[item.indeks_input]
        diterima = item.status_alokasi == StatusAlokasi.DITERIMA
        terdanai += diterima

        k.teks(80, y + 8, f"{item.peringkat}. {item.nama}", "tebal", 32)
        k.teks(
            80,
            y + 54,
            f"{rupiah(p.pendapatan_bulanan)}, tanggungan {p.jumlah_tanggungan}, "
            f"{'kronis' if p.kondisi_kesehatan_kronis else 'tidak kronis'}",
            ukuran=26,
            warna=TINTA_REDUP,
        )
        _batang(k, nol, y + 22, posisi(item.skor_gabungan) - nol, 52, warna, diterima)
        k.teks(posisi(item.skor_gabungan) + 16, y + 48, f"{item.skor_gabungan:.1f}", "kode", 32, TINTA, "lm")
        k.teks(2320, y + 8, item.status_alokasi.value, "kode", 32, TINTA)
        k.teks(2320, y + 54, rupiah(item.dana_dialokasikan), "kode", 28, TINTA_REDUP)
        y += 108

    akhir = y + 10
    k.putus((posisi(ambang), 332), (posisi(ambang), akhir), TINTA, 3)
    r = hasil.ringkasan
    k.putus((80, y_batas - 12), (2800, y_batas - 12), MERAH, 6, 30, 16)
    k.teks(
        2800,
        y_batas + 22,
        f"Batas kuota anggaran: {r.kapasitas_penerima} penerima, {rupiah(r.total_dialokasikan)}",
        "tebal",
        30,
        MERAH,
        "rm",
    )

    k.garis([(nol, akhir), (nol + lebar_skala, akhir)], TINTA, 3)
    for skor in (0, 25, 50, 75, 100):
        k.garis([(posisi(skor), akhir), (posisi(skor), akhir + 12)], TINTA, 3)
        k.teks(posisi(skor), akhir + 22, str(skor), "kode", 28, TINTA_REDUP, "ma")
    k.teks(nol + lebar_skala / 2, akhir + 68, "Skor gabungan Bentham dan ML (0..100)", ukuran=30, jangkar="ma")
    k.simpan(tujuan)


def _batang(k: Kanvas, x, y, w, h, warna, penuh: bool) -> None:
    """Batang pejal berarti terdanai; arsir miring berarti tidak terdanai."""
    if penuh:
        k.kotak(x, y, w, h, isi=warna)
        return
    k.kotak(x, y, w, h, isi=KERTAS)
    for awal in range(-int(h), int(w), 16):
        kiri = max(awal, 0)
        kanan = min(awal + h, w)
        if kanan > kiri:
            k.garis([(x + kiri, y + h - (kiri - awal)), (x + kanan, y + h - (kanan - awal))], warna, 3)
    k.kotak(x, y, w, h, garis=warna, tebal=4)


def main() -> None:
    for nama, pembuat in (
        ("arsitektur-keputusan-etis.png", diagram_arsitektur),
        ("simulasi-alokasi-kuota.png", diagram_alokasi),
    ):
        sumber = AKAR / "docs" / nama
        pembuat(sumber)
        salinan = AKAR / "_site" / "docs" / nama
        salinan.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(sumber, salinan)
        print(f"{sumber.relative_to(AKAR)} dan {salinan.relative_to(AKAR)}")


if __name__ == "__main__":
    main()
