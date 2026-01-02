import pandas as pd
import gspread
import requests
import streamlit as st
from oauth2client.service_account import ServiceAccountCredentials
from config import config


# --- GOOGLE SHEETS SERVICE ---
@st.cache_data(ttl=600)
def fetch_schedule_data():
    try:
        scope = [
            "https://spreadsheets.google.com/feeds",
            "https://www.googleapis.com/auth/drive",
        ]
        creds = ServiceAccountCredentials.from_json_keyfile_name(
            config.SHEETS_FILE, scope
        )
        client = gspread.authorize(creds)
        sheet = client.open(config.SPREADSHEET_NAME).sheet1

        data = sheet.get_all_values()
        df = pd.DataFrame(data)
        df = df.iloc[1:]  

        target_cols = [
            config.IDX_TANGGAL,
            config.IDX_MULAI,
            config.IDX_SELESAI,
            config.IDX_TOPIK,
            config.IDX_PENTING,
            config.IDX_MATKUL,
        ]

        df_clean = df[target_cols].copy()
        df_clean.columns = [
            "Tanggal",
            "Mulai",
            "Selesai",
            "Topik",
            "Penting",
            "Mata_Kuliah",
        ]
        df_clean["Jam"] = df_clean["Mulai"] + " - " + df_clean["Selesai"]

        return df_clean[["Tanggal", "Jam", "Topik", "Penting", "Mata_Kuliah"]]
    except Exception as e:
        st.error(f"Gagal koneksi Sheets: {e}")
        return pd.DataFrame()


# --- WEATHER SERVICE ---
def fetch_weather_data():
    api_key = config.WEATHER_API_KEY
    city = config.KOTA_DEFAULT
    url = f"http://api.openweathermap.org/data/2.5/weather?q={config.KOTA_DEFAULT},ID&appid={config.WEATHER_API_KEY}&units=metric&lang=id"
    print(f"   🔎 Debug URL: {url}")
    try:
        response = requests.get(url)
        if response.status_code == 200:
            return response.json()
        else:
            print(f"   ❌ API Error: {response.status_code}")
            print(f"   ❌ Pesan: {response.text}")
        return None
    except Exception as e:
        print(f"   ❌ Koneksi Error: {e}")
        return None


# SMART ADVISOR
def analyze_risk(sisa_jatah, importance, weather_desc):
    importance = str(importance).strip().lower()
    weather_desc = str(weather_desc).lower()
    is_raining = "hujan" in weather_desc

    if sisa_jatah <= 0:
        return "danger", "⛔ Jatah Habis!", "Wajib masuk, gak ada alasan lain."

    if importance == "high":
        if is_raining:
            return (
                "warning",
                "🌧️ Hujan Deras",
                "Topik High Priority. Pake jas hujan, tetep gas!",
            )
        else:
            return "warning", "☀️ Cuaca Aman", "Topik penting. Jangan males gerak."

    elif importance == "medium":
        if sisa_jatah == 1:
            return "warning", "⚠️ Nyawa Kritis", "Sisa 1 doang. Simpen buat darurat aja."
        else:
            if is_raining:
                return (
                    "success",
                    "☔ Hujan",
                    "Boleh skip. Topik medium + Hujan = Enak tidur.",
                )
            else:
                return "info", "✅ Aman", "Cuaca mendukung buat kuliah. Gas aja."

    else: 
        if sisa_jatah > 1:
            if is_raining:
                return (
                    "success",
                    "🛌 Magor Time",
                    "Hujan + Topik Low = Kombinasi pas buat bolos.",
                )
            else:
                return (
                    "success",
                    "🍃 Santai",
                    "Boleh bolos, tapi sayang cuaca lagi cerah.",
                )
        else:
            return "warning", "⚠️ Sayang Nyawa", "Topik santai sih, tapi jatah lu tipis."


# --- STYLING UTILS ---
def get_risk_color_style(val):
    val_str = str(val)
    if "SAFE" in val_str:
        return "color: #2ecc71; font-weight: bold;"
    elif "WARNING" in val_str:
        return "color: #f39c12; font-weight: bold;"
    elif "CRITICAL" in val_str:
        return "color: #e74c3c; font-weight: bold;"
    return ""


def highlight_critical_matkul(data):
    df_styles = pd.DataFrame("", index=data.index, columns=data.columns)
    mask_critical = data["status_aman"].str.contains("CRITICAL", na=False)
    mask_warning = data["status_aman"].str.contains("WARNING", na=False)
    df_styles.loc[mask_critical, "Mata_Kuliah"] = "color: #e74c3c; font-weight: bold;"
    df_styles.loc[mask_warning, "Mata_Kuliah"] = "color: #f39c12; font-weight: bold;"
    return df_styles
