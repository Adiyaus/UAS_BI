import streamlit as st
import pandas as pd
import mysql.connector
from config import config 
from datetime import datetime
import re
import requests 

# 1. SETUP PAGE & CUSTOM CSS
st.set_page_config(
    page_title="Academic Risk Calculator",
    page_icon="🎓",
    layout="wide"
)

st.markdown("""
<style>
    .figma-card {
        background-color: #1E1E1E;
        border-radius: 16px;
        padding: 20px;
        margin-bottom: 15px;
        border: 1px solid #333;
        box-shadow: 0 4px 6px rgba(0,0,0,0.3);
        color: white;
        height: 100%;
        display: flex;
        flex-direction: column;
        justify-content: space-between;
    }
    .card-header { display: flex; justify-content: space-between; margin-bottom: 12px; }
    .matkul-title { font-size: 18px; font-weight: 700; color: #FFFFFF; width: 70%; }
    .jam-badge { background-color: #2D2D2D; padding: 4px 8px; border-radius: 6px; font-size: 12px; font-weight: 600; }
    .advice-bubble { background-color: #2C2C2C; border-radius: 8px; padding: 12px; margin: 10px 0; border-left: 3px solid #F2C94C; }
    .priority-text { font-size: 11px; color: #BDBDBD; text-transform: uppercase; font-weight: 700; display: block; }
    .advice-text { font-size: 13px; color: #E0E0E0; font-style: italic; }
    .card-footer { display: flex; justify-content: space-between; align-items: flex-end; margin-top: 12px; border-top: 1px solid #333; padding-top: 12px; }
    .badge { padding: 5px 12px; border-radius: 20px; font-size: 12px; font-weight: 700; display: inline-block; }
    .bg-offline { background-color: #F2C94C; color: #121212; }
    .bg-online { background-color: #56CCF2; color: #121212; }
    .bg-uts { background-color: #EB5757; color: white; }
    .bg-safe { background-color: #6FCF97; color: #121212; }
    .big-number { font-size: 36px; font-weight: 800; line-height: 1; text-align: right; }
    .num-safe { color: #6FCF97; }
    .num-warning { color: #F2994A; }
    .num-critical { color: #EB5757; }
</style>
""", unsafe_allow_html=True)

# 2. FUNGSI DATABASE & API
def get_db_connection():
    return mysql.connector.connect(
        host=config.DB_HOST, user=config.DB_USER, password=config.DB_PASS, database=config.DW_NAME
    )

def get_semester_list():
    conn = get_db_connection()
    try:
        df = pd.read_sql("SELECT DISTINCT semester FROM dim_mata_kuliah ORDER BY semester DESC", conn)
        return df['semester'].tolist()
    except: return [5]
    finally: conn.close()

def load_data(semester):
    conn = get_db_connection()
    query = f"""
    SELECT 
        dm.hari_jadwal AS Tanggal,
        dm.jam_mulai AS Jam,
        dm.nama_matkul AS Mata_Kuliah,
        dm.topik AS Topik_Pertemuan,
        dm.sks AS SKS,
        dm.tipe_pertemuan AS Tipe,
        dm.tingkat_kepentingan AS Penting,
        dm.max_jatah AS Max_Jatah,
        -- Hitung total bolos langsung dari tabel log (sumber kebenaran)
        (SELECT COUNT(*) FROM riwayat_bolos rb 
         WHERE rb.nama_matkul = dm.nama_matkul 
         AND rb.semester = dm.semester) AS Total_Bolos,
        fa.cuaca_saat_ini AS Info_Cuaca
    FROM dim_mata_kuliah dm
    LEFT JOIN fact_absensi_harian fa ON dm.id_matkul = fa.id_matkul
    WHERE dm.semester = {semester}
    ORDER BY STR_TO_DATE(dm.hari_jadwal, '%d/%m/%Y') ASC
    """
    df = pd.read_sql(query, conn)
    conn.close()

    if not df.empty:
        # Hitung Sisa Jatah Real-time
        df['Sisa_Jatah'] = df['Max_Jatah'] - df['Total_Bolos']

        status_list = []
        for sisa in df['Sisa_Jatah']:
            if sisa <= 0: status_list.append('CRITICAL')
            elif sisa == 1: status_list.append('WARNING')
            else: status_list.append('SAFE')
        
        df['Status_Risk'] = status_list
        
    return df

