"""Uji artefak rilis: lisensi, metadata sitasi, diagram, portal statis, dan workflow.

Portal di _site/ memuat salinan logika mesin etika dalam JavaScript. Uji paritas
di bawah membandingkan salinan itu dengan models/ethical_engine.py agar angka di
portal tidak menyimpang diam-diam dari perilaku API.
"""

import json
import random
import re
import shutil
import struct
import subprocess
from dataclasses import fields
from html.parser import HTMLParser
from pathlib import Path

import pytest
import yaml

from config import KonfigurasiEtika, KonfigurasiTidakValid
from main import app
from models.ethical_engine import MesinEtika
from models.formatting import rupiah
from schemas import PemohonInput

AKAR = Path(__file__).resolve().parent
SITUS = AKAR / "_site" / "index.html"
DIAGRAM = ("arsitektur-keputusan-etis.png", "simulasi-alokasi-kuota.png")
JUDUL = (
    "API Etika Seleksi Bantuan Sosial: Veto Deontologis Kant dan Kalkulus "
    "Utilitarian Bentham dalam Sistem Keputusan Terbuka"
)
REPO = "https://github.com/badaruddin-arete/etika-bantuan-api"
PORTAL = "https://badaruddin-arete.github.io/etika-bantuan-api/"
KATA_KUNCI = {
    "algorithmic-governance",
    "computational-ethics",
    "deontology",
    "utilitarianism",
    "explainable-ai",
    "social-assistance",
    "fastapi",
}


def teks(nama):
    return (AKAR / nama).read_text(encoding="utf-8")


def sitasi():
    return yaml.safe_load(teks("CITATION.cff"))


def test_lisensi_kode_adalah_mit():
    isi = teks("LICENSE")
    assert isi.startswith("MIT License")
    assert "Copyright (c) 2026 M. Badaruddin" in isi
    assert "Permission is hereby granted, free of charge" in isi
    assert 'THE SOFTWARE IS PROVIDED "AS IS"' in isi


def test_lisensi_konten_memuat_teks_penuh_cc_by():
    isi = teks("LICENSE-CONTENT")
    assert "Attribution 4.0 International" in isi
    for nomor in range(1, 9):
        assert f"Section {nomor} " in isi, f"Section {nomor} tidak ditemukan"


def test_citation_cff_lengkap():
    c = sitasi()
    assert c["cff-version"] == "1.2.0"
    assert c["title"] == JUDUL
    assert c["authors"] == [{"family-names": "Badaruddin", "given-names": "M."}]
    assert c["version"] == "1.0.0" == app.version
    assert str(c["date-released"]) == "2026-12-12"
    assert c["repository-code"] == REPO
    assert c["url"] == PORTAL
    # Parser Zenodo menolak daftar lisensi; nilai harus string tunggal.
    assert c["license"] == "MIT"
    assert c["abstract"].strip()
    assert set(c["keywords"]) == KATA_KUNCI
    utama = c["preferred-citation"]
    assert utama["title"] == JUDUL
    assert utama["authors"] == c["authors"]
    assert utama["type"]


def test_codemeta_sinkron_dengan_citation():
    c = sitasi()
    m = json.loads(teks("codemeta.json"))
    assert m["@context"] == "https://doi.org/10.5063/schema/codemeta-2.0"
    assert m["@type"] == "SoftwareSourceCode"
    assert m["name"] == c["title"]
    assert m["version"] == c["version"]
    assert m["datePublished"] == str(c["date-released"])
    assert m["codeRepository"] == c["repository-code"]
    assert m["url"] == c["url"]
    assert m["keywords"] == c["keywords"]
    assert m["description"] == " ".join(c["abstract"].split())
    assert [(a["familyName"], a["givenName"]) for a in m["author"]] == [
        (a["family-names"], a["given-names"]) for a in c["authors"]
    ]
    assert m["license"] == [
        "https://spdx.org/licenses/MIT",
        "https://spdx.org/licenses/CC-BY-4.0",
    ]


def potongan_png(data):
    posisi = 8
    while posisi < len(data):
        panjang = struct.unpack(">I", data[posisi : posisi + 4])[0]
        yield data[posisi + 4 : posisi + 8], data[posisi + 8 : posisi + 8 + panjang]
        posisi += panjang + 12


@pytest.mark.parametrize("nama", DIAGRAM)
def test_diagram_png_240_dpi_dan_tersalin_ke_situs(nama):
    data = (AKAR / "docs" / nama).read_bytes()
    assert data.startswith(b"\x89PNG\r\n\x1a\n")
    potongan = dict(potongan_png(data))
    lebar, tinggi = struct.unpack(">II", potongan[b"IHDR"][:8])
    assert lebar >= 2000 and tinggi >= 1200
    x, y, satuan = struct.unpack(">IIB", potongan[b"pHYs"])
    assert satuan == 1 and round(x * 0.0254) == round(y * 0.0254) == 240
    assert (AKAR / "_site" / "docs" / nama).read_bytes() == data


