from airflow import DAG
from airflow.operators.python import PythonOperator
from datetime import datetime, timedelta
import sys
import os
sys.path.append("/opt/airflow/project")
from etl_pipeline import extract_to_datalake
from etl_pipeline import transform_data
from etl_pipeline import load_to_warehouse


def task_1_extract(**kwargs):
    timestamp, weather = extract_to_datalake()

    if timestamp is None:
        raise ValueError("Extract Gagal!")

    kwargs["ti"].xcom_push(key="timestamp", value=timestamp)
    kwargs["ti"].xcom_push(key="weather", value=weather)


def task_2_transform(**kwargs):
    ti = kwargs["ti"]
    ts = ti.xcom_pull(key="timestamp", task_ids="extract_data")
    weather = ti.xcom_pull(key="weather", task_ids="extract_data")

    df = transform_data(ts, weather)
    return df.to_json()


def task_3_load(**kwargs):
    ti = kwargs["ti"]
    json_data = ti.xcom_pull(task_ids="transform_data")

    import pandas as pd

    df = pd.read_json(json_data)
    load_to_warehouse(df)


# --- DEFINISI DAG ---
default_args = {
    "owner": "mahasiswa_ambis",
    "retries": 1,
    "retry_delay": timedelta(minutes=1),
}

with DAG(
    "uas_bi_etl_pipeline",
    default_args=default_args,
    description="Pipeline Otomatis UAS BI (Extract-Transform-Load)",
    schedule_interval="*/5 * * * *",
    start_date=datetime(2025, 1, 1),
    catchup=False,
    tags=["uas", "bi", "docker"],
) as dag:

    t1 = PythonOperator(task_id="extract_data", python_callable=task_1_extract)

    t2 = PythonOperator(task_id="transform_data", python_callable=task_2_transform)

    t3 = PythonOperator(task_id="load_data", python_callable=task_3_load)

    # Urutan Kerja: T1 -> T2 -> T3
    t1 >> t2 >> t3
