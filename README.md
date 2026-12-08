# PT. MIF Logistics | Data Warehouse & Business Intelligence Dashboard

**Implementasi Data Warehouse dan Evaluasi Usability Dashboard untuk Optimalisasi User Experience Monitoring pada PT. MIF Logistics**

Proyek Ujian Akhir Semester (UAS) Mata Kuliah **Kecerdasan Bisnis (Bidang Manajemen Teknologi Informasi / MTI)**  
**Penulis:** Muhammad Irgi Fahrezha (`NIM. 2410817210005`)  
**Program Studi:** Teknologi Informasi, Fakultas Teknik, Universitas Lambung Mangkurat (ULM), Banjarmasin  

---

## Tautan Penting

1. **Live Dashboard (Iterasi Final v1.1):** https://miflogistics.streamlit.app/
2. **Branch Sebelum Revisi (Baseline v1.0):** `v1_baseline` (commit `0913b66`, dievaluasi pada Putaran 1 oleh 20 responden SUS & 3 evaluator Heuristik)
3. **Branch Sesudah Revisi (Iterasi v1.1):** `main` (versi pasca perbaikan triangulasi yang divalidasi kembali pada Putaran 2 oleh 20 responden & 3 evaluator yang sama)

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

## Ringkasan Evaluasi MTI Dua Putaran Berpasangan (SUS & 10 Heuristik Nielsen)

1. **System Usability Scale (SUS, `N = 20` responden berpasangan `R01` sampai `R20`):**
   1. **Putaran 1 (Versi 1.0 Baseline):** Rata rata **`74,25` (`Grade B / Good`)**, Median `73,75`, Lulus ambang 68,0 sebanyak `13/20` (`65,0%`), `2` Grade F (*Unacceptable*), dan *Task Completion Rate* `99,0%`.
   2. **Putaran 2 (Versi 1.1 Pasca Revisi):** Rata rata meningkat signifikan **`+3,88` poin menjadi `78,13` (`Grade B / Good`, `+10,13` di atas ambang industri `68,0`)**, Median **`78,75`** (`+5,00`), Standar Deviasi turun `14,94` menjadi **`11,81`**, Lulus ambang 68,0 melonjak menjadi **`16/20` (`80,0%`)**, **Grade F tereliminasi penuh (`0%`)**, dan *Task Completion Rate* mencapai **`100,0%` sempurna (`100/100`)**.
   3. **Uji Statistik Berpasangan (*Paired t test*, `df = 19`):** `t(19) = 1,955`, **`p = 0,0328` (signifikan pada uji peningkatan satu arah `alpha = 0,05`)**, *Cohen's dz* = `0,44`.
2. **Nielsen's 10 Usability Heuristics (`N = 3` evaluator eksternal independen berpasangan `E1`, `E2`, `E3`):**
   1. **Putaran 1 (Versi 1.0 Baseline):** Rata rata keparahan gabungan `0,70` dari `4,00` dengan `1` isu mayor (`H3` skor `3` oleh `E2`) dan `0` isu fatal.
   2. **Putaran 2 (Versi 1.1 Pasca Revisi):** Target kelayakan bebas isu mayor dan fatal tercapai **100% (`0` isu fatal skor 4 dan `0` isu mayor skor 3)**, dengan perbaikan langsung pada 5 prinsip sasaran (`H1`: `0,67 -> 0,33`, `H3`: `1,00 -> 0,67` dengan `E2` turun tuntas `3 -> 0`, `H5`: `1,33 -> 0,67` dengan `E2` & `E3` menjadi `0`, `H6`: `1,00 -> 0,67`, dan `H7`: `0,67 -> 0,33`). Rata rata `E2` turun `1,10 -> 0,80`, `E3` stabil `0,20`, dan `E1` menyimpulkan *"tidak ada, aman"*.
3. **Tindak Lanjut Iterasi v1.1 (Diverifikasi pada Putaran 2):**
   1. Kartu KPI & Hero Banner responsif (`H8`), lencana koridor dinamis & pita Filter Aktif dengan tombol `Hapus Filter` sekali klik (`H1`, `H3`), peringatan sampel kecil `< 10` trip (`H5`), perbaikan donat keterlambatan & Treemap (`H2`, `H6`), penataan label & tabel lebar penuh Antrean Hub (`H6`, `H7`), serta penyeragaman Bahasa Indonesia penuh (`H2`).