@st.cache_data

@st.cache_data
def get_holidays_data():
    """
    Narik data libur Indonesia dari Repository Komunitas (guangrei/APIHariLibur_V2).
    Sumber ini lebih akurat daripada API internasional karena dikelola dev lokal sesuai SKB 3 Menteri.
    """
    try:
        url = "https://raw.githubusercontent.com/guangrei/APIHariLibur_V2/main/calendar.min.json"
        response = requests.get(url, timeout=10)
        
        if response.status_code == 200:
            return response.json() 
        return {}
    except Exception as e:
        return {}

def check_is_holiday(date_obj):
    """
    Cek tanggal tertentu apakah libur, pake metode Lookup O(1) yang cepet.
    """
    holidays_dict = get_holidays_data()
    
    date_str = date_obj.strftime("%Y-%m-%d")
    

    if date_str in holidays_dict:
        data_hari = holidays_dict[date_str]
        

        if data_hari.get('holiday', False):
            raw_summary = data_hari.get('summary', ['Libur Nasional'])
            holiday_name = raw_summary[0] if isinstance(raw_summary, list) else raw_summary
            return True, holiday_name
            
    return False, None

def get_skipped_meetings(nama_matkul, semester):
    conn = get_db_connection()
    try:
        query = "SELECT pertemuan_ke FROM riwayat_bolos WHERE nama_matkul = %s AND semester = %s"
        df = pd.read_sql(query, conn, params=(nama_matkul, semester))
        return df['pertemuan_ke'].tolist()
    finally: conn.close()

def add_bolos(nama_matkul, semester, pertemuan_ke):
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("INSERT INTO riwayat_bolos (nama_matkul, semester, pertemuan_ke) VALUES (%s, %s, %s)", (nama_matkul, semester, pertemuan_ke))
        cursor.execute("SELECT id_matkul FROM dim_mata_kuliah WHERE nama_matkul = %s AND semester = %s", (nama_matkul, semester))
        results = cursor.fetchall()
        if results:
            ids = [str(r[0]) for r in results]
            ids_str = ",".join(ids)
            cursor.execute(f"UPDATE fact_absensi_harian SET sisa_jatah_saat_ini = sisa_jatah_saat_ini - 1 WHERE id_matkul IN ({ids_str})")
            cursor.execute(f"UPDATE fact_absensi_harian SET status_kehadiran = CASE WHEN sisa_jatah_saat_ini <= 0 THEN 'CRITICAL' WHEN sisa_jatah_saat_ini = 1 THEN 'WARNING' ELSE 'SAFE' END WHERE id_matkul IN ({ids_str})")
            conn.commit()
            st.toast(f"✅ Bolos tercatat: {nama_matkul} (Pert. {pertemuan_ke})", icon="📉")
    except Exception as e: st.error(f"Error: {e}")
    finally: conn.close()

def delete_bolos(id_riwayat, nama_matkul, semester):
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("DELETE FROM riwayat_bolos WHERE id = %s", (id_riwayat,))
        cursor.execute("SELECT id_matkul FROM dim_mata_kuliah WHERE nama_matkul = %s AND semester = %s", (nama_matkul, semester))
        results = cursor.fetchall()
        if results:
            ids = [str(r[0]) for r in results]
            ids_str = ",".join(ids)
            cursor.execute(f"UPDATE fact_absensi_harian SET sisa_jatah_saat_ini = sisa_jatah_saat_ini + 1 WHERE id_matkul IN ({ids_str})")
            cursor.execute(f"UPDATE fact_absensi_harian SET status_kehadiran = CASE WHEN sisa_jatah_saat_ini <= 0 THEN 'CRITICAL' WHEN sisa_jatah_saat_ini = 1 THEN 'WARNING' ELSE 'SAFE' END WHERE id_matkul IN ({ids_str})")
            conn.commit()
            st.toast(f"♻️ Input dibatalkan. Jatah {nama_matkul} kembali!", icon="📈")
    except Exception as e: st.error(f"Error: {e}")
    finally: conn.close()

