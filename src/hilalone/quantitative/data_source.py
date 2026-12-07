"""Manajemen sumber citra, ekstraksi kanal analisis, dan klasifikasi integritas data (Class A/B/C/D).

Menjamin seluruh perhitungan Quantitative Hilal Analysis menggunakan salinan kerja
atau masked view dari array sumber tanpa pernah memodifikasi *scientific master*
atau berkas asli di disk.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any

import numpy as np


class SourceLayerKind(str, Enum):
    """Jenis layer sumber citra yang tersedia di HILALONE."""

    LINEAR_SCIENTIFIC = "LINEAR_SCIENTIFIC"
    CALIBRATED_SCIENTIFIC = "CALIBRATED_SCIENTIFIC"
    STACKED_SCIENTIFIC = "STACKED_SCIENTIFIC"
    ORIGINAL_SCIENTIFIC = "ORIGINAL_SCIENTIFIC"
    ENHANCED_PROCESSED = "ENHANCED_PROCESSED"
    FINAL_DISPLAY = "FINAL_DISPLAY"


class SourceDomain(str, Enum):
    """Indikator domain radiometrik/tampilan citra sumber (Bagian E8)."""

    SCIENTIFIC_LINEAR = "SCIENTIFIC / LINEAR"
    SCIENTIFIC_RAW = "SCIENTIFIC / RAW"
    PROCESSED = "PROCESSED"
    DISPLAY_DOMAIN = "DISPLAY DOMAIN"


class DataQualityClass(str, Enum):
    """Klasifikasi sumber data ilmiah (Bagian D)."""

    CLASS_A = "CLASS A — CALIBRATED SCIENTIFIC DATA"
    CLASS_B = "CLASS B — LINEAR/SCIENTIFIC DATA"
    CLASS_C = "CLASS C — DISPLAY-PROCESSED DATA"
    CLASS_D = "CLASS D — COMPRESSED DISPLAY IMAGE"


class AnalysisChannel(str, Enum):
    """Kanal analisis yang dipilih pengguna."""

    MONO = "MONO"
    RED = "RED"
    GREEN = "GREEN"
    BLUE = "BLUE"
    LUMINANCE = "LUMINANCE"


@dataclass(frozen=True)
class DetectorCalibrationParams:
    """Parameter kalibrasi detektor opsional (HANYA diisi bila tersedia secara eksplisit)."""

    gain_e_per_adu: float | None = None
    read_noise_e: float | None = None
    dark_current_e_per_s: float | None = None
    exposure_time_s: float | None = None
    saturation_level: float | None = None
    data_unit: str | None = None
    variance_map: np.ndarray | None = None


@dataclass(frozen=True)
class QuantitativeSourceSnapshot:
    """Snapshot read-only array citra sumber beserta klasifikasi ilmiah & metadata."""

    data: np.ndarray  # Array 2D (H, W) atau 3D (H, W, 3|4), tidak pernah dimodifikasi
    source_layer: SourceLayerKind
    source_domain: SourceDomain
    data_class: DataQualityClass
    filename: str
    source_path: str | None
    source_format: str
    bit_depth: int | None
    dtype_str: str
    channels: int
    width: int
    height: int
    revision_id: str = "ORIGINAL"
    revision_counter: int = 0
    is_linear: bool = False
    is_display_processed: bool = False
    calibration: DetectorCalibrationParams = field(default_factory=DetectorCalibrationParams)
    warnings: tuple[str, ...] = ()
    metadata_notes: tuple[str, ...] = ()

    @property
    def source_identity(self) -> str:
        """Identitas ringkas deterministik untuk cache kuantitatif."""
        path_tok = (self.source_path or self.filename).lower()
        return (
            f"{path_tok}|{self.source_layer.value}|{self.revision_id}#{self.revision_counter}|"
            f"{self.width}x{self.height}|{self.dtype_str}"
        )

    @property
    def is_color(self) -> bool:
        return self.data.ndim == 3 and self.data.shape[2] >= 3

    def available_channels(self) -> tuple[AnalysisChannel, ...]:
        if self.is_color:
            return (
                AnalysisChannel.LUMINANCE,
                AnalysisChannel.RED,
                AnalysisChannel.GREEN,
                AnalysisChannel.BLUE,
            )
        return (AnalysisChannel.MONO,)


_COMPRESSED_DISPLAY_FORMATS = frozenset({"PNG", "JPEG", "JPG", "BMP", "WEBP", "VIDEO", "AVI", "MP4", "MOV"})
_SCIENTIFIC_FORMATS = frozenset({"FITS", "FIT", "FTS", "TIFF", "TIF", "RAW", "DNG", "CR2", "CR3", "NEF", "ARW", "SER"})


def _extract_fits_detector_params(image_info: Any | None) -> DetectorCalibrationParams:
    """Membaca parameter kalibrasi/unit yang benar-benar ada di header FITS/RAW tanpa mengarang nilai."""
    if image_info is None:
        return DetectorCalibrationParams()

    gain: float | None = None
    read_noise: float | None = None
    dark_cur: float | None = None
    exptime: float | None = None
    sat_level: float | None = None
    data_unit: str | None = None

    fh = getattr(image_info, "fits_header", None)
    if fh is not None:
        bunit = getattr(fh, "bunit", None)
        if isinstance(bunit, str) and bunit.strip() and bunit.strip().lower() != "tidak tersedia":
            data_unit = bunit.strip()
        raw_exp = getattr(fh, "exptime", None)
        if isinstance(raw_exp, (int, float)) and raw_exp > 0:
            exptime = float(raw_exp)
        raw_cards = getattr(fh, "raw_cards", None) or ()
        for card in raw_cards:
            key = str(getattr(card, "keyword", "") or "").strip().upper()
            val = getattr(card, "value", None)
            if not isinstance(val, (int, float)):
                continue
            fval = float(val)
            if key in ("GAIN", "EGAIN") and fval > 0 and gain is None:
                gain = fval
            elif key in ("RDNOISE", "READNOIS", "READNOISE") and fval >= 0 and read_noise is None:
                read_noise = fval
            elif key in ("DARKCURR", "DARKCUR") and fval >= 0 and dark_cur is None:
                dark_cur = fval
            elif key in ("SATURATE", "DATAMAX") and fval > 0 and sat_level is None:
                sat_level = fval

    rm = getattr(image_info, "raw_metadata", None)
    if rm is not None:
        wl = getattr(rm, "white_level", None)
        if isinstance(wl, (int, float)) and wl > 0 and sat_level is None:
            sat_level = float(wl)
        if data_unit is None:
            data_unit = "ADU (RAW)"

    return DetectorCalibrationParams(
        gain_e_per_adu=gain,
        read_noise_e=read_noise,
        dark_current_e_per_s=dark_cur,
        exposure_time_s=exptime,
        saturation_level=sat_level,
        data_unit=data_unit,
    )


def build_source_snapshot(
    data: np.ndarray,
    *,
    source_layer: SourceLayerKind = SourceLayerKind.ORIGINAL_SCIENTIFIC,
    filename: str = "citra_aktif",
    source_path: str | None = None,
    source_format: str = "UNKNOWN",
    bit_depth: int | None = None,
    revision_id: str | None = None,
    revision_counter: int = 0,
    image_info: Any | None = None,
    calibration: DetectorCalibrationParams | None = None,
    is_calibrated_flat: bool = False,
) -> QuantitativeSourceSnapshot:
    """Membangun snapshot read-only terklasifikasi (Class A/B/C/D) tanpa mengubah array input."""
    arr = np.asarray(data)
    if arr.ndim not in (2, 3) or arr.shape[0] <= 0 or arr.shape[1] <= 0:
        raise ValueError(f"Dimensi array citra tidak valid untuk analisis kuantitatif: {arr.shape}")

    # Buat read-only view (tidak menyalin full-res kecuali diperlukan saat ekstraksi kanal)
    h, w = int(arr.shape[0]), int(arr.shape[1])
    ch = int(arr.shape[2]) if arr.ndim == 3 else 1
    fmt_up = str(source_format or "UNKNOWN").strip().upper()
    dtype_str = str(arr.dtype)
    if bit_depth is None:
        if arr.dtype == np.uint8:
            bit_depth = 8
        elif arr.dtype == np.uint16:
            bit_depth = 16
        elif arr.dtype == np.float32:
            bit_depth = 32
        elif arr.dtype == np.float64:
            bit_depth = 64

    eff_calib = calibration if calibration is not None else _extract_fits_detector_params(image_info)
    warnings: list[str] = []
    notes: list[str] = []

    has_full_calib = (
        eff_calib.variance_map is not None
        or (eff_calib.gain_e_per_adu is not None and eff_calib.read_noise_e is not None)
    )
    is_compressed = any(tok in fmt_up for tok in _COMPRESSED_DISPLAY_FORMATS)
    is_sci_fmt = any(tok in fmt_up for tok in _SCIENTIFIC_FORMATS)

    if source_layer == SourceLayerKind.FINAL_DISPLAY:
        domain = SourceDomain.DISPLAY_DOMAIN
        d_class = DataQualityClass.CLASS_C
        is_linear = False
        is_disp_proc = True
        warnings.append(
            "Measurement is performed in display domain. Photometric values may not represent original astronomical intensity."
        )
    elif source_layer == SourceLayerKind.ENHANCED_PROCESSED:
        domain = SourceDomain.PROCESSED
        d_class = DataQualityClass.CLASS_C
        is_linear = False
        is_disp_proc = True
        warnings.append(
            "Citra sumber telah mengalami enhancement nonlinear (CLAHE); nilai fotometrik bersifat indeks domain pemrosesan."
        )
    elif is_compressed and source_layer == SourceLayerKind.ORIGINAL_SCIENTIFIC:
        domain = SourceDomain.DISPLAY_DOMAIN
        d_class = DataQualityClass.CLASS_D
        is_linear = False
        is_disp_proc = True
        warnings.append(
            "Sumber citra berupa format tampilan terkompresi tanpa kalibrasi radiometrik; hasil ditampilkan sebagai pengukuran citra relatif."
        )
    elif source_layer in (
        SourceLayerKind.LINEAR_SCIENTIFIC,
        SourceLayerKind.CALIBRATED_SCIENTIFIC,
        SourceLayerKind.STACKED_SCIENTIFIC,
    ):
        domain = SourceDomain.SCIENTIFIC_LINEAR
        is_linear = not is_compressed
        is_disp_proc = is_compressed
        if is_compressed:
            d_class = DataQualityClass.CLASS_D
            warnings.append(
                "Layer turunan berasal dari berkas tampilan terkompresi; klaim fotometri fisik dibatasi pada pengukuran relatif."
            )
        elif has_full_calib or (is_calibrated_flat and eff_calib.data_unit is not None):
            d_class = DataQualityClass.CLASS_A
            notes.append("Data ilmiah linear dengan metadata kalibrasi/unit terdeteksi.")
        else:
            d_class = DataQualityClass.CLASS_B
            notes.append("Data ilmiah linear tanpa parameter gain/read-noise atau variance map lengkap.")
    else:
        # ORIGINAL_SCIENTIFIC pada FITS / TIFF / RAW / SER
        if "RAW" in fmt_up or (image_info is not None and getattr(image_info, "raw_metadata", None) is not None):
            domain = SourceDomain.SCIENTIFIC_RAW
        elif is_sci_fmt:
            domain = SourceDomain.SCIENTIFIC_LINEAR
        else:
            domain = SourceDomain.DISPLAY_DOMAIN
        is_linear = is_sci_fmt
        is_disp_proc = not is_sci_fmt
        if is_sci_fmt and has_full_calib:
            d_class = DataQualityClass.CLASS_A
        elif is_sci_fmt:
            d_class = DataQualityClass.CLASS_B
            notes.append(
                "Berkas ilmiah dibuka tanpa seluruh parameter noise/kalibrasi instrumen; verifikasi linearitas sebelum klaim fotometri fisik."
            )
        else:
            d_class = DataQualityClass.CLASS_D
            warnings.append(
                "Format sumber tidak memiliki verifikasi kalibrasi linear; hasil diperlakukan sebagai pengukuran relatif."
            )

    return QuantitativeSourceSnapshot(
        data=arr,
        source_layer=source_layer,
        source_domain=domain,
        data_class=d_class,
        filename=str(filename),
        source_path=source_path,
        source_format=fmt_up,
        bit_depth=bit_depth,
        dtype_str=dtype_str,
        channels=ch,
        width=w,
        height=h,
        revision_id=revision_id or source_layer.value,
        revision_counter=int(revision_counter),
        is_linear=is_linear,
        is_display_processed=is_disp_proc,
        calibration=eff_calib,
        warnings=tuple(warnings),
        metadata_notes=tuple(notes),
    )


def extract_analysis_plane(
    snapshot: QuantitativeSourceSnapshot,
    channel: AnalysisChannel,
    *,
    crop_bbox: tuple[int, int, int, int] | None = None,
) -> tuple[np.ndarray, str, tuple[str, ...]]:
    """Mengekstrak bidang 2D ``float64`` presisi tinggi pada kanal terpilih (opsional ROI bounding crop).

    TIDAK mengubah array sumber, TIDAK melakukan stretching/normalisasi otomatis.
    """
    arr = snapshot.data
    if crop_bbox is not None:
        x0, y0, x1, y1 = crop_bbox
        x0 = max(0, min(snapshot.width, int(x0)))
        x1 = max(x0, min(snapshot.width, int(x1)))
        y0 = max(0, min(snapshot.height, int(y0)))
        y1 = max(y0, min(snapshot.height, int(y1)))
        sub = arr[y0:y1, x0:x1]
    else:
        sub = arr

    warnings: list[str] = []
    if sub.ndim == 2:
        plane = np.asarray(sub, dtype=np.float64)
        return plane, "MONO (kanal tunggal asli)", tuple(warnings)

    # Array 3D HILALONE berurutan RGB / RGBA
    if channel == AnalysisChannel.RED:
        plane = np.asarray(sub[:, :, 0], dtype=np.float64)
        desc = "RED (kanal R indeks 0)"
    elif channel == AnalysisChannel.GREEN:
        plane = np.asarray(sub[:, :, 1], dtype=np.float64)
        desc = "GREEN (kanal G indeks 1)"
    elif channel == AnalysisChannel.BLUE:
        plane = np.asarray(sub[:, :, 2], dtype=np.float64)
        desc = "BLUE (kanal B indeks 2)"
    else:
        # LUMINANCE Rec. 709: 0.2126 R + 0.7152 G + 0.0722 B
        r = np.asarray(sub[:, :, 0], dtype=np.float64)
        g = np.asarray(sub[:, :, 1], dtype=np.float64)
        b = np.asarray(sub[:, :, 2], dtype=np.float64)
        plane = 0.2126 * r + 0.7152 * g + 0.0722 * b
        if snapshot.is_display_processed or not snapshot.is_linear:
            desc = "LUMINANCE Rec.709 (0.2126R + 0.7152G + 0.0722B — domain tampilan/sRGB)"
            warnings.append(
                "Luminance dihitung pada ruang warna RGB domain tampilan (nonlinier/sRGB), bukan fluks linear instrumen."
            )
        else:
            desc = "LUMINANCE Rec.709 (0.2126R + 0.7152G + 0.0722B — kanal RGB linear)"
    return plane, desc, tuple(warnings)