---

## Cara Menjalankan Proyek Secara Lokal (Reproducibility)

### Struktur Utama Repository
1. `raw/`: 3 dataset mentah CSV (`smart_logistics_enriched_dataset.csv`, `external_indonesia_route_reference.csv`, `external_cargo_commodity_reference.csv`).
2. `etl/run_etl.py`: Pipeline ETL Medallion (`Raw -> Bronze -> Silver -> Gold -> PostgreSQL 16`) lengkap dengan validasi kualitas data, *3x Retry Exponential Backoff* (`5, 15, 45` detik), logging ganda (`logs/etl_pipeline.log`), dan notifikasi email Gmail SMTP TLS.
3. `data/lake/`: Arsip terproses lapisan `bronze/`, `silver/staging_delivery_clean.parquet`, dan `gold/` (9 tabel Star Schema Parquet + `etl_execution_audit_log.json`).
4. `sql/`: `init_dwh_schema.sql` (DDL 9 tabel, 8 indeks B Tree, `vw_logistics_analytical_mart`) dan `validate_dwh.sql` (kueri validasi & rekonsiliasi KPI).
5. `dashboard/`: Aplikasi web interaktif 5 modul (`Streamlit + Plotly`) beserta aset visual.
6. `scripts/`: Otomatisasi penjadwalan harian (`schedule_etl_cron.txt`, `register_windows_task.ps1`) serta skrip *Backup & Disaster Recovery* (`backup_and_restore_dwh.ps1`, `backup_dwh.sh`).
7. `.env.example`: Templat variabel lingkungan kredensial SMTP & PostgreSQL (berkas `.env` lokal tidak pernah diunggah ke Git demi keamanan kredensial).

### Prasyarat
1. Python `3.11+` (teruji pada `Python 3.13.14`)
2. Docker Desktop (untuk layanan `PostgreSQL 16`)

### Langkah Eksekusi
```powershell
# 1. Instal dependensi Python
pip install -r requirements.txt sqlalchemy psycopg2-binary

# 2. (Opsional) Salin templat kredensial jika ingin mengaktifkan notifikasi email SMTP
Copy-Item .env.example .env

# 3. Nyalakan server Data Warehouse PostgreSQL 16 di Docker
docker compose up -d --wait postgres

# 4. Jalankan pipeline ETL Medallion dari raw CSV ke PostgreSQL 16
python etl/run_etl.py

# 5. Jalankan kueri SQL validasi dan rekonsiliasi KPI pada PostgreSQL 16
Get-Content sql\validate_dwh.sql | docker exec -i mif_logistics_postgres psql -U mif_admin -d mif_logistics_dwh

# 6. Jalankan aplikasi web Dashboard BI (otomatis terhubung ke PostgreSQL 16)
python -m streamlit run dashboard/app.py --server.port 8501
```

Buka peramban dan akses **`http://localhost:8501`**.

### Penjadwalan (Scheduling) & Backup / Disaster Recovery
```powershell
# Daftarkan jadwal ETL harian 02:00 WIB & Backup harian 04:45 WIB (Windows Task Scheduler)
powershell -ExecutionPolicy Bypass -File scripts\register_windows_task.ps1

# Jalankan backup PostgreSQL 16 (pg_dump) + arsip Gold Parquet (RPO <= 24 jam, RTO <= 2 jam)
powershell -ExecutionPolicy Bypass -File scripts\backup_and_restore_dwh.ps1

# Pemulihan (Restore) database dari berkas dump SQL + validasi rekonsiliasi otomatis
powershell -ExecutionPolicy Bypass -File scripts\backup_and_restore_dwh.ps1 -RestoreSqlFile backups\mif_dwh_YYYYMMDD_HHMMSS.sql
```

### Menjalankan Seluruh Layanan dengan Docker Compose
```powershell
docker compose up -d --build
```