# 3. LOGIC & LAYOUT
st.title("Academic Risk Calculator Pro")

col_nav1, col_nav2, col_nav3 = st.columns([1, 1, 2])
with col_nav1:
    sem_opts = get_semester_list()
    selected_semester = st.selectbox("Pilih Semester", sem_opts, index=0)
df = load_data(selected_semester)

with col_nav2:
    default_date = datetime.now()
    selected_date = st.date_input("Cek Jadwal Tanggal", default_date)
    str_date = selected_date.strftime("%d/%m/%Y")

with col_nav3:
    schedule_today = df[df['Tanggal'] == str_date]
    count_class = len(schedule_today)

    is_holiday, holiday_name = check_is_holiday(selected_date)
    
    if is_holiday:
        st.error(f"**LIBUR NASIONAL:** {holiday_name}. Kampus Tutup, Lanjut Tidur!", icon="🏖️")
    
    elif count_class > 0:
        st.info(f"Hari ini ada {count_class} Mata Kuliah. Cek detail di bawah!", icon="🤖")
    else:
        st.success("Hari ini KOSONG. Rebahan time!", icon="🛌")

st.markdown("---")

if not schedule_today.empty and not is_holiday:
    st.subheader(f"⚡ Jadwal Hari Ini ({str_date})")
    cols = st.columns(2)
    for i, (index, row) in enumerate(schedule_today.iterrows()):
        col_idx = i % 2
        tipe_raw = row['Tipe']
        tipe_cls = 'bg-offline' if 'Offline' in tipe_raw else 'bg-online' if 'Online' in tipe_raw else 'bg-uts'
        sisa = row['Sisa_Jatah']
        num_cls = 'num-critical' if sisa <= 1 else 'num-warning' if sisa == 2 else 'num-safe'
        
        cuaca = row['Info_Cuaca'].lower() if row['Info_Cuaca'] else "cerah"
        saran = "Gas masuk!"
        if sisa <= 1: saran = "Jangan bolos woy!"
        elif "Online" in tipe_raw: saran = "Santuy online."
        
        html_card = f"""
<div class="figma-card">
<div class="card-header"><div class="matkul-title">{row['Mata_Kuliah']}</div><div class="jam-badge">⏰ {row['Jam']}</div></div>
<div class="advice-bubble"><span class="priority-text">{row['Penting']} PRIORITY</span><span class="advice-text">"Cuaca {cuaca}. {saran}"</span></div>
<div class="card-footer"><div class="badge {tipe_cls}">{tipe_raw}</div><div><div class="sisa-label">Sisa Jatah</div><div class="big-number {num_cls}">{sisa}x</div></div></div>
</div>
"""
        with cols[col_idx]: st.markdown(html_card, unsafe_allow_html=True)

elif is_holiday:
    st.markdown(f"""
    <div style="text-align: center; padding: 40px; background-color: #2c2c2c; border-radius: 15px; border: 1px dashed #F2C94C;">
        <h1>🏖️</h1>
        <h3>Hari ini adalah {holiday_name}</h3>
        <p>Tidak ada perkuliahan. Nikmati hari liburmu!</p>
    </div>
    """, unsafe_allow_html=True)

else: st.write("")

# 4. MONITORING AKADEMIK
st.markdown("---")
st.subheader("Monitoring Akademik")

if not df.empty:
    df_unique = df.drop_duplicates(subset=['Mata_Kuliah'])
    m1, m2, m3 = st.columns(3)
    m1.metric("Status KRITIS 🚨", f"{len(df_unique[df_unique['Status_Risk'] == 'CRITICAL'])} Matkul")
    m2.metric("Status WASPADA ⚠️", f"{len(df_unique[df_unique['Status_Risk'] == 'WARNING'])} Matkul")
    m3.metric("Status AMAN ✅", f"{len(df_unique[df_unique['Status_Risk'] == 'SAFE'])} Matkul")

col_filter, _ = st.columns([1, 2])
with col_filter:
    list_matkul = ["Semua Mata Kuliah"] + df['Mata_Kuliah'].unique().tolist()
    filter_matkul = st.selectbox("🔍 Filter Mata Kuliah:", list_matkul)