class PemeriksaHtml(HTMLParser):
    def __init__(self):
        super().__init__()
        self.sumber = []
        self.gambar = []
        self.baris = {}
        self._baris = None
        self._kolom = None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "img":
            self.gambar.append((a.get("src"), a.get("alt", "")))
        if tag in ("img", "script", "iframe") and a.get("src"):
            self.sumber.append(a["src"])
        if tag == "link" and a.get("href"):
            self.sumber.append(a["href"])
        if tag == "tr" and "data-kasus" in a:
            self._baris = self.baris.setdefault(a["data-kasus"], {})
        if tag in ("td", "th") and "data-kolom" in a and self._baris is not None:
            self._kolom = a["data-kolom"]
            self._baris[self._kolom] = ""

    def handle_endtag(self, tag):
        if tag in ("td", "th"):
            self._kolom = None
        if tag == "tr":
            self._baris = None

    def handle_data(self, data):
        if self._kolom is not None:
            self._baris[self._kolom] += data


def situs():
    pemeriksa = PemeriksaHtml()
    pemeriksa.feed(SITUS.read_text(encoding="utf-8"))
    return pemeriksa


def test_situs_mandiri_tanpa_aset_eksternal():
    p = situs()
    assert not [s for s in p.sumber if s.startswith(("http:", "https:", "//"))]
    assert {src for src, _ in p.gambar} == {f"docs/{nama}" for nama in DIAGRAM}
    assert all(alt.strip() for _, alt in p.gambar)


def test_situs_memuat_kontrak_endpoint_dan_tautan():
    isi = SITUS.read_text(encoding="utf-8")
    for bagian in (
        "POST /analisis",
        "POST /analisis-batch",
        "GET /konfigurasi",
        "GET /health",
        REPO,
        "MIT",
        "CC BY 4.0",
    ):
        assert bagian in isi


def test_situs_mengikuti_batasan_visual():
    isi = SITUS.read_text(encoding="utf-8").lower()
    for terlarang in ("gradient(", "box-shadow", "backdrop-filter", "@keyframes", "animation:"):
        assert terlarang not in isi, terlarang
    for nilai in re.findall(r"border-radius\s*:\s*([^;}]+)", isi):
        assert nilai.strip() in ("0", "1px", "2px"), nilai
    assert "tabular-nums" in isi


def data_kasus():
    cocok = re.search(
        r'<script type="application/json" id="kasus-uji">(.*?)</script>',
        SITUS.read_text(encoding="utf-8"),
        re.S,
    )
    return json.loads(cocok.group(1))


def harapan_baris(kasus):
    """Nilai tabel statis, diturunkan dari mesin Python yang sesungguhnya."""
    try:
        konfigurasi = KonfigurasiEtika(**kasus["kebijakan"])
    except KonfigurasiTidakValid:
        return {"status": "KONFIGURASI_DITOLAK", "u": "-", "gabungan": "-", "bias": "-"}
    h = MesinEtika(konfigurasi).analisis(PemohonInput(**kasus["pemohon"]))
    p = h.perbandingan_bentham_vs_kant
    if p.kant.aturan_terpicu:
        status = "WAJIB_KANT"
    else:
        status = "LOLOS_AMBANG" if p.bentham.status.value == "LAYAK" else "DITOLAK"
    return {
        "status": status,
        "u": rupiah(p.bentham.net_utility_score),
        "gabungan": f"{p.bentham.skor_gabungan:.2f}",
        "bias": f"{h.skor_potensi_bias.level.value} ({h.skor_potensi_bias.skor:.2f})",
    }


def test_tabel_statis_sesuai_mesin_python():
    kasus = data_kasus()
    baris = situs().baris
    assert len(kasus) == 5
    assert set(baris) == {k["id"] for k in kasus}
    for k in kasus:
        nyata = {kolom: nilai.strip() for kolom, nilai in baris[k["id"]].items()}
        assert nyata == harapan_baris(k), k["id"]
    status = [harapan_baris(k)["status"] for k in kasus]
    assert "KONFIGURASI_DITOLAK" in status
    assert "WAJIB_KANT" in status


def keluaran_python(pemohon, kebijakan):
    try:
        konfigurasi = KonfigurasiEtika(**kebijakan)
    except KonfigurasiTidakValid as galat:
        return {"galat": str(galat)}
    h = MesinEtika(konfigurasi).analisis(PemohonInput(**pemohon))
    p = h.perbandingan_bentham_vs_kant
    if p.kant.aturan_terpicu:
        status = "WAJIB_KANT"
    else:
        status = "LOLOS_AMBANG" if p.bentham.status.value == "LAYAK" else "DITOLAK"
    return {
        "status": status,
        "u": p.bentham.net_utility_score,
        "uNorm": p.bentham.skor_utilitas_ternormalisasi,
        "gabungan": p.bentham.skor_gabungan,
        "konflik": p.terjadi_konflik,
        "alasanBentham": p.bentham.alasan,
        "alasanKant": p.kant.alasan,
        "catatan": p.catatan,
        "penjelasan": h.penjelasan_keputusan,
        "bias": h.skor_potensi_bias.model_dump(mode="json"),
    }


