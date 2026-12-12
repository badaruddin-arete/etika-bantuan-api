# API Etika Seleksi Bantuan Sosial

![tests](https://github.com/badaruddin-arete/etika-bantuan-api/actions/workflows/tests.yml/badge.svg)
[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25110546.svg)](https://doi.org/10.5281/zenodo.25110546)

**Portal Dokumentasi & Simulator:** [https://badaruddin-arete.github.io/etika-bantuan-api/](https://badaruddin-arete.github.io/etika-bantuan-api/)
**Dokumentasi Kurasi (Notion):** https://salt-pisces-192.notion.site/API-Etika-Seleksi-Bantuan-Sosial-Veto-Deontologis-Kant-dan-Kalkulus-Utilitarian-Bentham-41395901f67181e08b21c92588ffb827

**Antarmuka Web Pendamping:** [https://github.com/badaruddin-arete/etika-bantuan-web](https://github.com/badaruddin-arete/etika-bantuan-web)

Backend FastAPI yang menganalisis seleksi bantuan sosial dengan dua kerangka etika Barat, lalu menjelaskan alasan setiap keputusan (explainable AI):

- **Utilitarianisme (Bentham):** siapa yang paling besar manfaatnya bila dibantu?
- **Deontologi (Kant):** siapa yang *wajib* dibantu, apa pun hitungan manfaatnya?

Proyek ini adalah eksplorasi tentang bagaimana prinsip etika dapat dijadikan aturan yang bisa diaudit dalam sistem keputusan otomatis, bukan produk siap pakai.

## Alur evaluasi

```mermaid
flowchart TD
    E["Parameter kebijakan (.env)"] --> G{"Tahap 1: pagar etika startup<br/>bobot_ml * 100 #lt; ambang_kuota?"}
    G -- tidak --> X["Startup ditolak"]
    G -- ya --> P["Data pemohon"]
    P --> K{"Tahap 2: veto deontologis Kant<br/>miskin DAN penyakit kronis?"}
    K -- ya --> W["Wajib Bantuan: LAYAK"]
    K -- tidak --> B{"Tahap 3: Bentham dan skor ML<br/>skor gabungan mencapai ambang?"}
    B -- ya --> L["LAYAK"]
    B -- tidak --> T["TIDAK_LAYAK"]
    W --> R["Skor bias heuristik"]
    L --> R
    T --> R
    R --> A["Alokasi bertingkat pada /analisis-batch<br/>Tingkat 1: wajib Kant<br/>Tingkat 2: lolos ambang<br/>Tingkat 3: di bawah ambang, tidak didanai"]
```

Kalkulus Bentham tetap dihitung untuk pemohon wajib Kant. Hasilnya dipakai untuk urutan di dalam tingkat, skor bias, dan pencatatan konflik antara kedua kerangka.

![Arsitektur keputusan etis](docs/arsitektur-keputusan-etis.png)

![Studi kasus ilustratif alokasi anggaran bertingkat](docs/simulasi-alokasi-kuota.png)

## Gagasan inti

**Kant adalah veto, bukan bobot.** Pemohon dengan pendapatan di bawah batas kemiskinan *dan* penyakit kronis berhak atas bantuan sebagai kewajiban mutlak. Aturan ini didahulukan di atas hasil kalkulus Bentham dan tidak bisa dikalahkan oleh skor setinggi apa pun. Menjadikannya sekadar bobot akan membuat hak seseorang bisa "ditebus" oleh angka lain.

**Bentham menghitung kebutuhan bersih:**

```
U = (jumlah_tanggungan + 1) x kebutuhan_dasar x pengali_kesehatan - pendapatan
```

`U` dinormalkan ke skala 0-100, lalu digabung dengan skor model ML (bobot 60% : 40%). Pemohon lolos bila skor gabungan mencapai ambang kuota.

**Pagar etika saat startup.** Konfigurasi ditolak bila `bobot_ml x 100 >= ambang_kuota`, karena pada kondisi itu skor ML yang keliru saja sudah bisa meloloskan orang yang tidak membutuhkan bantuan. Lebih baik server tidak menyala daripada salah diam-diam.

**Skor bias heuristik.** Setiap analisis menyertakan level bias (RENDAH, SEDANG, TINGGI) beserta faktor penyebabnya, misalnya konflik Kant vs Bentham, divergensi skor ML, atau posisi tepat di dekat ambang.

## Endpoint

| Method | Path | Fungsi |
|---|---|---|
| POST | `/analisis` | Analisis satu pemohon: status, penjelasan, perbandingan Bentham vs Kant, skor bias |
| POST | `/analisis-batch` | Peringkat dan alokasi untuk banyak pemohon dengan kuota anggaran |
| GET | `/konfigurasi` | Parameter kebijakan yang sedang berlaku (sengaja terbuka demi transparansi) |
| GET | `/health` | Pemeriksaan kesehatan |

Pada `/analisis-batch`, urutan pendanaan adalah: (1) pemohon wajib Kant, (2) yang lolos ambang, (3) yang di bawah ambang. Di dalam tiap tingkat, skor tertinggi lebih dulu. Bila dana tidak cukup untuk semua pemohon wajib Kant, respons memuat peringatan beserta kekurangan dananya.

## Menjalankan

Butuh Python 3.13.

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows
pip install -r requirements.txt
copy .env.example .env          # Windows; salin lalu sesuaikan nilainya
uvicorn main:app --reload
```

Buka `http://127.0.0.1:8000/docs` untuk dokumentasi interaktif.

Secara bawaan, CORS hanya mengizinkan origin lokal pengembangan (`http://localhost:5173`, `http://localhost:8080`, `http://127.0.0.1:5173`) dan origin `https://badaruddin-arete.github.io`. Pengaturan ini dapat diubah melalui `CORS_ALLOW_ORIGINS` dan `CORS_ALLOW_ORIGIN_REGEX` pada `.env`.

## Pengujian

```bash
python -m pytest -q
```

Uji mencakup lima kasus ekstrem (termasuk konflik Kant vs Bentham), batas tepat garis kemiskinan dan ambang kuota, validasi konfigurasi, skenario alokasi anggaran, serta artefak rilis (lisensi, metadata sitasi, diagram, dan portal statis). Uji paritas antara simulator JavaScript pada portal dan mesin Python memerlukan Node.js; tanpa Node.js, uji tersebut dilewati.

## Diagram dan portal

```bash
python scripts/generate_docs.py
```

Perintah tersebut membuat ulang kedua diagram PNG 240 DPI di `docs/` dan menyalinnya ke `_site/docs/`. Portal statis berada di `_site/index.html`, dapat dibuka langsung di peramban, dan diterbitkan ke GitHub Pages oleh `.github/workflows/pages.yml` pada setiap push ke branch `main`.

## Struktur

```
main.py                  titik masuk HTTP
config.py                konfigurasi dari .env, validasi, pagar etika
schemas.py               skema request dan respons
models/ethical_engine.py mesin Bentham, pemeriksa Kant, skor bias
models/allocator.py      alokasi anggaran bertingkat
models/formatting.py     format Rupiah untuk teks audit
test_ethical_engine.py   uji mesin etika, alokasi, konfigurasi, dan CORS
test_rilis.py            uji artefak rilis dan paritas simulator
scripts/generate_docs.py pembuat diagram PNG
docs/                    diagram arsitektur dan studi kasus
_site/                   portal dokumentasi dan simulator statis
.env.example             templat parameter kebijakan
CITATION.cff             metadata sitasi
codemeta.json            metadata perangkat lunak (CodeMeta 2.0)
```

## Keterbatasan

- Semua angka kebijakan (batas kemiskinan, kebutuhan dasar, ambang) bersifat **ilustratif**. Penggunaan nyata memerlukan data resmi, misalnya garis kemiskinan BPS daerah.
- Skor ML pada kode ini diterima sebagai masukan; tidak ada model yang dilatih di repositori ini.
- Skor bias adalah heuristik, bukan audit statistik terhadap kelompok demografis.
- Dua kerangka etika adalah penyederhanaan. Keadilan distributif punya pendekatan lain (Rawls, kapabilitas) yang tidak dicakup di sini.
- Tidak ada autentikasi; proyek ini bukan untuk dipakai langsung pada keputusan tentang manusia sungguhan.

## Lisensi

Repositori ini memakai skema lisensi ganda:

| Cakupan | Lisensi | Berkas |
|---|---|---|
| Kode sumber | MIT License | [LICENSE](LICENSE) |
| Spesifikasi kebijakan, skema evaluasi, diagram, dan dokumentasi | Creative Commons Attribution 4.0 International (CC BY 4.0) | [LICENSE-CONTENT](LICENSE-CONTENT) |

Copyright (c) 2026 M. Badaruddin.

## Sitasi

Metadata sitasi tersedia pada [CITATION.cff](CITATION.cff) dan [codemeta.json](codemeta.json). Bentuk sitasi yang disarankan:

> Badaruddin, M. (2026). *API Etika Seleksi Bantuan Sosial: Veto Deontologis Kant dan Kalkulus Utilitarian Bentham dalam Sistem Keputusan Terbuka* (versi 1.0.0) [Perangkat lunak]. https://github.com/badaruddin-arete/etika-bantuan-api
