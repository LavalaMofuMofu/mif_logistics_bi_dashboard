# PT. MIF Logistics | Data Warehouse & Business Intelligence Dashboard

**Implementasi Data Warehouse dan Evaluasi Usability Dashboard untuk Optimalisasi User Experience Monitoring pada PT. MIF Logistics**

Proyek Ujian Akhir Semester (UAS) Mata Kuliah **Kecerdasan Bisnis (Bidang Manajemen Teknologi Informasi / MTI)**  
**Penulis:** Muhammad Irgi Fahrezha (`NIM. 2410817210005`)  
**Program Studi:** Teknologi Informasi, Fakultas Teknik, Universitas Lambung Mangkurat (ULM), Banjarmasin  
**Dosen Pengampu:** Erika Maulidiya, S.Kom., M.Kom.

---

## Tautan Penting

1. **Live Dashboard (Iterasi Final v1.1):** https://miflogistics.streamlit.app/
2. **Branch Sebelum Revisi (Baseline v1.0):** `v1_baseline` (commit `0913b66`, versi yang dievaluasi 20 responden SUS & 3 evaluator Heuristik)
3. **Branch Sesudah Revisi (Iterasi v1.1):** `main` (versi pasca perbaikan triangulasi SUS + 10 Heuristik Nielsen)

---

## Ringkasan Arsitektur Sistem

1. **Medallion Data Lake (`Apache Parquet Snappy`):**
   1. **Bronze (`data/lake/bronze/`):** Arsip mentah 3 sumber CSV (`1.000` transaksi pengiriman internal, `10` koridor rute Trans Jawa, `4` kategori komoditas kargo).
   2. **Silver (`data/lake/silver/`):** `staging_delivery_clean.parquet` (`1.000 x 31` kolom, `0` karantina, `0` duplikat, `263` nilai kosong `Logistics_Delay_Reason` diimputasi menjadi `116 None` dan `147 Unknown`).
   3. **Gold (`data/lake/gold/`):** 9 tabel *Kimball Multi Fact Star Schema* (`6 Conformed Dimensions` + `3 Core Fact Tables`) dan `etl_execution_audit_log.json`.
2. **Core Data Warehouse (`PostgreSQL 16` via Docker):**
   1. Skema relasional lengkap pada `sql/init_dwh_schema.sql`: 9 tabel *Star Schema* dengan *Primary Key*, *Foreign Key* (termasuk *Role Playing Dimension* `DimHub`), **8 indeks B Tree**, tabel `etl_execution_audit_log`, dan *view* **`vw_logistics_analytical_mart`**.
   2. Kueri rekonsiliasi otomatis pada `sql/validate_dwh.sql` (selisih `0,0` antara Sumber CSV, Gold Parquet, PostgreSQL 16, dan Dashboard).
3. **Dashboard BI Multi Modul (`Streamlit + Plotly`):**
   1. **Modul 1:** Ringkasan Eksekutif Logistik (OTDR `43,4%`, Total Pengiriman `1.000`, Rata Rata Keterlambatan `2,16 Jam`, Indeks Kesiapan Armada `76,6%`).
   2. **Modul 2:** Analisis Pengiriman dan Rute (Durasi Rencana vs Aktual, Distribusi Faktor Keterlambatan, Dampak Kondisi Jalur, Tabel CSV).
   3. **Modul 3:** Analisis Antrean Gudang Hub (Batas 45 Menit, Heatmap Hub vs Shift, Pola 24 Jam, Tabel CSV).
   4. **Modul 4:** Utilisasi dan Risiko Armada (Insiden Mekanis per Truk, Treemap Komoditas, Detail Riwayat CSV).
   5. **Modul 5:** Kualitas Data dan Audit ETL (Kelengkapan Bronze vs Gold, DAMA DMBOK 5 Dimensi, Imputasi 263 NULL, Validasi Batas, 6 Uji Konsistensi & Log ETL).
   6. **Konektor Hibrida Otomatis:** Membaca langsung dari **PostgreSQL 16 (`vw_logistics_analytical_mart`)** saat dijalankan lokal/Docker, dan otomatis beralih ke **Gold Parquet (9 Tabel)** saat berjalan di Streamlit Community Cloud.

---

## Ringkasan Evaluasi MTI (SUS & 10 Heuristik Nielsen)

1. **System Usability Scale (SUS, `N = 20` responden `R01` sampai `R20`):**
   1. Rata rata skor akhir: **`74,25` (`Grade B / Good`)**, melampaui *Industry Benchmark* `68,0` sebesar `+6,25` poin.
   2. Tingkat penyelesaian 5 skenario tugas (*Task Completion Rate*): **`99,0%`**.
2. **Nielsen's 10 Usability Heuristics (`N = 3` evaluator eksternal independen `E1`, `E2`, `E3`):**
   1. Rata rata keparahan gabungan: **`0,70` dari `4,00`** (`0` bencana usability, skor `H10 = 0,00` sempurna).
3. **Tindak Lanjut Iterasi v1.1:**
   1. Kartu KPI & Hero Banner responsif (`H8`), lencana koridor dinamis & pita Filter Aktif dengan tombol `Hapus Filter` sekali klik (`H1`, `H3`), peringatan sampel kecil `< 10` trip (`H5`), perbaikan donat keterlambatan & Treemap (`H2`, `H6`), penataan label & tabel lebar penuh Antrean Hub (`H6`, `H7`), serta penyeragaman Bahasa Indonesia penuh (`H2`).

---

## Cara Menjalankan Proyek Secara Lokal (Reproducibility)

### Prasyarat
1. Python `3.11+` (teruji pada `Python 3.13.14`)
2. Docker Desktop (untuk layanan `PostgreSQL 16`)

### Langkah Eksekusi
```powershell
# 1. Instal dependensi Python
pip install -r requirements.txt sqlalchemy psycopg2-binary

# 2. Nyalakan server Data Warehouse PostgreSQL 16 di Docker
docker compose up -d --wait postgres

# 3. Jalankan pipeline ETL Medallion dan muat 9 tabel Star Schema ke PostgreSQL 16
python etl/run_etl.py

# 4. Jalankan kueri SQL validasi dan rekonsiliasi KPI pada PostgreSQL 16
Get-Content sql\validate_dwh.sql | docker exec -i mif_logistics_postgres psql -U mif_admin -d mif_logistics_dwh

# 5. Jalankan aplikasi web Dashboard BI (otomatis terhubung ke PostgreSQL 16)
python -m streamlit run dashboard/app.py --server.port 8501
```

Buka peramban dan akses **`http://localhost:8501`**.

### Menjalankan Seluruh Layanan dengan Docker Compose
```powershell
docker compose up -d --build
```
