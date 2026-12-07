import json
import os
import datetime
from config.settings import DATA_DIR

def pastikan_folder_ada():
    if not os.path.exists(DATA_DIR):
        os.makedirs(DATA_DIR)

def baca_json(file_path):
    pastikan_folder_ada()
    if not os.path.exists(file_path):
        return []
    try:
        with open(file_path, "r", encoding="utf-8") as file:
            return json.load(file)
    except json.JSONDecodeError:
        waktu = datetime.datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        nama_backup = f"{file_path}.corrupted_{waktu}"

        os.rename(file_path, nama_backup)
        print(F"\n[WARNING] File {os.path.basename(file_path)} rusak/korup!")
        print(f"Data lama diamankan ke: {nama_backup}")
        print("File baru akan dibuat untuk menyimpan data.\n")

        return []

    except Exception as e:
        print(f"\n[ERROR] Terjadi kesalahan saat membaca file {file_path}: {e}")
        return []

def simpan_json(file_path, data):
    pastikan_folder_ada()
    temp_file = file_path + ".tmp"
    
    try:
        with open(temp_file, "w", encoding="utf-8") as file:
            json.dump(data, file, indent=4, ensure_ascii=False)
        os.replace(temp_file, file_path)
    except Exception as e:
        if os.path.exists(temp_file):
            os.remove(temp_file)
        print(f"\n[ERROR] Terjadi kesalahan saat menyimpan file {file_path}: {e}")
        raise e