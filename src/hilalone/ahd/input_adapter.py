"""Input Format Adapter untuk fitur AHD ALPHA HILALONE.

Bertanggung jawab menyiapkan citra masukan 3-kanal BGR ``uint8`` yang kompatibel
dengan model YOLO11n Ultralytics langsung dari array aktif di memori HILALONE
(FITS, TIFF, RAW, PNG/JPEG/BMP, Video, SER, maupun hasil pipeline/kurva)
TANPA mengubah array sumber, tanpa merusak hasil Linear/Enhanced, dan tanpa
menggunakan tangkapan layar GUI.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from hilalone.ahd.models import (
    AHD_COLOR_LUMINANCE,
    AHD_COLOR_ORIGINAL,
    AHD_DEFAULT_PREPROCESSING_MODE,
    AHD_PREPROC_AREA_LETTERBOX,
    AHD_PREPROC_DIRECT_LINEAR,
)
from hilalone.ahd.tta_fusion import inverse_transform_box_corners
from hilalone.input_manager.preview_builder import scale_to_uint8_for_preview


_BAYER_2X2_PATTERNS = {
    "RGGB",
    "BGGR",
    "GRBG",
    "GBRG",
    "BAYER_RGGB",
    "BAYER_BGGR",
    "BAYER_GRBG",
    "BAYER_GBRG",
}


class AhdInputConversionError(ValueError):
    """Galat konversi input citra aktif menuju representasi masukan model AHD."""


@dataclass(frozen=True)
class AhdPreparedInput:
    """Array siap-inferensi dalam urutan OpenCV BGR ``uint8`` (writeable=False) beserta metadata geometri & audit."""

    bgr_u8: np.ndarray
    width: int  # Lebar citra sumber asli (sebelum rotasi & letterbox)
    height: int  # Tinggi citra sumber asli (sebelum rotasi & letterbox)
    source_dtype: str
    source_channels: int
    strategy_note: str
    warnings: tuple[str, ...] = ()
    resized_width: int = 0
    resized_height: int = 0
    target_width: int = 0
    target_height: int = 0
    scale_ratio: float = 1.0
    eff_scale_x: float = 1.0
    eff_scale_y: float = 1.0
    pad_left: int = 0
    pad_top: int = 0
    pad_right: int = 0
    pad_bottom: int = 0
    interpolation_method: str = "NONE"
    preprocessing_mode: str = AHD_DEFAULT_PREPROCESSING_MODE
    color_variant: str = AHD_COLOR_ORIGINAL
    orientation_deg: int = 0
    rotated_width: int = 0
    rotated_height: int = 0
    source_shape: tuple[int, ...] = ()
    source_min: float | None = None
    source_max: float | None = None
    channel_means: tuple[float, ...] = ()
    channel_order: str = "BGR"
    array_is_contiguous: bool = True
    has_alpha: bool = False

    def map_box_to_original_detailed(
        self,
        x1: float,
        y1: float,
        x2: float,
        y2: float,
    ) -> tuple[tuple[float, float, float, float], tuple[float, float, float, float], bool]:
        """Memetakan kotak dari ruang letterbox + rotasi kembali ke sumber asli beserta audit clipping."""
        sx = self.eff_scale_x if self.eff_scale_x > 0.0 else 1.0
        sy = self.eff_scale_y if self.eff_scale_y > 0.0 else 1.0
        rot_w = float(self.rotated_width if self.rotated_width > 0 else self.width)
        rot_h = float(self.rotated_height if self.rotated_height > 0 else self.height)

        raw_rx1 = (float(x1) - float(self.pad_left)) / sx
        raw_ry1 = (float(y1) - float(self.pad_top)) / sy
        raw_rx2 = (float(x2) - float(self.pad_left)) / sx
        raw_ry2 = (float(y2) - float(self.pad_top)) / sy

        clipped_rot = (
            raw_rx1 < 0.0 or raw_ry1 < 0.0 or raw_rx2 > rot_w or raw_ry2 > rot_h
        )
        rx1 = max(0.0, min(rot_w, raw_rx1))
        ry1 = max(0.0, min(rot_h, raw_ry1))
        rx2 = max(0.0, min(rot_w, raw_rx2))
        ry2 = max(0.0, min(rot_h, raw_ry2))

        fx1, fy1, fx2, fy2 = inverse_transform_box_corners(
            rx1,
            ry1,
            rx2,
            ry2,
            orientation_deg=self.orientation_deg,
            orig_w=self.width,
            orig_h=self.height,
        )
        return (fx1, fy1, fx2, fy2), (rx1, ry1, rx2, ry2), clipped_rot

    def map_box_to_original(
        self,
        x1: float,
        y1: float,
        x2: float,
        y2: float,
    ) -> tuple[float, float, float, float]:
        """Memetakan kotak dari ruang input model (letterbox + rotasi) kembali ke dimensi citra sumber asli."""
        final_xyxy, _rot_xyxy, _clipped = self.map_box_to_original_detailed(x1, y1, x2, y2)
        return final_xyxy


def _scale_non_uint8_array(arr: np.ndarray) -> tuple[np.ndarray, str, tuple[str, ...]]:
    """Mengonversi array numerik non-uint8 ke rentang 0..255 secara deterministik dan terdokumentasi."""
    dtype = arr.dtype
    warnings: list[str] = []

    if dtype == np.uint8:
        return np.ascontiguousarray(arr.copy()), "uint8 direct copy (tanpa scaling ulang)", ()

    if dtype in (np.uint16, np.uint32, np.uint64):
        shift = 8 if dtype == np.uint16 else (24 if dtype == np.uint32 else 56)
        u8 = scale_to_uint8_for_preview(arr)
        return (
            u8,
            f"{dtype.name} linear bit-shift (>> {shift}, tanpa pemotongan histogram)",
            tuple(warnings),
        )

    if np.issubdtype(dtype, np.signedinteger) or np.issubdtype(dtype, np.floating):
        work = np.asarray(arr, dtype=np.float32)
        finite_mask = np.isfinite(work)
        if not np.any(finite_mask):
            raise AhdInputConversionError(
                "Data citra seluruhnya bernilai NaN/Infinite sehingga tidak valid untuk deteksi AHD."
            )
        if not np.all(finite_mask):
            warnings.append("Sebagian piksel NaN/Inf dipetakan menjadi 0 pada salinan masukan AHD.")

        valid = work[finite_mask]
        vmin = float(np.min(valid))
        vmax = float(np.max(valid))
        if np.issubdtype(dtype, np.floating) and vmin >= 0.0 and vmax <= 1.0:
            u8 = np.ascontiguousarray(
                np.clip(np.where(finite_mask, work, 0.0) * 255.0, 0.0, 255.0).astype(np.uint8)
            )
            note = f"{dtype.name} ternormalisasi [0, 1] -> [0, 255] skala linear"
        elif vmax > vmin:
            inv_span = np.float32(255.0 / (vmax - vmin))
            scaled = np.clip((np.where(finite_mask, work, vmin) - np.float32(vmin)) * inv_span, 0.0, 255.0)
            u8 = np.ascontiguousarray(scaled.astype(np.uint8))
            note = f"{dtype.name} pemetaan linear min-max [{vmin:.4g}, {vmax:.4g}] -> [0, 255]"
        else:
            u8 = np.zeros(arr.shape, dtype=np.uint8)
            note = f"{dtype.name} citra datar (min == max == {vmin:.4g})"
        return u8, note, tuple(warnings)

    raise AhdInputConversionError(
        f"Tipe data piksel '{dtype}' belum didukung oleh adapter masukan AHD."
    )


def _demosaic_bayer_if_needed(
    raw_2d: np.ndarray,
    cfa_pattern_str: str | None,
) -> tuple[np.ndarray, str]:
    """Mendemosaik array mosaik Bayer 2x2 pada salinan kerja untuk masukan model."""
    pat = str(cfa_pattern_str or "").strip().upper()
    if pat.startswith("BAYER_"):
        pat_short = pat.replace("BAYER_", "", 1)
    else:
        pat_short = pat

    if pat not in _BAYER_2X2_PATTERNS and pat_short not in {"RGGB", "BGGR", "GRBG", "GBRG"}:
        raise AhdInputConversionError(
            f"Format mosaik sensor '{cfa_pattern_str or 'Tidak dikenal'}' belum memiliki "
            "representasi RGB demosaiced yang valid untuk inferensi AHD."
        )

    from hilalone.input_manager.adapters.ser_reader import _demosaic_bayer_2x2_bilinear

    rgb_work = _demosaic_bayer_2x2_bilinear(np.asarray(raw_2d), pat_short)
    return rgb_work, f"CFA Bayer ({pat_short}) demosaiced bilinear pada salinan kerja"


def prepare_ahd_bgr_input(
    data: np.ndarray | None,
    *,
    demosaiced_rgb: np.ndarray | None = None,
    is_cfa_mosaic: bool = False,
    cfa_pattern_str: str | None = None,
    prefer_demosaiced: bool = True,
    target_imgsz: int | None = None,
    preprocessing_mode: str = AHD_DEFAULT_PREPROCESSING_MODE,
    color_variant: str = AHD_COLOR_ORIGINAL,
    orientation_deg: int = 0,
    letterbox_color: tuple[int, int, int] = (114, 114, 114),
) -> AhdPreparedInput:
    """Mengonversi array citra aktif HILALONE ke OpenCV BGR ``uint8`` ``(H, W, 3)`` tanpa mengubah sumber.

    Catatan kesesuaian training:
      * Model YOLO11n Eksperimen 2 dilatih dengan ``imgsz=768`` pada gambar 3-kanal standar Ultralytics.
      * API ``ultralytics`` untuk masukan ``np.ndarray`` mengharapkan urutan kanal **BGR** ``uint8``
        berdimensi ``(H, W, 3)`` agar letterbox dan konversi internal BGR->RGB berjalan konsisten.
    """
    import cv2

    work_arr: np.ndarray | None = None
    pre_note = ""
    warnings: list[str] = []

    if is_cfa_mosaic and prefer_demosaiced and demosaiced_rgb is not None:
        if demosaiced_rgb.ndim == 3 and demosaiced_rgb.shape[2] >= 3 and demosaiced_rgb.size > 0:
            work_arr = demosaiced_rgb[:, :, :3]
            pre_note = "CFA Pre-demosaiced RGB (sensor mosaik utuh) -> "

    if work_arr is None:
        if data is None or not isinstance(data, np.ndarray) or data.size == 0:
            raise AhdInputConversionError("Tidak ada array data citra aktif yang valid untuk dianalisis AHD.")
        if data.ndim == 2 and is_cfa_mosaic:
            work_arr, dem_note = _demosaic_bayer_if_needed(data, cfa_pattern_str)
            pre_note = f"{dem_note} -> "
        else:
            work_arr = data

    if work_arr.ndim not in (2, 3) or work_arr.shape[0] <= 0 or work_arr.shape[1] <= 0:
        raise AhdInputConversionError(
            f"Dimensi citra {getattr(work_arr, 'shape', None)} tidak didukung oleh model AHD (harus 2D atau 3D)."
        )

    source_shape = tuple(int(d) for d in work_arr.shape)
    source_dtype = str(work_arr.dtype)
    try:
        finite_vals = work_arr[np.isfinite(work_arr)] if np.issubdtype(work_arr.dtype, np.floating) else work_arr
        src_min = float(np.min(finite_vals)) if finite_vals.size > 0 else None
        src_max = float(np.max(finite_vals)) if finite_vals.size > 0 else None
    except Exception:
        src_min, src_max = None, None

    if work_arr.ndim == 2:
        source_channels = 1
    else:
        source_channels = int(work_arr.shape[2])
        if source_channels not in (1, 3, 4):
            raise AhdInputConversionError(
                f"Jumlah kanal citra ({source_channels}) tidak kompatibel dengan model deteksi 3-kanal."
            )

    u8_arr, scale_note, scale_warns = _scale_non_uint8_array(work_arr)
    warnings.extend(scale_warns)

    if u8_arr.ndim == 2:
        bgr_u8 = cv2.cvtColor(u8_arr, cv2.COLOR_GRAY2BGR)
        ch_note = "Mono (H, W) -> 3-ch BGR"
    elif u8_arr.shape[2] == 1:
        bgr_u8 = cv2.cvtColor(u8_arr[:, :, 0], cv2.COLOR_GRAY2BGR)
        ch_note = "Mono (H, W, 1) -> 3-ch BGR"
    elif u8_arr.shape[2] == 3:
        bgr_u8 = cv2.cvtColor(u8_arr, cv2.COLOR_RGB2BGR)
        ch_note = "RGB -> BGR"
    else:
        bgr_u8 = cv2.cvtColor(u8_arr, cv2.COLOR_RGBA2BGR)
        ch_note = "RGBA -> BGR (kanal alpha diabaikan untuk inferensi)"

    orig_h, orig_w = int(bgr_u8.shape[0]), int(bgr_u8.shape[1])

    # Jalur Color Variant (hanya pada salinan kerja AHD, tanpa mengubah bentuk/normalisasi otomatis)
    eff_color = color_variant if color_variant in (AHD_COLOR_ORIGINAL, AHD_COLOR_LUMINANCE) else AHD_COLOR_ORIGINAL
    if eff_color == AHD_COLOR_LUMINANCE:
        gray_u8 = cv2.cvtColor(bgr_u8, cv2.COLOR_BGR2GRAY)
        bgr_u8 = cv2.cvtColor(gray_u8, cv2.COLOR_GRAY2BGR)
        ch_note = f"{ch_note}; Luminance/Grayscale 3-ch"

    # Jalur Orientation Variant (rotasi lossless penuh tanpa cropping)
    eff_orient = int(orientation_deg) % 360
    if eff_orient not in (0, 90, 180, 270):
        eff_orient = 0
    if eff_orient == 90:
        bgr_u8 = cv2.rotate(bgr_u8, cv2.ROTATE_90_CLOCKWISE)
    elif eff_orient == 180:
        bgr_u8 = cv2.rotate(bgr_u8, cv2.ROTATE_180)
    elif eff_orient == 270:
        bgr_u8 = cv2.rotate(bgr_u8, cv2.ROTATE_90_COUNTERCLOCKWISE)

    rot_h, rot_w = int(bgr_u8.shape[0]), int(bgr_u8.shape[1])
    ch_means = tuple(round(float(v), 2) for v in bgr_u8.mean(axis=(0, 1)))

    resized_w, resized_h = rot_w, rot_h
    target_w, target_h = rot_w, rot_h
    scale_ratio = 1.0
    eff_scale_x = 1.0
    eff_scale_y = 1.0
    pad_left = pad_top = pad_right = pad_bottom = 0
    interp_name = "ULTRALYTICS_INTER_LINEAR"
    eff_mode = (
        preprocessing_mode
        if preprocessing_mode in (AHD_PREPROC_AREA_LETTERBOX, AHD_PREPROC_DIRECT_LINEAR)
        else AHD_DEFAULT_PREPROCESSING_MODE
    )
    resize_note = "direct_linear (letterbox internal Ultralytics)"

    if eff_mode == AHD_PREPROC_AREA_LETTERBOX and target_imgsz is not None and int(target_imgsz) > 0:
        tgt = int(target_imgsz)
        scale_ratio = min(float(tgt) / float(rot_w), float(tgt) / float(rot_h))
        resized_w = max(1, int(round(rot_w * scale_ratio)))
        resized_h = max(1, int(round(rot_h * scale_ratio)))
        eff_scale_x = float(resized_w) / float(rot_w)
        eff_scale_y = float(resized_h) / float(rot_h)

        # Gunakan INTER_AREA hanya ketika memang terjadi downscaling
        if resized_w < rot_w or resized_h < rot_h:
            resized_bgr = cv2.resize(bgr_u8, (resized_w, resized_h), interpolation=cv2.INTER_AREA)
            interp_name = "INTER_AREA"
        elif resized_w > rot_w or resized_h > rot_h:
            resized_bgr = cv2.resize(bgr_u8, (resized_w, resized_h), interpolation=cv2.INTER_LINEAR)
            interp_name = "INTER_LINEAR"
        else:
            resized_bgr = bgr_u8
            interp_name = "NONE"

        # Minimal stride-32 letterbox (selaras dengan Ultralytics auto=True agar tanpa double resize)
        stride = 32
        target_w_pad = int(((resized_w + stride - 1) // stride) * stride)
        target_h_pad = int(((resized_h + stride - 1) // stride) * stride)
        dw = float(target_w_pad - resized_w) / 2.0
        dh = float(target_h_pad - resized_h) / 2.0
        pad_left = int(round(dw - 0.1))
        pad_right = int(target_w_pad - resized_w - pad_left)
        pad_top = int(round(dh - 0.1))
        pad_bottom = int(target_h_pad - resized_h - pad_top)

        if pad_left > 0 or pad_right > 0 or pad_top > 0 or pad_bottom > 0:
            bgr_u8 = cv2.copyMakeBorder(
                resized_bgr,
                pad_top,
                pad_bottom,
                pad_left,
                pad_right,
                cv2.BORDER_CONSTANT,
                value=letterbox_color,
            )
        else:
            bgr_u8 = resized_bgr
        target_h, target_w = int(bgr_u8.shape[0]), int(bgr_u8.shape[1])
        resize_note = (
            f"area_letterbox {rot_w}x{rot_h}->{resized_w}x{resized_h}->{target_w}x{target_h} "
            f"({interp_name}, scale={scale_ratio:.4f}, pad=({pad_left},{pad_top},{pad_right},{pad_bottom}))"
        )

    bgr_u8 = np.ascontiguousarray(bgr_u8, dtype=np.uint8)
    bgr_u8.flags.writeable = False

    return AhdPreparedInput(
        bgr_u8=bgr_u8,
        width=orig_w,
        height=orig_h,
        source_dtype=source_dtype,
        source_channels=source_channels,
        strategy_note=f"{pre_note}{scale_note}; {ch_note}; rot={eff_orient}deg; {resize_note}",
        warnings=tuple(warnings),
        resized_width=resized_w,
        resized_height=resized_h,
        target_width=target_w,
        target_height=target_h,
        scale_ratio=scale_ratio,
        eff_scale_x=eff_scale_x,
        eff_scale_y=eff_scale_y,
        pad_left=pad_left,
        pad_top=pad_top,
        pad_right=pad_right,
        pad_bottom=pad_bottom,
        interpolation_method=interp_name,
        preprocessing_mode=eff_mode,
        color_variant=eff_color,
        orientation_deg=eff_orient,
        rotated_width=rot_w,
        rotated_height=rot_h,
        source_shape=source_shape,
        source_min=src_min,
        source_max=src_max,
        channel_means=ch_means,
        channel_order="BGR",
        array_is_contiguous=bool(work_arr.flags["C_CONTIGUOUS"]),
        has_alpha=bool(source_channels == 4),
    )