st.write("")

def color_risk(val):
    if val == 'CRITICAL': return 'color: #ff4b4b; font-weight: bold'
    elif val == 'WARNING': return 'color: #ffa421; font-weight: bold'
    elif val == 'SAFE': return 'color: #21c354; font-weight: bold'
    return ''

def highlight_absent(row):
    if row['Status_Kehadiran'] == '❌ Tidak Hadir':
        return ['background-color: #3e2723'] * len(row)
    return [''] * len(row)

if filter_matkul == "Semua Mata Kuliah":
    df_summary = df.drop_duplicates(subset=['Mata_Kuliah'])[[
        'Mata_Kuliah', 'SKS', 'Max_Jatah', 'Sisa_Jatah', 'Status_Risk'
    ]].reset_index(drop=True)
    df_summary['Ratio'] = df_summary['Sisa_Jatah'] / df_summary['Max_Jatah']
    
    st.dataframe(
        df_summary.style.map(color_risk, subset=['Status_Risk']),
        use_container_width=True, hide_index=True,
        column_order=("Mata_Kuliah", "SKS", "Ratio", "Sisa_Jatah", "Status_Risk"),
        column_config={
            "Ratio": st.column_config.ProgressColumn("Ketersediaan Jatah", format="%.2f", min_value=0, max_value=1),
            "Status_Risk": st.column_config.TextColumn("Status"),
        }
    )

else:
    df_detail = df[df['Mata_Kuliah'] == filter_matkul].reset_index(drop=True)
    skipped_list = get_skipped_meetings(filter_matkul, selected_semester)
    status_list = []
    for index, row in df_detail.iterrows():
        match = re.search(r'\d+', row['Topik_Pertemuan']) 
        if match:
            pert_ke = int(match.group())
            if pert_ke in skipped_list: status_list.append("❌ Tidak Hadir")
            else: status_list.append("✅ Hadir / Jadwal")
        else:
            if "UTS" in row['Topik_Pertemuan']: status_list.append("📝 UTS")
            elif "UAS" in row['Topik_Pertemuan']: status_list.append("📝 UAS")
            else: status_list.append("-")
    df_detail['Status_Kehadiran'] = status_list
    view_colums = ['Tanggal', 'Jam', 'Topik_Pertemuan', 'Tipe', 'Status_Kehadiran']
    st.dataframe(
        df_detail[view_colums].style.apply(highlight_absent, axis=1),
        use_container_width=True, hide_index=True
    )

# 5. MANAJEMEN INPUT
st.markdown("---")
st.subheader("⚙️ Manajemen Absensi")
tab_input, tab_history = st.tabs(["Input Absen", "Log & Pembatalan"])

with tab_input:
    with st.form("form_bolos"):
        c1, c2 = st.columns([2, 1])
        with c1: input_matkul = st.selectbox("Pilih Mata Kuliah:", df['Mata_Kuliah'].unique())
        with c2: input_pertemuan = st.selectbox("Pertemuan Ke-", range(1, 17))
        if st.form_submit_button("Simpan: Saya Absen", type="primary"):
            add_bolos(input_matkul, selected_semester, input_pertemuan)
            st.rerun() 

with tab_history:
    conn = get_db_connection()
    try:
        df_history = pd.read_sql(f"SELECT * FROM riwayat_bolos WHERE semester = {selected_semester} ORDER BY tanggal_input DESC", conn)
        if not df_history.empty:
            for index, row in df_history.iterrows():
                with st.container(border=True):
                    c1, c2, c3, c4 = st.columns([3, 1, 2, 1])
                    with c1: st.markdown(f"**{row['nama_matkul']}**")
                    with c2: st.markdown(f"Pertemuan **{row['pertemuan_ke']}**")
                    with c3: st.caption(f"{row['tanggal_input']}")
                    with c4: 
                        if st.button("🗑️ Hapus", key=f"del_{row['id']}"):
                            delete_bolos(row['id'], row['nama_matkul'], row['semester'])
                            st.rerun()
        else: st.info("Belum ada riwayat bolos.")
    except: st.error("Tabel riwayat belum siap.")
    finally: conn.close()