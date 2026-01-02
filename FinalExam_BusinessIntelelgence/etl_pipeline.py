import pandas as pd
import mysql.connector
from datetime import datetime
import json
import requests
from config import config
import sys
import os
import modules.database as database
import modules.services as services
import gspread
from oauth2client.service_account import ServiceAccountCredentials
from minio import Minio
from io import BytesIO

MINIO_CONF = {
    "endpoint": config.MINIO_ENDPOINT,
    "access_key": "minioadmin",
    "secret_key": "minioadmin",
    "bucket_name": "academic-data-lake",
    "secure": False,
}


# ==============================================================================
# 1. EXTRACT (AMBIL DATA -> UPLOAD KE MINIO)
# ==============================================================================
def extract_to_datalake():
    print(" [1/3] Starting Extraction (Source -> MinIO)...")
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    # --- SUMBER 1: GOOGLE SHEETS ---
    df_sheet = pd.DataFrame()
    try:
        scope = [
            "https://spreadsheets.google.com/feeds",
            "https://www.googleapis.com/auth/drive",
        ]
        creds = ServiceAccountCredentials.from_json_keyfile_name(
            config.SHEETS_FILE, scope
        )
        client = gspread.authorize(creds)
        sheet_url = "https://docs.google.com/spreadsheets/d/18_uWube15BxLlRQm8VBIrJ9gWKmUDAn-jXCqendj4-E/edit"
        sheet = client.open_by_url(sheet_url)
        worksheet = sheet.sheet1

        print("     Sedot data dari Google Drive...")
        data = worksheet.get_all_records()
        df_sheet = pd.DataFrame(data)
        print(f"   ✅ Sumber 1 (GSheets): Berhasil tarik {len(df_sheet)} baris.")
    except Exception as e:
        print(f"   ❌ Gagal konek ke Google Sheets: {e}")
        return None, None

    # --- SUMBER 2: MYSQL STATUS ---
    try:
        df_sql = database.fetch_course_status()
        print("   ✅ Sumber 2 (MySQL): Status Real-time aman.")
    except:
        print("   ⚠️ Warning: Gagal connect MySQL (Skip untuk run pertama).")

    # --- SUMBER 3: WEATHER API ---
    try:
        weather = services.fetch_weather_data()
        if weather:
            weather_desc = weather["weather"][0]["description"]
            print(f"   ✅ Cuaca Berhasil: {weather_desc}")
        else:
            print("   ⚠️ Data Cuaca Kosong (None)")
            weather_desc = "Unknown"

    except Exception as e:
        print(f"   ❌ ERROR API CUACA: {e}")
        weather_desc = "Unknown"

    # --- SUMBER 4: HOLIDAY API (Nager.Date) ---
    libur_nasional = []
    try:
        tahun_ini = datetime.now().year
        url_libur = f"https://date.nager.at/api/v3/publicholidays/{tahun_ini}/ID"
        r = requests.get(url_libur)
        if r.status_code == 200:
            raw_libur = r.json()
            for item in raw_libur:
                libur_nasional.append(
                    {"tanggal": item["date"], "nama_libur": item["localName"]}
                )
            print(
                f"   ✅ Sumber 4 (Holiday API): Tarik {len(libur_nasional)} hari libur."
            )
        else:
            print("   ⚠️ Gagal tarik data libur (API Down).")
    except Exception as e:
        print(f"   ⚠️ Error API Libur: {e}")

    try:
        data_package = {
            "meta": {"timestamp": timestamp, "cuaca_saat_extract": weather_desc},
            "jadwal_kuliah": df_sheet.to_dict(orient="records"),
            "data_libur": libur_nasional,
        }

        client = Minio(
            MINIO_CONF["endpoint"],
            access_key=MINIO_CONF["access_key"],
            secret_key=MINIO_CONF["secret_key"],
            secure=MINIO_CONF["secure"],
        )

        if not client.bucket_exists(MINIO_CONF["bucket_name"]):
            client.make_bucket(MINIO_CONF["bucket_name"])
            print(f"    Bucket baru dibuat: {MINIO_CONF['bucket_name']}")

        json_str = json.dumps(data_package).encode("utf-8")
        json_bytes = BytesIO(json_str)

        filename = f"raw_lakehouse_{timestamp}.json"
        client.put_object(
            MINIO_CONF["bucket_name"],
            filename,
            data=json_bytes,
            length=len(json_str),
            content_type="application/json",
        )

        print(
            f"  MINIO SUCCESS: Data tersimpan di '{MINIO_CONF['bucket_name']}/{filename}'"
        )
        return timestamp, weather_desc

    except Exception as e:
        print(f"Gagal Upload ke MinIO: {e}")
        print("      Cek: Apakah Docker MinIO sudah jalan?")
        return None, None