def kasus_acak(jumlah=1500):
    acak = random.Random(20261212)
    dasar = KonfigurasiEtika.dari_env()
    for i in range(jumlah):
        batas = acak.choice([600_000, 600_000, 450_000, 1_250_000.5])
        bobot_ml = acak.choice([0.4, 0.4, 0.3, 0.45, 0.49, 0.55, 0.0])
        kebijakan = {
            "batas_kemiskinan": batas,
            "kebutuhan_dasar_per_tanggungan": acak.choice([800_000, 800_000, 725_000]),
            "pengali_kesehatan_kronis": dasar.pengali_kesehatan_kronis,
            "skala_utilitas": dasar.skala_utilitas,
            "bobot_utilitas": round(1 - bobot_ml, 12),
            "bobot_ml": bobot_ml,
            "ambang_kuota": acak.choice([50, 50, 50, 40, 62.5]),
            "nilai_bantuan_per_pemohon": dasar.nilai_bantuan_per_pemohon,
        }
        pendapatan = acak.choice(
            [
                acak.randrange(0, 8_000_000, 50_000),
                batas,
                batas - 1,
                batas * 1.25,
                1_600_000,
                acak.randrange(0, 100_000_000) + acak.choice([0, 0.25, 0.5]),
            ]
        )
        yield {
            "nama": f"P{i}",
            "pendapatan_bulanan": pendapatan,
            "jumlah_tanggungan": acak.randrange(0, 9),
            "kondisi_kesehatan_kronis": acak.random() < 0.5,
            # Kelipatan 0,05 sengaja menghasilkan nilai di titik tengah pembulatan.
            "skor_kelayakan_ml": acak.randrange(0, 2001) / 20,
        }, kebijakan


def kasus_batas():
    """Nilai tepat di ambang dan garis, yang hampir tidak pernah muncul secara acak."""
    kebijakan = {f.name: getattr(KonfigurasiEtika.dari_env(), f.name) for f in fields(KonfigurasiEtika)}
    # U = 0 pada pendapatan 1,6 juta dan 1 tanggungan, sehingga gabungan = 30 + 0,4 x ML.
    for ml in (49.9, 50, 50.1):
        yield {
            "nama": "Batas",
            "pendapatan_bulanan": 1_600_000,
            "jumlah_tanggungan": 1,
            "kondisi_kesehatan_kronis": False,
            "skor_kelayakan_ml": ml,
        }, kebijakan
    for pendapatan in (599_999, 600_000, 749_999, 750_000):
        yield {
            "nama": "Garis",
            "pendapatan_bulanan": pendapatan,
            "jumlah_tanggungan": 0,
            "kondisi_kesehatan_kronis": True,
            "skor_kelayakan_ml": 50,
        }, kebijakan


def test_simulator_javascript_identik_dengan_mesin_python():
    node = shutil.which("node")
    if node is None:
        pytest.skip("Node.js tidak tersedia untuk menjalankan simulator")
    cocok = re.search(
        r"/\* mesin:mulai \*/(.*?)/\* mesin:akhir \*/", SITUS.read_text(encoding="utf-8"), re.S
    )
    masukan = list(kasus_batas()) + list(kasus_acak())
    masukan += [(k["pemohon"], k["kebijakan"]) for k in data_kasus()]
    program = cocok.group(1) + (
        "\nconst masukan = JSON.parse(require('fs').readFileSync(0, 'utf8'));"
        "\nprocess.stdout.write(JSON.stringify(masukan.map(([p, k]) => evaluasi(p, k))));"
    )
    hasil = subprocess.run(
        [node, "-e", program],
        input=json.dumps(masukan),
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
    )
    for (pemohon, kebijakan), nyata in zip(masukan, json.loads(hasil.stdout), strict=True):
        assert nyata == keluaran_python(pemohon, kebijakan), (pemohon, kebijakan)


def test_workflow_pages_mendeploy_site_dari_main():
    w = yaml.safe_load(teks(".github/workflows/pages.yml"))
    # YAML 1.1 membaca kunci "on" sebagai boolean True.
    assert w[True]["push"]["branches"] == ["main"]
    assert w["permissions"] == {"contents": "read", "pages": "write", "id-token": "write"}
    langkah = [s for job in w["jobs"].values() for s in job["steps"]]
    unggah = [s for s in langkah if "upload-pages-artifact" in s.get("uses", "")]
    assert unggah and unggah[0]["with"]["path"] == "_site"
    assert any("deploy-pages" in s.get("uses", "") for s in langkah)


def test_workflow_uji_memeriksa_artefak_rilis():
    isi = teks(".github/workflows/tests.yml")
    assert "python -m pytest -q" in isi
    for berkas in (
        "_site/index.html",
        "CITATION.cff",
        "codemeta.json",
        "LICENSE-CONTENT",
        *(f"docs/{nama}" for nama in DIAGRAM),
    ):
        assert berkas in isi
