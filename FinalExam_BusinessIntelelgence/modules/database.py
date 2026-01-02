import mysql.connector
import pandas as pd
from config import config


def get_db_connection():
    return mysql.connector.connect(
        host=config.DB_HOST,
        user=config.DB_USER,
        password=config.DB_PASS,
        database=config.DB_NAME,
    )


def fetch_course_status():
    conn = get_db_connection()
    df = pd.read_sql("SELECT * FROM course_status", conn)
    conn.close()
    return df


def fetch_history_bolos(filter_mk=None):
    conn = get_db_connection()
    query = "SELECT * FROM riwayat_bolos"
    if filter_mk:
        if len(filter_mk) == 1:
            query += f" WHERE nama_matkul = '{filter_mk[0]}'"
        else:
            query += f" WHERE nama_matkul IN {tuple(filter_mk)}"
    query += " ORDER BY tanggal_input DESC"
    df = pd.read_sql(query, conn)
    conn.close()
    return df


def log_attendance(nama_matkul, pertemuan_ke):
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        # Cek Duplikasi
        cursor.execute(
            "SELECT * FROM riwayat_bolos WHERE nama_matkul=%s AND pertemuan_ke=%s",
            (nama_matkul, pertemuan_ke),
        )
        if cursor.fetchone():
            return "DUPLICATE"

        # Update Master
        sql_update = "UPDATE course_status SET total_bolos = total_bolos + 1 WHERE nama_matkul = %s"
        cursor.execute(sql_update, (nama_matkul,))

        # Insert History
        sql_insert = (
            "INSERT INTO riwayat_bolos (nama_matkul, pertemuan_ke) VALUES (%s, %s)"
        )
        cursor.execute(sql_insert, (nama_matkul, pertemuan_ke))

        conn.commit()
        return "SUCCESS"
    except Exception as e:
        print(f"Error: {e}")
        return "ERROR"
    finally:
        conn.close()


def delete_attendance(nama_matkul, pertemuan_ke):
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            "SELECT * FROM riwayat_bolos WHERE nama_matkul=%s AND pertemuan_ke=%s",
            (nama_matkul, pertemuan_ke),
        )
        if not cursor.fetchone():
            return "NOT_FOUND"

        sql_update = "UPDATE course_status SET total_bolos = total_bolos - 1 WHERE nama_matkul = %s AND total_bolos > 0"
        cursor.execute(sql_update, (nama_matkul,))

        sql_delete = (
            "DELETE FROM riwayat_bolos WHERE nama_matkul = %s AND pertemuan_ke = %s"
        )
        cursor.execute(sql_delete, (nama_matkul, pertemuan_ke))

        conn.commit()
        return "SUCCESS"
    except Exception as e:
        return "ERROR"
    finally:
        conn.close()