# ==============================================================================
# 2. TRANSFORM (DOWNLOAD DARI MINIO -> OLAH DATA)
# ==============================================================================
def transform_data(timestamp, weather_desc):
    print("🔄 [2/3] Transforming Data (Read from MinIO)...")

    try:
        # 1. Konek lagi ke MinIO
        client = Minio(
            MINIO_CONF["endpoint"],
            access_key=MINIO_CONF["access_key"],
            secret_key=MINIO_CONF["secret_key"],
            secure=MINIO_CONF["secure"],
        )

        # 2. Download Object (Baca langsung dari server)
        filename = f"raw_lakehouse_{timestamp}.json"
        response = client.get_object(MINIO_CONF["bucket_name"], filename)

        # 3. Parsing JSON
        data_package = json.loads(response.read())
        response.close()
        response.release_conn()

        # Ambil isinya
        df_raw = pd.DataFrame(data_package["jadwal_kuliah"])
        list_libur = data_package["data_libur"]

        # (Fitur Tambahan) Cek Libur Hari Ini
        hari_ini_str = datetime.now().strftime("%Y-%m-%d")
        cek_libur = [x for x in list_libur if x["tanggal"] == hari_ini_str]
        if cek_libur:
            print(f"    INFO: Hari ini terdeteksi libur '{cek_libur[0]['nama_libur']}'")

    except Exception as e:
        print(f"   Gagal download dari MinIO: {e}")
        return None

    try:
        df_realtime_status = database.fetch_course_status()
    except:
        df_realtime_status = pd.DataFrame()

    final_rows = []

    for index, row in df_raw.iterrows():
        semester = row["Semester"]
        nama_mk = row["Mata Kuliah"]

        if semester < 5:
            total_bolos = row["History Absen"]
            status_data = "Historical"
            cuaca = "Historical Data"
        elif semester == 5:
            if not df_realtime_status.empty:
                cek_db = df_realtime_status[
                    df_realtime_status["nama_matkul"] == nama_mk
                ]
                total_bolos = cek_db["total_bolos"].values[0] if not cek_db.empty else 0
            else:
                total_bolos = 0
            status_data = "Active"
            cuaca = weather_desc
        else:
            total_bolos = 0
            status_data = "Future Plan"
            cuaca = "N/A"

        max_jatah = 4 if row["SKS"] >= 3 else 3
        sisa_jatah = max_jatah - total_bolos

        if sisa_jatah <= 0:
            status_kehadiran = "CRITICAL"
        elif sisa_jatah == 1:
            status_kehadiran = "WARNING"
        else:
            status_kehadiran = "SAFE"

        final_rows.append(
            {
                "nama_matkul": nama_mk,
                "semester": semester,
                "sks": row["SKS"],
                "hari_jadwal": row["Tanggal"],
                "jam_mulai": row["Jam"],
                "topik": row["Topik Pertemuan"],
                "tingkat_kepentingan": row["Tingkat Kepentingan"],
                "tipe_pertemuan": row["Tipe Pertemuan"],
                "max_jatah": max_jatah,
                "status_kehadiran": status_kehadiran,
                "sisa_jatah": sisa_jatah,
                "cuaca": cuaca,
                "status_data": status_data,
            }
        )

    return pd.DataFrame(final_rows)


# ==============================================================================
# 3. LOAD (SIMPAN KE MYSQL WAREHOUSE)
# ==============================================================================
def load_to_warehouse(df_transformed):
    print(" [3/3] Loading to MySQL Data Warehouse...")

    if df_transformed is None or df_transformed.empty:
        print("    Tidak ada data untuk di-load.")
        return

    conn = mysql.connector.connect(
        host=config.DB_HOST,
        user=config.DB_USER,
        password=config.DB_PASS,
        database=config.DW_NAME,
        port=config.DB_PORT,
    )
    cursor = conn.cursor()

    cursor.execute("SET FOREIGN_KEY_CHECKS = 0")
    cursor.execute("TRUNCATE TABLE fact_absensi_harian")
    cursor.execute("TRUNCATE TABLE dim_mata_kuliah")
    cursor.execute("SET FOREIGN_KEY_CHECKS = 1")

    count = 0
    for index, row in df_transformed.iterrows():
        sql_dim = """
            INSERT INTO dim_mata_kuliah 
            (nama_matkul, semester, sks, hari_jadwal, jam_mulai, topik, tingkat_kepentingan, tipe_pertemuan, max_jatah)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
        """
        val_dim = (
            row["nama_matkul"],
            row["semester"],
            row["sks"],
            row["hari_jadwal"],
            row["jam_mulai"],
            row["topik"],
            row["tingkat_kepentingan"],
            row["tipe_pertemuan"],
            row["max_jatah"],
        )
        cursor.execute(sql_dim, val_dim)
        id_matkul = cursor.lastrowid

        sql_fact = """
            INSERT INTO fact_absensi_harian 
            (id_matkul, id_waktu, status_kehadiran, sisa_jatah_saat_ini, cuaca_saat_ini)
            VALUES (%s, 1, %s, %s, %s)
        """
        val_fact = (id_matkul, row["status_kehadiran"], row["sisa_jatah"], row["cuaca"])
        cursor.execute(sql_fact, val_fact)
        count += 1

    conn.commit()
    conn.close()
    print(f"✅ FINISH! {count} data sukses masuk Data Warehouse.")


def run_etl():
    ts, weather = extract_to_datalake()
    if ts:
        df = transform_data(ts, weather)
        load_to_warehouse(df)


if __name__ == "__main__":
    run_etl()
