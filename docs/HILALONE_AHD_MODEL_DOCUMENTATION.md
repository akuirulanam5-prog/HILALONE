# Dokumentasi Model Automatic Hilal Detection (AHD) ALPHA — HILALONE

Dokumen ini mencatat identitas model AI aktif, metadata evaluasi, konfigurasi inferensi, integritas berkas, serta prosedur *rollback* untuk fitur **Automatic Hilal Detection (AHD) ALPHA** pada aplikasi desktop **HILALONE**.

> **Pemisahan Versi:** Identitas model AHD dipisahkan secara eksplisit dari versi aplikasi HILALONE (`hilalone.__version__`). Pembaruan bobot model tidak mengubah nomor versi rilis aplikasi secara otomatis.

---

## 1. Ringkasan Identitas Model

| Atribut | Nilai |
|---|---|
| **Nama Model Aktif** | YOLO11n Hilal Experiment 3 |
| **ID Eksperimen Aktif** | `hilal_yolo11n_exp3` |
| **Model Sebelumnya (Rollback Utama)** | YOLO11n Hilal Experiment 2 (`hilal_yolo11n_exp2`) |
| **Model Arsip (Legacy Rollback)** | YOLO11n Hilal Experiment 1 (`hilal_yolo11n_exp1`) |
| **Arsitektur & Framework** | YOLO11n — Ultralytics (`DetectionModel`, task: `detect`) |
| **Kelas Deteksi** | `{0: 'hilal'}` (1 kelas) |
| **Status Fitur** | ALPHA / Experimental |
| **Tanggal Pembaruan** | 3 Desember 2026 |

---

## 2. Lokasi Berkas Model & Verifikasi Checksum (SHA-256)

| Peran | Lokasi Relatif | Ukuran (bytes) | SHA-256 |
|---|---|---:|---|
| **Model Aktif (Eksperimen 3)** | `04_RESULTS/hilal_yolo11n_exp3/weights/best.pt` | `5.538.138` | `acfc0ed810cf607b98edc288d72597175dfd274b25c086804389d5204d661aad` |
| **Metadata Model (Eksperimen 3)** | `04_RESULTS/hilal_yolo11n_exp3/model_metadata.json` | — | Dibaca otomatis oleh aplikasi |
| **Rollback Utama (Eksperimen 2)** | `04_RESULTS/hilal_yolo11n_exp2/weights/best.pt` | `5.532.890` | `7e88d96e2ea804fa3ffc6813a4f1b48de5d588941c34adc20dd65a4c2a49758b` |
| **Arsip Rollback (Eksperimen 1)** | `04_RESULTS/hilal_yolo11n_exp1/weights/best.pt` | `5.508.506` | `3470d7ade9ac1337e751eadb1fe9547d46dd810b59c705aba6d596d6bdad2ce3` |

Ketentuan penyimpanan:
* Setiap eksperimen disimpan pada direktori terpisah (`hilal_yolo11n_exp1`, `hilal_yolo11n_exp2`, `hilal_yolo11n_exp3`).
* Bobot Eksperimen 2 dan Eksperimen 1 tetap dipertahankan utuh untuk keperluan *rollback* dan perbandingan, tidak pernah ditimpa atau dihapus.

---

## 3. Metrik Validasi (Exp 1 → Exp 2 → Exp 3)

Metrik Eksperimen 3 diambil langsung dari `train_metrics` di dalam checkpoint `04_RESULTS/hilal_yolo11n_exp3/weights/best.pt`:

| Metrik | Eksperimen 1 | Eksperimen 2 | Eksperimen 3 | Perubahan (Exp 3 vs Exp 2) |
|---|---:|---:|---:|---:|
| Precision | 0.624 | 0.891 | **0.923** (`0.92268`) | **+3.2 pp** |
| Recall | 0.758 | 0.817 | **0.867** (`0.86667`) | **+5.0 pp** |
| mAP50 | 0.739 | 0.851 | **0.914** (`0.91448`) | **+6.3 pp** |
| mAP50-95 | 0.371 | 0.413 | **0.564** (`0.56370`) | **+15.1 pp** |
| F1-score | 0.69 | 0.84 | **0.894** | **+0.054** |

---

## 4. Konfigurasi Inferensi & Mode Pemindaian

Konfigurasi default AHD Eksperimen 3 didefinisikan terpusat di `04_RESULTS/hilal_yolo11n_exp3/model_metadata.json` dan `src/hilalone/ahd/models.py`:

```python
imgsz = 768
conf = 0.294
iou = 0.45
preprocessing_mode = "area_letterbox"
scan_mode = "standard"
```

### Mengubah Konfigurasi Tanpa Mengedit Kode Sumber
1. Melalui `04_RESULTS/hilal_yolo11n_exp3/model_metadata.json` pada bagian `inference_config`.
2. Melalui *environment variable* sebelum menjalankan aplikasi:
   * `HILALONE_AHD_MODEL_PATH`: Path checkpoint model aktif.
   * `HILALONE_AHD_IMGSZ`: Ukuran masukan inferensi (default `768`).
   * `HILALONE_AHD_CONF`: Ambang *confidence* `(0.0, 1.0]` (default `0.294`).
   * `HILALONE_AHD_IOU`: Ambang NMS IoU `(0.0, 1.0]` (default `0.45`).
   * `HILALONE_AHD_PREPROCESSING_MODE`: `area_letterbox` (default) atau `direct_linear`.
   * `HILALONE_AHD_SCAN_MODE`: `standard` (1 pass cepat), `deep` (Multi-View TTA adaptif 4 tahap), atau `deep_full` (16 kombinasi).

---

## 5. Isolasi Cache & Keamanan Data Ilmiah

* `AhdCacheKey` dan `AhdDiagnosticCacheKey` menyertakan **`model_fingerprint`** (path + ukuran + mtime), sehingga entri cache Eksperimen 2 tidak pernah tercampur dengan Eksperimen 3 dan terinvalidasi otomatis saat model berganti.
* Overlay bounding box bersifat non-destruktif; citra ilmiah linear, enhanced, FITS, TIFF, RAW/Bayer, maupun berkas asli di disk tidak pernah diubah.

---

## 6. Prosedur Rollback ke Eksperimen 2 (atau Eksperimen 1)

Rollback hanya mengganti model aktif dan **tidak menghapus** berkas bobot maupun metadata Eksperimen 3.

### Opsi A — Rollback Instan via Environment Variable
```powershell
$env:HILALONE_AHD_MODEL_PATH = "04_RESULTS/hilal_yolo11n_exp2/weights/best.pt"
.\.venv\Scripts\python.exe -m hilalone.main
```

### Opsi B — Rollback Terprogram via `AhdDetector`
```python
from hilalone.ahd.detector import get_shared_ahd_detector

detector = get_shared_ahd_detector()
detector.rollback_to_experiment_2()  # atau detector.rollback_to_experiment_1()
```
