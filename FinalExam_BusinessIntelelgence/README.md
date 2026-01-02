# 🎓 Personal Data Lakehouse: Smart Student Attendance Manager

![Python](https://img.shields.io/badge/Python-3.9-blue)
![Docker](https://img.shields.io/badge/Docker-Compose-2496ED)
![Airflow](https://img.shields.io/badge/Apache%20Airflow-ETL-007A88)
![Streamlit](https://img.shields.io/badge/Streamlit-Dashboard-FF4B4B)

## 📖 Tentang Project
Project ini adalah implementasi **Data Lakehouse** skala kecil untuk memanajemen kuota absensi mahasiswa (Jatah Bolos). Sistem ini mengintegrasikan data Akademik (Jadwal/RPS) dengan data eksternal (Cuaca & Hari Libur) untuk memberikan rekomendasi preskriptif: *"Apakah hari ini aman untuk tidak masuk kuliah?"*

Dibangun menggunakan **Docker Container**, project ini mensimulasikan lingkungan Enterprise Data Engineering yang modern.

## 🏗️ Arsitektur & Teknologi
Project ini menerapkan **Medallion Architecture** (Bronze, Silver, Gold Layers) untuk menjaga integritas data.

### Tech Stack:
* **Orchestration:** Apache Airflow (Mengatur jadwal ETL tiap 5 menit).
* **Object Storage (Bronze Layer):** MinIO (Menyimpan Raw Data JSON).
* **Data Warehouse (Silver & Gold Layer):** MySQL 8.0.
* **Visualization:** Streamlit (Dashboard Interaktif).
* **Language:** Python (Pandas, SQL).

### Alur Data (Pipeline):
1.  **Extract:** Mengambil data cuaca (OpenWeather API), Libur (Nager API), dan Jadwal Kuliah.
2.  **Load (Bronze):** Simpan data mentah (JSON) ke **MinIO**.
3.  **Transform (Silver):** Cleaning data, validasi format, dan load ke tabel fisik **MySQL**.
4.  **Analytic (Gold):** Kalkulasi sisa jatah bolos menggunakan SQL View (ELT) untuk performa tinggi.
5.  **Visualize:** Streamlit membaca data Gold Layer dan menampilkan status "AMAN/BAHAYA".

## 🚀 Cara Menjalankan (Installation)

### Prasyarat
Pastikan di laptop sudah terinstall:
* [Docker Desktop](https://www.docker.com/products/docker-desktop/)
* Git

### Langkah-langkah
1.  **Clone Repository ini**
    ```bash
    git clone [https://github.com/username-lu/smart-attendance-lakehouse.git](https://github.com/username-lu/smart-attendance-lakehouse.git)
    cd smart-attendance-lakehouse
    ```

2.  **Setup Environment Variables**
    Duplikat file `.env.example` menjadi `.env`, lalu isi API Key yang diperlukan.
    ```bash
    cp .env.example .env
    # Edit file .env dan masukkan konfigurasi Database & API Key OpenWeather Anda
    ```

3.  **Jalankan Docker Container**
    Pastikan Docker Desktop sudah nyala, lalu jalankan:
    ```bash
    docker-compose up -d
    ```

4.  Akses Aplikas
    Tunggu beberapa menit hingga semua container sehat (`healthy`), lalu buka browser:
    📊 **Dashboard Streamlit:** [http://localhost:8501](http://localhost:8501)
    🌪️ **Airflow UI:** [http://localhost:8080](http://localhost:8080) (User/Pass: airflow/airflow)
    🗄️ **MinIO Console:** [http://localhost:9001](http://localhost:9001)

## 📂 Struktur Folder
```text
├── dags/                   # Skrip ETL Python (Airflow DAGs)
├── logs/                   # Log Airflow (Di-ignore git)
├── plugins/                # Plugin tambahan Airflow
├── script/                 # SQL Script untuk init Database
├── streamlit/              # Kodingan Dashboard UI
├── docker-compose.yaml     # Konfigurasi Infrastruktur
├── .env                    # Kredensial (JANGAN DI UPLOAD)
└── README.md               # Dokumentasi ini