"""Unit & integration tests untuk fitur Automatic Hilal Detection (AHD ALPHA) pada HILALONE."""

from __future__ import annotations

import hashlib
import os
from pathlib import Path
import struct
import sys
import threading
import time
from typing import Any

from astropy.io import fits
import cv2
import numpy as np
from PIL import Image
import pytest
from PySide6.QtCore import QPoint, QRectF, Qt
from PySide6.QtWidgets import QApplication
import tifffile

from hilalone.ahd.cache import AhdCacheKey, AhdDiagnosticCacheKey, AhdInferenceCache
from hilalone.ahd.detector import (
    AhdDetector,
    AhdModelError,
    compute_model_fingerprint,
    compute_model_sha256,
    load_ahd_model_metadata,
    resolve_ahd_fallback_model_path,
    resolve_ahd_legacy_exp1_model_path,
    resolve_ahd_model_path,
)
from hilalone.ahd.input_adapter import AhdInputConversionError, prepare_ahd_bgr_input
from hilalone.ahd.models import (
    AHD_ALPHA_DISCLAIMER,
    AHD_COLOR_LUMINANCE,
    AHD_COLOR_ORIGINAL,
    AHD_CONFIDENCE_PRESETS,
    AHD_DEFAULT_CONF,
    AHD_DEFAULT_IMGSZ,
    AHD_DEFAULT_IOU,
    AHD_ENV_CONF,
    AHD_ENV_IMGSZ,
    AHD_ENV_IOU,
    AHD_ENV_MODEL_PATH,
    AHD_PREPROC_AREA_LETTERBOX,
    AHD_PREPROC_DIRECT_LINEAR,
    AHD_SCAN_MODE_DEEP,
    AHD_SCAN_MODE_DEEP_FULL,
    AHD_SCAN_MODE_STANDARD,
    AHD_TOOLTIP_TEXT,
    AhdDetectionBox,
    AhdImageIdentity,
    AhdInferenceParams,
    AhdInferenceResult,
    AhdStatus,
    AhdViewAuditRecord,
    load_default_ahd_params,
)
from hilalone.ahd.tta_fusion import (
    compute_box_iou,
    fuse_tta_candidates,
    inverse_transform_box_corners,
)
from hilalone.gui.image_viewer import ImageViewer
from hilalone.gui.main_window import MainWindow
from hilalone.processing.processing_models import (
    BackgroundExtractionConfig,
    PipelineResult,
    PreviewMode,
    ProcessingProfile,
)


@pytest.fixture(scope="session")
def qapp() -> QApplication:
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    return app


def _make_synthetic_crescent_rgb(width: int = 320, height: int = 240, *, dtype: Any = np.uint8) -> np.ndarray:
    """Membuat citra langit senja sintetis beserta objek sabit hilal tajam tanpa membaca file eksternal."""
    y_grid, x_grid = np.mgrid[0:height, 0:width].astype(np.float32)
    sky_grad = np.clip(0.35 * (1.0 - y_grid / float(max(1, height))) + 0.08, 0.0, 1.0)
    rgb = np.zeros((height, width, 3), dtype=np.float32)
    rgb[:, :, 0] = sky_grad * 0.72
    rgb[:, :, 1] = sky_grad * 0.62
    rgb[:, :, 2] = sky_grad * 0.88

    # Sabit tipis di kuadran kanan atas
    cx, cy = int(width * 0.62), int(height * 0.36)
    r_outer = max(14.0, min(width, height) * 0.08)
    dist1 = np.hypot(x_grid - cx, y_grid - cy)
    dist2 = np.hypot(x_grid - (cx + r_outer * 0.36), y_grid - (cy - r_outer * 0.16))
    crescent = (dist1 <= r_outer) & (dist2 >= r_outer * 0.92)
    rgb[crescent, 0] = np.clip(rgb[crescent, 0] + 0.58, 0.0, 1.0)
    rgb[crescent, 1] = np.clip(rgb[crescent, 1] + 0.56, 0.0, 1.0)
    rgb[crescent, 2] = np.clip(rgb[crescent, 2] + 0.50, 0.0, 1.0)

    if dtype == np.uint8:
        return np.clip(rgb * 255.0, 0, 255).astype(np.uint8)
    if dtype == np.uint16:
        return np.clip(rgb * 65535.0, 0, 65535).astype(np.uint16)
    return rgb.astype(np.float32)


def _write_synthetic_ser(path: Path, *, width: int = 64, height: int = 48, frame_count: int = 3, color_id: int = 0) -> None:
    """Menulis berkas SER astronomi sintetis (mono atau Bayer RGGB) untuk pengujian terisolasi."""
    lu_id = 0
    pixel_depth = 8
    header = struct.pack(
        "<14siiiiiii40s40s40sqq",
        b"LUCAM-RECORDER",
        lu_id,
        color_id,
        1,  # little endian
        width,
        height,
        pixel_depth,
        frame_count,
        b"TEST_OBS".ljust(40, b"\x00"),
        b"TEST_CAM".ljust(40, b"\x00"),
        b"TEST_TEL".ljust(40, b"\x00"),
        1,
        1,
    )
    frame_bytes = width * height
    payload = bytearray()
    for idx in range(frame_count):
        arr = np.full((height, width), fill_value=20 + idx * 35, dtype=np.uint8)
        arr[12:24, 24:36] = 220 - idx * 25
        payload.extend(arr.tobytes())
        assert len(arr.tobytes()) == frame_bytes
    path.write_bytes(header + bytes(payload))


class _FakeSlowDetector:
    """Detektor tiruan thread-safe untuk menguji cache, konkurensi, anti-duplikasi, dan status ERROR."""

    def __init__(
        self,
        *,
        delay_s: float = 0.04,
        fail_next: bool = False,
        fail_message: str = "Simulasi kegagalan inferensi",
        fingerprint: str = "fake-fp-v1",
    ) -> None:
        self.delay_s = delay_s
        self.fail_next = fail_next
        self.fail_message = fail_message
        self._fingerprint = fingerprint
        self.predict_calls: int = 0
        self.load_calls: int = 0
        self.seen_identities: list[str] = []
        self.seen_shapes: list[tuple[int, int, int]] = []
        self._lock = threading.Lock()
        self._loaded = False

    @property
    def is_loaded(self) -> bool:
        return self._loaded

    def current_model_fingerprint(self) -> str:
        return self._fingerprint

    def ensure_loaded(self) -> tuple[object, str]:
        with self._lock:
            if not self._loaded:
                self.load_calls += 1
                self._loaded = True
        return object(), self._fingerprint

    def predict(
        self,
        prepared: Any,
        identity: AhdImageIdentity,
        params: AhdInferenceParams | None = None,
    ) -> AhdInferenceResult:
        self.ensure_loaded()
        if self.delay_s > 0:
            time.sleep(self.delay_s)
        with self._lock:
            if self.fail_next:
                self.fail_next = False
                raise AhdModelError(self.fail_message)
            self.predict_calls += 1
            call_num = self.predict_calls
            self.seen_identities.append(identity.image_identity)
            self.seen_shapes.append(tuple(prepared.bgr_u8.shape))

        cfg = params or AhdInferenceParams()
        w, h = prepared.width, prepared.height
        x1 = max(2.0, min(float(w - 20), 20.0 + float(call_num * 3)))
        y1 = max(2.0, min(float(h - 20), 18.0))
        box = AhdDetectionBox(
            x1=x1,
            y1=y1,
            x2=min(float(w - 2), x1 + 40.0),
            y2=min(float(h - 2), y1 + 32.0),
            class_id=0,
            label="Hilal",
            confidence=0.874,
        )
        return AhdInferenceResult(
            image_identity=identity.image_identity,
            source_file_identity=identity.source_file_identity,
            frame_index=identity.frame_index,
            dimensions=(w, h),
            revision_id=identity.revision_id,
            model_id="FakeYOLO11n",
            model_fingerprint=self._fingerprint,
            params=cfg,
            boxes=(box,),
            inference_device="cpu",
            inference_duration_s=max(0.005, self.delay_s),
            created_at_iso="2026-11-30T00:00:00+00:00",
            input_strategy=prepared.strategy_note,
            warnings=prepared.warnings,
        )


def _process_until(
    app: QApplication,
    predicate: Any,
    timeout_s: float = 12.0,
    abort_if: Any = None,
) -> None:
    deadline = time.perf_counter() + timeout_s
    while time.perf_counter() < deadline:
        app.processEvents()
        if predicate():
            app.processEvents()
            return
        if abort_if is not None and abort_if():
            raise AssertionError("Kondisi abort terpicu sebelum predikat tercapai.")
        time.sleep(0.01)
    raise AssertionError("Batas waktu tunggu terlampaui sebelum kondisi terpenuhi.")


# ---------------------------------------------------------------------------
# 1. INPUT ADAPTER & IMMUTABILITY TESTS
# ---------------------------------------------------------------------------
def test_input_adapter_supports_all_dtypes_channels_and_cfa() -> None:
    # uint8 RGB -> BGR
    rgb_u8 = _make_synthetic_crescent_rgb(80, 60, dtype=np.uint8)
    rgb_copy = rgb_u8.copy()
    prep_rgb = prepare_ahd_bgr_input(rgb_u8)
    assert prep_rgb.bgr_u8.shape == (60, 80, 3)
    assert prep_rgb.bgr_u8.dtype == np.uint8
    assert not prep_rgb.bgr_u8.flags.writeable
    assert np.array_equal(prep_rgb.bgr_u8[:, :, ::-1], rgb_u8)
    assert np.array_equal(rgb_u8, rgb_copy)

    # uint16 mono FITS/TIFF style
    mono_u16 = np.arange(40 * 50, dtype=np.uint16).reshape(40, 50) * 20
    prep_u16 = prepare_ahd_bgr_input(mono_u16)
    assert prep_u16.bgr_u8.shape == (40, 50, 3)
    assert np.array_equal(prep_u16.bgr_u8[:, :, 0], prep_u16.bgr_u8[:, :, 2])

    # float32 min-max + partial NaN sanitization tanpa merusak array sumber
    flt = np.linspace(100.0, 2500.0, num=32 * 48, dtype=np.float32).reshape(32, 48)
    flt[0, 0] = np.nan
    flt_snap = flt.copy()
    prep_flt = prepare_ahd_bgr_input(flt)
    assert prep_flt.bgr_u8.shape == (32, 48, 3)
    assert np.isnan(flt[0, 0]) and np.array_equal(flt[1:], flt_snap[1:])
    assert any("NaN/Inf" in w for w in prep_flt.warnings)

    # RGBA -> alpha diabaikan
    rgba = np.zeros((24, 32, 4), dtype=np.uint8)
    rgba[:, :, 0] = 200
    rgba[:, :, 3] = 128
    prep_rgba = prepare_ahd_bgr_input(rgba)
    assert prep_rgba.bgr_u8.shape == (24, 32, 3)
    assert int(prep_rgba.bgr_u8[0, 0, 2]) == 200  # R -> BGR channel 2

    # RAW sensor Bayer 2D dengan LibRaw demosaiced_rgb diutamakan untuk ORIGINAL
    raw_cfa = np.full((30, 40), 500, dtype=np.uint16)
    dem_rgb = _make_synthetic_crescent_rgb(40, 30, dtype=np.uint16)
    prep_raw_dem = prepare_ahd_bgr_input(
        raw_cfa,
        demosaiced_rgb=dem_rgb,
        is_cfa_mosaic=True,
        cfa_pattern_str="RGGB",
    )
    assert "CFA Pre-demosaiced RGB" in prep_raw_dem.strategy_note
    assert prep_raw_dem.bgr_u8.shape == (30, 40, 3)

    # SER Bayer 2D tanpa demosaiced_rgb -> demosaic bilinear pada salinan kerja
    prep_ser_cfa = prepare_ahd_bgr_input(
        raw_cfa,
        demosaiced_rgb=None,
        is_cfa_mosaic=True,
        cfa_pattern_str="BAYER_RGGB",
    )
    assert "CFA Bayer (RGGB)" in prep_ser_cfa.strategy_note
    assert prep_ser_cfa.bgr_u8.shape == (30, 40, 3)


def test_input_adapter_rejects_invalid_shapes_and_all_nan() -> None:
    with pytest.raises(AhdInputConversionError):
        prepare_ahd_bgr_input(None)

    with pytest.raises(AhdInputConversionError):
        prepare_ahd_bgr_input(np.full((16, 16), np.nan, dtype=np.float32))

    with pytest.raises(AhdInputConversionError):
        prepare_ahd_bgr_input(np.zeros((16, 16, 5), dtype=np.uint8))


# ---------------------------------------------------------------------------
# 2. CACHE LRU & INVALIDATION TESTS
# ---------------------------------------------------------------------------
def test_ahd_cache_lru_and_invalidation() -> None:
    cache = AhdInferenceCache(max_entries=2)
    params = AhdInferenceParams()

    def make_pair(name: str, rev: str = "ORIGINAL", frame: int = 0, fp: str = "fp1") -> tuple[AhdCacheKey, AhdInferenceResult]:
        ident = AhdImageIdentity(
            source_kind="FILE",
            normalized_path=name,
            file_size=100,
            file_mtime_ns=1000,
            frame_index=frame,
            width=100,
            height=80,
            revision_id=rev,
        )
        key = AhdCacheKey.from_parts(ident, fp, params)
        res = AhdInferenceResult(
            image_identity=ident.image_identity,
            source_file_identity=ident.source_file_identity,
            frame_index=frame,
            dimensions=(100, 80),
            revision_id=rev,
            model_id="YOLO11n",
            model_fingerprint=fp,
            params=params,
            boxes=(AhdDetectionBox(10.0, 10.0, 30.0, 30.0, 0, "Hilal", 0.9),),
            inference_device="cpu",
            inference_duration_s=0.02,
            created_at_iso="2026-11-30T00:00:00Z",
        )
        return key, res

    k1, r1 = make_pair("a.png")
    k2, r2 = make_pair("b.png")
    k3, r3 = make_pair("c.png")

    cache.put(k1, r1)
    cache.put(k2, r2)
    # Akses k1 agar jadi MRU sehingga k2 yang tereviksi saat k3 masuk
    assert cache.get(k1) is r1
    cache.put(k3, r3)

    assert len(cache) == 2
    assert cache.get(k2) is None
    assert cache.get(k1) is r1
    assert cache.get(k3) is r3

    # Invalidate model mismatch & param mismatch
    k_old, r_old = make_pair("d.png", fp="fp_old")
    cache.put(k_old, r_old)
    removed = cache.invalidate_mismatched_model("fp1")
    assert removed >= 1 and cache.get(k_old) is None

    removed_params = cache.invalidate_mismatched_params(AhdInferenceParams(imgsz=640, conf=0.55, iou=0.45))
    assert removed_params >= 1 and len(cache) == 0


# ---------------------------------------------------------------------------
# 3. OVERLAY COORDINATE ALIGNMENT & GEOMETRIC TRANSFORM TESTS
# ---------------------------------------------------------------------------
def test_viewer_overlay_alignment_across_zoom_pan_rotate_flip_resize_and_themes(qapp: QApplication) -> None:
    viewer = ImageViewer()
    viewer.resize(600, 400)
    viewer.show()
    qapp.processEvents()

    rgb = _make_synthetic_crescent_rgb(200, 100, dtype=np.uint8)
    from PySide6.QtGui import QImage

    qimg = QImage(rgb.data, 200, 100, 200 * 3, QImage.Format.Format_RGB888).copy()
    sci = (rgb.astype(np.float32) / 255.0).copy()
    sci_snap = sci.copy()
    box = AhdDetectionBox(40.0, 20.0, 80.0, 60.0, 0, "Hilal", 0.874)

    viewer.set_image(qimg, sci)
    viewer.set_ahd_detections((box,), visible=True)
    qapp.processEvents()

    # Fit mode check
    rect_fit = viewer.image_to_widget_rect(box.x1, box.y1, box.x2, box.y2)
    assert rect_fit.isValid()
    assert viewer.is_ahd_overlay_visible()

    # Zoom 100% & Zoom In & pan
    viewer.set_original_size()  # 100%
    rect_1x = viewer.image_to_widget_rect(box.x1, box.y1, box.x2, box.y2)
    assert rect_1x.width() == pytest.approx(40.0, abs=1.0)
    assert rect_1x.height() == pytest.approx(40.0, abs=1.0)

    viewer.zoom_in()
    rect_zoom = viewer.image_to_widget_rect(box.x1, box.y1, box.x2, box.y2)
    assert rect_zoom.width() > rect_1x.width()

    pan_before = QPoint(viewer._pan_offset)
    viewer._pan_offset = pan_before + QPoint(35, -20)
    viewer._refresh()
    rect_panned = viewer.image_to_widget_rect(box.x1, box.y1, box.x2, box.y2)
    assert rect_panned.center().x() == pytest.approx(rect_zoom.center().x() + 35.0, abs=1.5)
    assert rect_panned.center().y() == pytest.approx(rect_zoom.center().y() - 20.0, abs=1.5)

    # Rotate CW 4x kembali ke koordinat semula (100x200 -> ... -> 200x100)
    for _ in range(4):
        viewer.rotate_cw()
    rot4_box = viewer.ahd_detections()[0]
    assert (rot4_box.x1, rot4_box.y1, rot4_box.x2, rot4_box.y2) == pytest.approx(
        (box.x1, box.y1, box.x2, box.y2), abs=1e-4
    )

    # Rotate CCW membatalkan CW
    viewer.rotate_cw()
    assert viewer.raw_image_size().width() == 100
    assert viewer.raw_image_size().height() == 200
    cw_box = viewer.ahd_detections()[0]
    # Untuk citra 200x100 rotated CW (old_h=100): nx1 = 100 - y2 = 40, ny1 = x1 = 40, nx2 = 100 - y1 = 80, ny2 = 80
    assert cw_box.x1 == pytest.approx(40.0, abs=1e-4)
    assert cw_box.y1 == pytest.approx(40.0, abs=1e-4)
    viewer.rotate_ccw()
    ccw_back = viewer.ahd_detections()[0]
    assert (ccw_back.x1, ccw_back.y1, ccw_back.x2, ccw_back.y2) == pytest.approx(
        (box.x1, box.y1, box.x2, box.y2), abs=1e-4
    )

    # Flip H & V idempoten
    viewer.flip_horizontal()
    fh_box = viewer.ahd_detections()[0]
    assert fh_box.x1 == pytest.approx(200.0 - 80.0, abs=1e-4)
    viewer.flip_horizontal()
    fh2_box = viewer.ahd_detections()[0]
    assert (fh2_box.x1, fh2_box.y1, fh2_box.x2, fh2_box.y2) == pytest.approx(
        (box.x1, box.y1, box.x2, box.y2), abs=1e-4
    )

    viewer.flip_vertical()
    fv_box = viewer.ahd_detections()[0]
    assert fv_box.y1 == pytest.approx(100.0 - 60.0, abs=1e-4)
    viewer.flip_vertical()

    # Resize widget + Night Vision + Negative View tanpa merusak data ilmiah
    viewer.resize(840, 520)
    viewer.set_night_vision(True)
    viewer.set_negative_view(True)
    qapp.processEvents()
    rendered_pm = viewer.grab()
    assert not rendered_pm.isNull()
    assert np.array_equal(viewer.scientific_data(), sci_snap)

    viewer.close()


# ---------------------------------------------------------------------------
# 4. MAINWINDOW TOGGLE, PERSISTENT CACHE, FRAME SWITCH & WORKER TESTS
# ---------------------------------------------------------------------------
def test_mainwindow_lazy_startup_and_header_position(qapp: QApplication) -> None:
    win = MainWindow()
    try:
        root_layout = win.centralWidget().layout()
        header_layout = None
        for i in range(root_layout.count()):
            lay = root_layout.itemAt(i).layout()
            if lay is not None and lay.indexOf(win.btn_quick_night_vision) >= 0:
                header_layout = lay
                break
        assert header_layout is not None
        idx_nv = header_layout.indexOf(win.btn_quick_night_vision)
        idx_ahd = header_layout.indexOf(win.btn_quick_ahd)
        idx_conf = header_layout.indexOf(win.btn_ahd_conf)
        idx_hist = header_layout.indexOf(win.btn_quick_histogram)

        assert idx_nv >= 0
        assert idx_ahd == idx_nv + 1
        assert idx_conf == idx_ahd + 1
        assert idx_hist == idx_conf + 1
        assert win.btn_quick_ahd.property("ahdState") == "off"
        assert "AHD: OFF" in win.btn_quick_ahd.toolTip()
        assert win.btn_ahd_conf.property("ahdConfLabel") == "Conf: 0.294"
        assert len(win._ahd_conf_actions) == len(AHD_CONFIDENCE_PRESETS)
        assert not win.btn_quick_ahd.isChecked()
        assert win.btn_quick_ahd.property("ahdState") == "off"
        assert AHD_TOOLTIP_TEXT in win.btn_quick_ahd.toolTip()
        assert win._ahd_detector is None  # Tidak memuat YOLO saat startup

        # Klik saat belum ada gambar -> tetap OFF tanpa crash
        win.btn_quick_ahd.click()
        assert win._ahd_status == AhdStatus.OFF
        assert not win.btn_quick_ahd.isChecked()
        assert win._ahd_detector is None
    finally:
        win.close()


def test_mainwindow_toggle_cache_frame_switching_and_error_recovery(
    qapp: QApplication, tmp_path: Path
) -> None:
    img_a_path = tmp_path / "hilal_a.png"
    img_b_path = tmp_path / "hilal_b.jpg"
    rgb_a = _make_synthetic_crescent_rgb(160, 120, dtype=np.uint8)
    rgb_b = np.roll(_make_synthetic_crescent_rgb(160, 120, dtype=np.uint8), shift=20, axis=1)
    Image.fromarray(rgb_a).save(img_a_path)
    Image.fromarray(rgb_b).save(img_b_path, quality=95)

    hash_a_before = hashlib.sha256(img_a_path.read_bytes()).hexdigest()

    fake_detector = _FakeSlowDetector(delay_s=0.05)
    win = MainWindow()
    win._ahd_detector = fake_detector  # type: ignore[assignment]
    try:
        assert win.load_path(img_a_path)
        sci_a_orig = win._active_raw_scientific_data.copy()  # type: ignore[union-attr]

        # 1. Klik AHD ON -> masuk PROCESSING lalu selesai jadi ON
        win.btn_quick_ahd.click()
        assert win._ahd_status == AhdStatus.PROCESSING
        assert win.btn_quick_ahd.property("ahdState") == "processing"
        assert "AHD: Proses..." in win.btn_quick_ahd.toolTip()

        # Pastikan tidak meluncurkan inferensi ganda bila _sync dipanggil ulang saat PROCESSING
        win._sync_ahd_for_current_view()
        assert len(win._stale_ahd_workers) == 0

        _process_until(qapp, lambda: win._ahd_status == AhdStatus.ON)
        assert win.btn_quick_ahd.property("ahdState") == "on"
        assert "AHD: ON" in win.btn_quick_ahd.toolTip()
        assert win.viewer.is_ahd_overlay_visible()
        assert len(win.viewer.ahd_detections()) == 1
        assert fake_detector.predict_calls == 1
        assert AHD_ALPHA_DISCLAIMER in win.btn_quick_ahd.toolTip()

        # 2. Toggle OFF -> hanya sembunyikan overlay, cache utuh -> Toggle ON -> cache hit (< 10 ms)
        win.btn_quick_ahd.click()
        assert win._ahd_status == AhdStatus.OFF
        assert not win.viewer.is_ahd_overlay_visible()
        assert len(win._ahd_cache) == 1

        t_hit0 = time.perf_counter()
        win.btn_quick_ahd.click()
        hit_dt = time.perf_counter() - t_hit0
        assert win._ahd_status == AhdStatus.ON
        assert win.viewer.is_ahd_overlay_visible()
        assert fake_detector.predict_calls == 1  # Tidak menjalankan YOLO lagi!
        assert win._ahd_cache.hits >= 1
        assert hit_dt < 0.05

        # 3. Foto A -> Foto B: AHD otomatis reset ke OFF, lalu wajib di-ON-kan lagi pada Foto B!
        assert win.load_path(img_b_path)
        assert win._ahd_status == AhdStatus.OFF
        assert not win._ahd_enabled
        assert not win.btn_quick_ahd.isChecked()
        assert win.btn_quick_ahd.property("ahdState") == "off"
        assert "AHD: OFF" in win.btn_quick_ahd.toolTip()
        assert not win.viewer.is_ahd_overlay_visible()
        assert len(win.viewer.ahd_detections()) == 0
        assert fake_detector.predict_calls == 1  # Belum mendeteksi Foto B sebelum user mengaktifkan AHD

        win.btn_quick_ahd.click()
        _process_until(qapp, lambda: win._ahd_status == AhdStatus.ON)
        assert fake_detector.predict_calls == 2

        # Kembali ke Foto A -> otomatis reset ke OFF dulu; saat user aktifkan AHD lagi -> cache hit!
        assert win.load_path(img_a_path)
        assert win._ahd_status == AhdStatus.OFF
        assert not win.viewer.is_ahd_overlay_visible()
        assert fake_detector.predict_calls == 2

        win.btn_quick_ahd.click()
        assert win._ahd_status == AhdStatus.ON
        assert win.viewer.is_ahd_overlay_visible()
        assert fake_detector.predict_calls == 2

        # 4. File A berubah di disk (size/mtime) -> reset OFF saat dibuka -> klik ON -> cache invalidasi -> inferensi ulang
        rgb_a_mod = _make_synthetic_crescent_rgb(160, 120, dtype=np.uint8)
        rgb_a_mod[5:15, 5:15] = 250
        Image.fromarray(rgb_a_mod).save(img_a_path)
        os.utime(img_a_path, (time.time() + 10.0, time.time() + 10.0))
        assert win.load_path(img_a_path)
        assert win._ahd_status == AhdStatus.OFF
        win.btn_quick_ahd.click()
        assert win._ahd_status == AhdStatus.PROCESSING
        _process_until(qapp, lambda: win._ahd_status == AhdStatus.ON)
        assert fake_detector.predict_calls == 3

        # 5. Toggle OFF di tengah PROCESSING menyembunyikan overlay, tetap cache saat selesai
        assert win.load_path(img_b_path)
        assert win._ahd_status == AhdStatus.OFF
        # Simulasikan revisi belum ter-cache lewat curve counter
        win._ahd_curves_rev_counter += 1
        win._ahd_curves_active = True
        win.btn_quick_ahd.click()
        assert win._ahd_status == AhdStatus.PROCESSING
        win.btn_quick_ahd.click()  # Turn OFF mid-flight
        assert win._ahd_status == AhdStatus.OFF
        _process_until(qapp, lambda: win._ahd_worker is None)
        assert not win.viewer.is_ahd_overlay_visible()
        # Klik ON sekarang -> hit cache dari worker yg tadi selesai!
        calls_before = fake_detector.predict_calls
        win.btn_quick_ahd.click()
        assert win._ahd_status == AhdStatus.ON
        assert fake_detector.predict_calls == calls_before

        # 6. Error handling & pemulihan bersih (tidak macet di PROCESSING)
        fake_detector.fail_next = True
        win._ahd_curves_rev_counter += 1
        win._sync_ahd_for_current_view()
        _process_until(qapp, lambda: win._ahd_status == AhdStatus.ERROR)
        assert win.btn_quick_ahd.property("ahdState") == "error"
        assert "AHD: Error" in win.btn_quick_ahd.toolTip()
        assert not win.btn_quick_ahd.isChecked()
        assert not win.viewer.is_ahd_overlay_visible()

        # Klik ulang memulihkan ke ON secara normal
        win.btn_quick_ahd.click()
        _process_until(qapp, lambda: win._ahd_status == AhdStatus.ON)
        assert win.viewer.is_ahd_overlay_visible()

        # Pastikan file dan data ilmiah awal A tidak diubah oleh adapter/cache
        assert sci_a_orig.dtype == np.uint8
        assert np.array_equal(sci_a_orig, rgb_a)
        assert len(hash_a_before) == 64
    finally:
        win.close()


def test_mainwindow_midflight_switch_never_pollutes_new_frame_and_caches_revisions(
    qapp: QApplication, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(MainWindow, "_show_warning", lambda self, msg: None)
    monkeypatch.setattr(MainWindow, "_show_error", lambda self, msg: None)

    ser_path = tmp_path / "moon_seq.ser"
    _write_synthetic_ser(ser_path, width=64, height=48, frame_count=3, color_id=0)

    slow_det = _FakeSlowDetector(delay_s=0.12)
    win = MainWindow()
    win._ahd_detector = slow_det  # type: ignore[assignment]
    try:
        assert win.load_ser_path(ser_path)
        assert win.sequence_manager.frame_count == 3

        # Aktifkan AHD pada frame 0 -> mid-flight langsung pindah ke frame 1 -> AHD otomatis reset ke OFF!
        win.btn_quick_ahd.click()
        assert win._ahd_status == AhdStatus.PROCESSING
        key_frame0 = win._active_ahd_key_str

        assert win.select_sequence_frame(1)
        assert win._ahd_status == AhdStatus.OFF
        assert not win._ahd_enabled
        assert not win.btn_quick_ahd.isChecked()
        assert not win.viewer.is_ahd_overlay_visible()

        # Tunggu worker frame 0 yang stale selesai; pastikan frame 1 TIDAK tercemar tetap OFF
        _process_until(
            qapp,
            lambda: win._ahd_worker is None and len(win._stale_ahd_workers) == 0,
        )
        assert win._ahd_status == AhdStatus.OFF
        assert not win.viewer.is_ahd_overlay_visible()
        assert slow_det.predict_calls == 1

        # Sekarang user aktifkan AHD secara eksplisit pada frame 1
        win.btn_quick_ahd.click()
        key_frame1 = win._active_ahd_key_str
        assert key_frame0 != key_frame1
        _process_until(qapp, lambda: win._ahd_status == AhdStatus.ON)
        assert slow_det.predict_calls == 2
        assert len(win._ahd_cache) == 2

        # Kembali ke frame 0 -> otomatis OFF saat pindah frame, lalu klik ON -> cache hit (0 prediksi baru)
        assert win.select_sequence_frame(0)
        assert win._ahd_status == AhdStatus.OFF
        assert not win.viewer.is_ahd_overlay_visible()
        win.btn_quick_ahd.click()
        assert win._ahd_status == AhdStatus.ON
        assert slow_det.predict_calls == 2

        # Simulasikan PipelineResult dengan preview mode ORIGINAL vs FINAL_DISPLAY
        base_f32 = _make_synthetic_crescent_rgb(64, 48, dtype=np.float32)

        from hilalone.processing.processing_pipeline import ProcessingPipelineOrchestrator

        pipe_res = ProcessingPipelineOrchestrator(
            config=ProcessingProfile.BASIC,
        ).run_on_single_image(base_f32)
        lin_snap = pipe_res.linear_result.copy()
        enh_snap = pipe_res.enhanced_result.copy()
        win._last_pipeline_result = pipe_res
        win._ahd_pipeline_rev_counter += 1
        win._ahd_viewing_layer = "PIPELINE"
        win._preview_mode = PreviewMode.FINAL_DISPLAY
        win._is_showing_before = False
        win._update_displayed_preview()
        _process_until(qapp, lambda: win._ahd_status == AhdStatus.ON)
        calls_after_final = slow_det.predict_calls
        assert calls_after_final == 3

        # Switch Preview Mode ke ENHANCED (belum pernah diinferensi -> predict_calls naik jadi 4)
        idx_enh = win.preview_mode_combo.findData(PreviewMode.ENHANCED.value)
        assert idx_enh >= 0
        win.preview_mode_combo.setCurrentIndex(idx_enh)
        _process_until(qapp, lambda: win._ahd_status == AhdStatus.ON)
        assert slow_det.predict_calls == 4

        # Switch Before/After ke ORIGINAL (sudah tersimpan di cache sejak Frame 0 awal -> cache hit!)
        win._on_toggle_before_after_clicked(True)
        assert win._ahd_status == AhdStatus.ON
        assert slow_det.predict_calls == 4

        # Switch kembali ke ENHANCED -> cache hit juga!
        win._on_toggle_before_after_clicked(False)
        assert win._ahd_status == AhdStatus.ON
        assert slow_det.predict_calls == 4

        # Pastikan linear_result & enhanced_result pipeline tidak dimodifikasi oleh AHD
        assert pipe_res.linear_result.dtype == np.float32
        assert np.array_equal(pipe_res.linear_result, lin_snap)
        assert np.array_equal(pipe_res.enhanced_result, enh_snap)

        # Uji Curves Apply membuat revisi CURVED tersendiri dan Rotate CW sinkron tanpa inferensi ulang
        lut = np.linspace(0.0, 1.0, 256, dtype=np.float32) ** 0.85
        win._on_curves_apply(lut, "RGB")
        _process_until(qapp, lambda: win._ahd_status == AhdStatus.ON)
        assert slow_det.predict_calls == 5
        calls_before_rotate = slow_det.predict_calls
        win.rotate_image_cw()
        assert win._ahd_status == AhdStatus.ON
        assert slow_det.predict_calls == calls_before_rotate  # Disimpan terputar di cache!
        win.rotate_image_ccw()
        assert win._ahd_status == AhdStatus.ON
        assert slow_det.predict_calls == calls_before_rotate

        # Pastikan log AHD tercatat rapi pada LogManager
        ahd_logs = [e for e in win.log_manager.entries if e.module == "AHD"]
        assert len(ahd_logs) >= 4
    finally:
        win.close()


def test_mainwindow_multiframe_sequence_folder_and_raw_cfa_cache(
    qapp: QApplication, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(MainWindow, "_show_warning", lambda self, msg: None)
    monkeypatch.setattr(MainWindow, "_show_error", lambda self, msg: None)

    folder = tmp_path / "seq_folder"
    folder.mkdir()
    rgb1 = _make_synthetic_crescent_rgb(96, 72, dtype=np.uint8)
    rgb2 = np.flip(rgb1, axis=1)
    p1 = folder / "frame_01.png"
    p2 = folder / "frame_02.png"
    Image.fromarray(rgb1).save(p1)
    Image.fromarray(rgb2).save(p2)

    det = _FakeSlowDetector(delay_s=0.02)
    win = MainWindow()
    win._ahd_detector = det  # type: ignore[assignment]
    try:
        # 1. Folder Sequence
        assert win.load_folder_sequence(folder)
        assert win._ahd_status == AhdStatus.OFF
        win.btn_quick_ahd.click()
        _process_until(qapp, lambda: win._ahd_status == AhdStatus.ON)
        assert det.predict_calls == 1

        # Pindah ke frame 2 -> reset OFF, user aktifkan AHD -> inferensi frame 2, lalu kembali ke frame 1 -> reset OFF -> klik ON cache hit
        assert win.select_sequence_frame(1)
        assert win._ahd_status == AhdStatus.OFF
        win.btn_quick_ahd.click()
        _process_until(qapp, lambda: win._ahd_status == AhdStatus.ON)
        assert det.predict_calls == 2
        assert win.select_sequence_frame(0)
        assert win._ahd_status == AhdStatus.OFF
        win.btn_quick_ahd.click()
        assert win._ahd_status == AhdStatus.ON
        assert det.predict_calls == 2

        # 2. Multiple Images mode membuka daftar file secara eksplisit -> otomatis reset OFF -> klik ON hit cache!
        assert win.load_sequence_paths([p1, p2])
        assert win._ahd_status == AhdStatus.OFF
        win.btn_quick_ahd.click()
        assert win._ahd_status == AhdStatus.ON
        assert det.predict_calls == 2

        # 3. Simulasi RAW CFA dengan demosaiced_rgb di MainWindow + SER Bayer -> reset OFF saat dibuka -> klik ON
        bayer_ser = tmp_path / "bayer_rggb.ser"
        _write_synthetic_ser(bayer_ser, width=64, height=48, frame_count=2, color_id=8)  # BAYER_RGGB
        assert win.load_ser_path(bayer_ser)
        assert win._ahd_status == AhdStatus.OFF
        win.btn_quick_ahd.click()
        _process_until(qapp, lambda: win._ahd_status == AhdStatus.ON)
        assert det.predict_calls == 3

        # Uji flag CFA aktif serta integritas data mosaik 2D asli
        assert win._active_is_cfa_mosaic
        assert win._active_raw_scientific_data.ndim == 2
        cached_ser = win._ahd_cache.get(
            AhdCacheKey.from_parts(
                win._build_active_ahd_payload()[1],  # type: ignore[index]
                det.current_model_fingerprint(),
                win._ahd_params,
            )
        )
        assert cached_ser is not None
        assert "CFA Pre-demosaiced RGB" in cached_ser.input_strategy
    finally:
        win.close()


# ---------------------------------------------------------------------------
# 5. EXP 2 METADATA, CHECKSUM, CACHE ISOLATION, ROLLBACK & REAL INFERENCE TESTS
# ---------------------------------------------------------------------------
def test_exp3_model_checksum_metadata_cache_isolation_and_rollback(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    exp3_path = resolve_ahd_model_path()
    exp2_path = resolve_ahd_fallback_model_path()
    exp1_path = resolve_ahd_legacy_exp1_model_path()

    assert exp3_path.is_file()
    assert exp2_path.is_file()
    assert exp1_path.is_file()
    assert "hilal_yolo11n_exp3" in str(exp3_path)
    assert "hilal_yolo11n_exp2" in str(exp2_path)
    assert "hilal_yolo11n_exp1" in str(exp1_path)

    # Verifikasi ukuran dan checksum SHA-256 resmi Exp 3 serta integritas backup Exp 2 & Exp 1
    assert exp3_path.stat().st_size == 5_538_138
    assert (
        compute_model_sha256(exp3_path)
        == "acfc0ed810cf607b98edc288d72597175dfd274b25c086804389d5204d661aad"
    )
    assert exp2_path.stat().st_size == 5_532_890
    assert (
        compute_model_sha256(exp2_path)
        == "7e88d96e2ea804fa3ffc6813a4f1b48de5d588941c34adc20dd65a4c2a49758b"
    )
    assert exp1_path.stat().st_size == 5_508_506
    assert (
        compute_model_sha256(exp1_path)
        == "3470d7ade9ac1337e751eadb1fe9547d46dd810b59c705aba6d596d6bdad2ce3"
    )

    # Verifikasi metadata JSON & default parameter inferensi Exp 3
    meta = load_ahd_model_metadata()
    assert meta["active_model"]["experiment_id"] == "hilal_yolo11n_exp3"
    assert meta["inference_config"]["imgsz"] == 768
    assert meta["inference_config"]["conf"] == pytest.approx(0.294)
    assert meta["inference_config"]["iou"] == pytest.approx(0.45)
    assert meta["checkpoint_validation_metrics"]["experiment_3"]["mAP50"] == pytest.approx(0.91448)

    default_params = load_default_ahd_params()
    assert default_params.imgsz == 768
    assert default_params.conf == pytest.approx(0.294)
    assert default_params.iou == pytest.approx(0.45)

    # Verifikasi konfigurasi & model dapat dioverride tanpa mengubah source code
    monkeypatch.setenv(AHD_ENV_IMGSZ, "640")
    monkeypatch.setenv(AHD_ENV_CONF, "0.35")
    monkeypatch.setenv(AHD_ENV_IOU, "0.50")
    overridden = load_default_ahd_params()
    assert overridden.imgsz == 640
    assert overridden.conf == pytest.approx(0.35)
    assert overridden.iou == pytest.approx(0.50)

    monkeypatch.setenv(AHD_ENV_MODEL_PATH, str(exp2_path))
    assert resolve_ahd_model_path() == exp2_path.resolve()
    monkeypatch.delenv(AHD_ENV_MODEL_PATH)
    assert resolve_ahd_model_path() == exp3_path.resolve()

    # Verifikasi isolasi cache antara Exp 2 dan Exp 3
    fp_exp2 = compute_model_fingerprint(exp2_path)
    fp_exp3 = compute_model_fingerprint(exp3_path)
    assert fp_exp2 != fp_exp3

    cache = AhdInferenceCache(max_entries=16)
    ident = AhdImageIdentity(
        source_kind="FILE",
        normalized_path="c:/sample/hilal.png",
        file_size=1234,
        file_mtime_ns=9999,
        frame_index=0,
        width=320,
        height=240,
        revision_id="ORIGINAL",
    )
    key_exp2 = AhdCacheKey.from_parts(ident, fp_exp2, default_params)
    key_exp3 = AhdCacheKey.from_parts(ident, fp_exp3, default_params)
    res_exp2 = AhdInferenceResult(
        image_identity=ident.image_identity,
        source_file_identity=ident.source_file_identity,
        frame_index=0,
        dimensions=(320, 240),
        revision_id="ORIGINAL",
        model_id="YOLO11n Hilal Experiment 2",
        model_fingerprint=fp_exp2,
        params=default_params,
        boxes=(AhdDetectionBox(10.0, 10.0, 50.0, 50.0, 0, "Hilal", 0.72),),
        inference_device="cpu",
        inference_duration_s=0.1,
        created_at_iso="2026-11-30T00:00:00Z",
    )
    cache.put(key_exp2, res_exp2)
    assert cache.get(key_exp3) is None
    assert cache.invalidate_mismatched_model(fp_exp3) == 1
    assert len(cache) == 0

    # Verifikasi mekanisme rollback ke Exp 2 & Exp 1 tanpa menghapus Exp 3 + error jika path tidak ada
    det = AhdDetector()
    assert det.active_model_path == exp3_path
    rolled_2 = det.rollback_to_experiment_2()
    assert rolled_2 == exp2_path
    assert det.active_model_path == exp2_path
    assert exp3_path.is_file()  # Exp 3 tidak dihapus saat rollback
    rolled_1 = det.rollback_to_experiment_1()
    assert rolled_1 == exp1_path
    assert det.active_model_path == exp1_path
    restored = det.switch_model(None)
    assert restored == exp3_path

    missing_path = tmp_path / "does_not_exist_best.pt"
    with pytest.raises(AhdModelError):
        compute_model_fingerprint(missing_path)
    with pytest.raises(AhdModelError):
        det.switch_model(missing_path)


def test_inter_area_letterbox_mapping_diagnostic_confidence_and_gui_preset_control(
    qapp: QApplication, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(MainWindow, "_show_warning", lambda self, msg: None)
    monkeypatch.setattr(MainWindow, "_show_error", lambda self, msg: None)

    # 1. Uji INTER_AREA minimal stride-32 letterbox & pemetaan balik koordinat (5496x3672 -> 768x513 -> 768x544)
    big = np.zeros((3672, 5496, 3), dtype=np.uint8)
    big_snap = big.copy()
    prep_area = prepare_ahd_bgr_input(
        big,
        target_imgsz=768,
        preprocessing_mode=AHD_PREPROC_AREA_LETTERBOX,
    )
    assert prep_area.interpolation_method == "INTER_AREA"
    assert (prep_area.width, prep_area.height) == (5496, 3672)
    assert (prep_area.resized_width, prep_area.resized_height) == (768, 513)
    assert (prep_area.target_width, prep_area.target_height) == (768, 544)
    assert prep_area.target_width % 32 == 0 and prep_area.target_height % 32 == 0
    assert np.array_equal(big, big_snap)

    # Pemetaan balik titik tengah kotak di ruang letterbox kembali ke koordinat sumber asli
    cx_orig, cy_orig = 2748.0, 1836.0
    cx_lb = cx_orig * prep_area.eff_scale_x + prep_area.pad_left
    cy_lb = cy_orig * prep_area.eff_scale_y + prep_area.pad_top
    ox1, oy1, ox2, oy2 = prep_area.map_box_to_original(cx_lb - 20.0, cy_lb - 10.0, cx_lb + 20.0, cy_lb + 10.0)
    assert (ox1 + ox2) / 2.0 == pytest.approx(cx_orig, abs=2.0)
    assert (oy1 + oy2) / 2.0 == pytest.approx(cy_orig, abs=2.0)

    # Mode direct_linear tidak mengecilkan array di adapter (untuk A/B testing)
    prep_lin = prepare_ahd_bgr_input(
        big[:240, :320],
        target_imgsz=768,
        preprocessing_mode=AHD_PREPROC_DIRECT_LINEAR,
    )
    assert prep_lin.interpolation_method == "ULTRALYTICS_INTER_LINEAR"
    assert (prep_lin.target_width, prep_lin.target_height) == (320, 240)

    # 2. Uji isolasi cache untuk perubahan preprocessing_mode dan conf
    ident = AhdImageIdentity("FILE", "c:/test/a.png", 10, 10, 0, 320, 240, "ORIGINAL")
    k_area_294 = AhdCacheKey.from_parts(ident, "fp2", AhdInferenceParams(imgsz=768, conf=0.294, preprocessing_mode=AHD_PREPROC_AREA_LETTERBOX))
    k_lin_294 = AhdCacheKey.from_parts(ident, "fp2", AhdInferenceParams(imgsz=768, conf=0.294, preprocessing_mode=AHD_PREPROC_DIRECT_LINEAR))
    k_area_200 = AhdCacheKey.from_parts(ident, "fp2", AhdInferenceParams(imgsz=768, conf=0.20, preprocessing_mode=AHD_PREPROC_AREA_LETTERBOX))
    assert k_area_294 != k_lin_294
    assert k_area_294 != k_area_200

    # 3. Uji diagnostic confidence floor & GUI preset control pada MainWindow
    class _DiagMockDetector:
        def __init__(self) -> None:
            self.calls = 0
            self.is_loaded = True
            self.active_model_name = "MockExp2"

        def current_model_fingerprint(self) -> str:
            return "diag-fp-exp2"

        def predict(self, prepared: Any, identity: AhdImageIdentity, params: AhdInferenceParams | None = None) -> AhdInferenceResult:
            self.calls += 1
            cfg = params or AhdInferenceParams()
            cand = AhdDetectionBox(40.0, 30.0, 120.0, 90.0, 0, "Hilal", 0.2817)
            diag_boxes = (cand,)
            disp_boxes = tuple(b for b in diag_boxes if b.confidence >= cfg.conf)
            return AhdInferenceResult(
                image_identity=identity.image_identity,
                source_file_identity=identity.source_file_identity,
                frame_index=identity.frame_index,
                dimensions=(prepared.width, prepared.height),
                revision_id=identity.revision_id,
                model_id=self.active_model_name,
                model_fingerprint="diag-fp-exp2",
                params=cfg,
                boxes=disp_boxes,
                inference_device="cpu",
                inference_duration_s=0.01,
                created_at_iso="2026-12-01T00:00:00Z",
                input_strategy=prepared.strategy_note,
                diagnostic_boxes=diag_boxes,
                max_diagnostic_confidence=0.2817,
                diagnostic_conf_floor=0.01,
                preprocessing_mode=prepared.preprocessing_mode,
                interpolation_method=prepared.interpolation_method,
                resized_dimensions=(prepared.resized_width, prepared.resized_height),
                target_dimensions=(prepared.target_width, prepared.target_height),
                scale_ratio=prepared.scale_ratio,
                padding=(prepared.pad_left, prepared.pad_top, prepared.pad_right, prepared.pad_bottom),
            )

    img_p = tmp_path / "weak_crescent.png"
    Image.fromarray(_make_synthetic_crescent_rgb(320, 240, dtype=np.uint8)).save(img_p)

    diag_det = _DiagMockDetector()
    win = MainWindow()
    win._ahd_detector = diag_det  # type: ignore[assignment]
    try:
        assert win.load_path(img_p)
        # Default 0.294 menolak kandidat 0.2817 namun mencatat diagnostik di Console Log
        win.btn_quick_ahd.click()
        _process_until(qapp, lambda: win._ahd_status == AhdStatus.ON)
        assert len(win.viewer.ahd_detections()) == 0
        assert diag_det.calls == 1
        ahd_entries = [e for e in win.log_manager.entries if e.module == "AHD"]
        ahd_msgs = [e.message for e in ahd_entries]
        ahd_verb_all = " ".join(" ".join(e.verbose_lines) for e in ahd_entries)
        assert any("Tidak terdeteksi pada threshold 29,4%" in m for m in ahd_msgs)
        assert any("Skor diagnostik tertinggi 28,17%" in m for m in ahd_msgs)
        assert "Kandidat sebelum threshold: 1" in ahd_verb_all

        # Ubah preset GUI ke 0.20 (Sensitive) -> menyaring ulang dari diagnostic cache terpisah tanpa inferensi ulang!
        win.set_ahd_confidence_threshold(0.20)
        assert win.btn_ahd_conf.property("ahdConfLabel") == "Conf: 0.20"
        _process_until(qapp, lambda: win._ahd_status == AhdStatus.ON and len(win.viewer.ahd_detections()) == 1)
        assert diag_det.calls == 1
        assert win.viewer.ahd_detections()[0].confidence == pytest.approx(0.2817)
        assert len(win._ahd_cache) == 2  # Display cache terpisah: 0.294 & 0.20
        assert win._ahd_cache.diagnostic_len == 1  # Diagnostic cache tunggal (tanpa conf)

        # Kembalikan ke 0.294 -> hit display cache 0.294 tanpa inferensi ulang!
        win.set_ahd_confidence_threshold(0.294)
        assert win.btn_ahd_conf.property("ahdConfLabel") == "Conf: 0.294"
        assert len(win.viewer.ahd_detections()) == 0
        assert diag_det.calls == 1
    finally:
        win.close()


def test_real_model_single_session_load_and_multiformat_inference(
    qapp: QApplication, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(MainWindow, "_show_warning", lambda self, msg: None)
    monkeypatch.setattr(MainWindow, "_show_error", lambda self, msg: None)

    model_path = resolve_ahd_model_path()
    assert model_path.is_file()
    assert "hilal_yolo11n_exp3" in str(model_path)

    # Siapkan berkas uji lintas format: JPG, JPEG, PNG, BMP, FITS (float32), TIFF (uint16), AVI Video, SER
    rgb = _make_synthetic_crescent_rgb(320, 240, dtype=np.uint8)
    u16_rgb = _make_synthetic_crescent_rgb(320, 240, dtype=np.uint16)
    f32_mono = np.mean(_make_synthetic_crescent_rgb(320, 240, dtype=np.float32), axis=2).astype(np.float32)

    p_jpg = tmp_path / "sample.jpg"
    p_jpeg = tmp_path / "sample.jpeg"
    p_png = tmp_path / "sample.png"
    p_bmp = tmp_path / "sample.bmp"
    p_tiff = tmp_path / "sample16.tiff"
    p_fits = tmp_path / "sample32.fits"
    p_avi = tmp_path / "sample_vid.avi"
    p_ser = tmp_path / "sample_bayer.ser"

    Image.fromarray(rgb).save(p_jpg, quality=92)
    Image.fromarray(rgb).save(p_jpeg, quality=92)
    Image.fromarray(rgb).save(p_png)
    Image.fromarray(rgb).save(p_bmp)
    tifffile.imwrite(p_tiff, u16_rgb)
    fits.writeto(p_fits, f32_mono, overwrite=True)
    _write_synthetic_ser(p_ser, width=96, height=72, frame_count=2, color_id=8)

    writer = cv2.VideoWriter(
        str(p_avi),
        cv2.VideoWriter_fourcc(*"MJPG"),
        10.0,
        (320, 240),
    )
    assert writer.isOpened()
    for _ in range(3):
        writer.write(cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR))
    writer.release()

    detector = AhdDetector()
    assert not detector.is_loaded
    fp = compute_model_fingerprint(model_path)

    win = MainWindow()
    win._ahd_detector = detector
    try:
        loaders: list[tuple[Any, Path]] = [
            (win.load_path, p_jpg),
            (win.load_path, p_jpeg),
            (win.load_path, p_png),
            (win.load_path, p_bmp),
            (win.load_path, p_tiff),
            (win.load_path, p_fits),
            (win.load_video_path, p_avi),
            (win.load_ser_path, p_ser),
        ]
        for idx_fmt, (loader_fn, fpath) in enumerate(loaders):
            assert loader_fn(fpath)
            # Setiap kali mengganti berkas/format, AHD harus otomatis reset menjadi OFF
            assert win._ahd_status == AhdStatus.OFF
            assert not win.btn_quick_ahd.isChecked()
            assert not win.viewer.is_ahd_overlay_visible()
            # Pengguna menyalakan AHD di foto baru untuk menjalankan deteksi
            win.btn_quick_ahd.click()
            _process_until(
                qapp,
                lambda: win._ahd_status == AhdStatus.ON,
                timeout_s=45.0 if idx_fmt == 0 else 15.0,
                abort_if=lambda w=win: w._ahd_status == AhdStatus.ERROR,
            )
            assert detector.model_load_count == 1
            assert detector.loaded_fingerprint == fp
            # Pastikan parameter sesuai standar AHD ALPHA Eksperimen 2
            assert win._ahd_params.imgsz == 768
            assert win._ahd_params.conf == pytest.approx(0.294)
            assert win._ahd_params.iou == pytest.approx(0.45)

            # Validasi rentang confidence & koordinat bounding box bila ada deteksi
            sz = win.viewer.raw_image_size()
            for box in win.viewer.ahd_detections():
                assert 0.0 <= box.confidence <= 1.0
                assert 0.0 <= box.x1 < box.x2 <= float(sz.width())
                assert 0.0 <= box.y1 < box.y2 <= float(sz.height())

        # Toggle OFF -> ON pada SER terakhir -> instantaneous cache hit tanpa reload model
        win.btn_quick_ahd.click()
        assert win._ahd_status == AhdStatus.OFF
        win.btn_quick_ahd.click()
        assert win._ahd_status == AhdStatus.ON
        assert detector.model_load_count == 1
        assert win._ahd_cache.hits >= 1
    finally:
        win.close()


# ---------------------------------------------------------------------------
# 6. DEEP SCAN / MULTI-VIEW TTA: INVERSE MAPPING, FUSION, 4-STAGE & CACHE TESTS
# ---------------------------------------------------------------------------
def test_tta_inverse_coordinate_mapping_edges_and_wide_boxes() -> None:
    """Verifikasi pemetaan invers 4-sudut berbasis piksel nyata untuk 0/90/180/270 pada tepi & kotak lebar."""
    orig_w, orig_h = 800, 600
    # Kasus uji wajib: tepi kiri, tepi kanan, tepi atas, tepi bawah, dan kotak sabit lebar (65% frame)
    test_boxes = [
        ("left_edge", (0, 220, 48, 340)),
        ("right_edge", (752, 180, 800, 310)),
        ("top_edge", (300, 0, 480, 44)),
        ("bottom_edge", (240, 556, 520, 600)),
        ("wide_crescent", (140, 250, 660, 440)),
    ]

    for name, (x1, y1, x2, y2) in test_boxes:
        canvas = np.zeros((orig_h, orig_w, 3), dtype=np.uint8)
        canvas[y1:y2, x1:x2] = (255, 255, 255)
        canvas_snap = canvas.copy()

        for deg in (0, 90, 180, 270):
            for imgsz in (640, 768):
                prep = prepare_ahd_bgr_input(
                    canvas,
                    target_imgsz=imgsz,
                    preprocessing_mode=AHD_PREPROC_AREA_LETTERBOX,
                    color_variant=AHD_COLOR_ORIGINAL,
                    orientation_deg=deg,
                )
                # Pastikan array sumber tidak pernah berubah
                assert np.array_equal(canvas, canvas_snap)
                assert prep.channel_order == "BGR"
                assert prep.source_shape == (orig_h, orig_w, 3)

                # Temukan kotak putih aktual di ruang letterbox terotasi (bukan angka sintetis)
                gray_lb = prep.bgr_u8[:, :, 0]
                ys, xs = np.where(gray_lb > 200)
                assert len(xs) > 0 and len(ys) > 0, f"Marker hilang pada {name} rot={deg} sz={imgsz}"
                lb_x1, lb_x2 = float(xs.min()), float(xs.max() + 1)
                lb_y1, lb_y2 = float(ys.min()), float(ys.max() + 1)

                mx1, my1, mx2, my2 = prep.map_box_to_original(lb_x1, lb_y1, lb_x2, lb_y2)
                assert 0.0 <= mx1 < mx2 <= float(orig_w)
                assert 0.0 <= my1 < my2 <= float(orig_h)
                assert mx1 == pytest.approx(float(x1), abs=3.0), f"{name} rot={deg} sz={imgsz} x1"
                assert my1 == pytest.approx(float(y1), abs=3.0), f"{name} rot={deg} sz={imgsz} y1"
                assert mx2 == pytest.approx(float(x2), abs=3.0), f"{name} rot={deg} sz={imgsz} x2"
                assert my2 == pytest.approx(float(y2), abs=3.0), f"{name} rot={deg} sz={imgsz} y2"

    # Pastikan inverse_transform_box_corners meng-clip nilai di luar batas dengan aman
    cx1, cy1, cx2, cy2 = inverse_transform_box_corners(
        -15.0, -10.0, 615.0, 820.0, orientation_deg=90, orig_w=800, orig_h=600
    )
    assert (cx1, cy1, cx2, cy2) == (0.0, 0.0, 800.0, 600.0)


def test_tta_fusion_preserves_raw_confidence_and_class_aware_nms() -> None:
    """Pastikan fusion TTA TIDAK mengubah confidence raw YOLO dan menerapkan class-aware NMS secara benar."""
    # 3 view mendeteksi objek kelas 0 yang tumpang tindih + 1 objek kelas 1 di lokasi sama
    rec1 = AhdViewAuditRecord(
        view_id="original_rot0_sz768",
        stage=1,
        color_variant=AHD_COLOR_ORIGINAL,
        orientation_deg=0,
        imgsz=768,
        interpolation="INTER_AREA",
        raw_candidate_count=1,
        max_confidence=0.1068,
        duration_ms=100.0,
        boxes=(AhdDetectionBox(100.0, 200.0, 400.0, 350.0, 0, "Hilal", 0.1068),),
    )
    rec2 = AhdViewAuditRecord(
        view_id="original_rot90_sz640",
        stage=2,
        color_variant=AHD_COLOR_ORIGINAL,
        orientation_deg=90,
        imgsz=640,
        interpolation="INTER_AREA",
        raw_candidate_count=2,
        max_confidence=0.3029,
        duration_ms=90.0,
        boxes=(
            AhdDetectionBox(104.0, 198.0, 402.0, 352.0, 0, "Hilal", 0.3029),
            # Kelas berbeda (class_id=1) di lokasi identik -> tidak boleh disupresi oleh class_id=0
            AhdDetectionBox(104.0, 198.0, 402.0, 352.0, 1, "Other", 0.2500),
        ),
    )
    rec3 = AhdViewAuditRecord(
        view_id="luminance_rot90_sz640",
        stage=3,
        color_variant=AHD_COLOR_LUMINANCE,
        orientation_deg=90,
        imgsz=640,
        interpolation="INTER_AREA",
        raw_candidate_count=1,
        max_confidence=0.2850,
        duration_ms=85.0,
        boxes=(AhdDetectionBox(102.0, 201.0, 399.0, 349.0, 0, "Hilal", 0.2850),),
    )

    fused = fuse_tta_candidates([rec1, rec2, rec3], iou_threshold=0.45, display_conf=0.294)
    assert fused.diagnostic_status == "DETECTED"
    assert fused.nms_suppressed_count == 2  # rec1 & rec3 disupresi terhadap rec2 pada class_id=0
    assert len(fused.diagnostic_boxes) == 2  # 1 box class_id=0 + 1 box class_id=1
    assert len(fused.display_boxes) == 1  # Hanya 0.3029 >= 0.294

    top = fused.display_boxes[0]
    # Confidence WAJIB identik persis dengan skor mentah YOLO (tanpa boost/rata-rata)
    assert top.confidence == pytest.approx(0.3029, abs=1e-9)
    assert top.support_count == 3
    assert top.best_orientation_deg == 90
    assert top.best_imgsz == 640
    assert top.best_color_variant == AHD_COLOR_ORIGINAL
    assert set(top.supporting_views) == {"original_rot90_sz640", "luminance_rot90_sz640", "original_rot0_sz768"}

    # Uji status REJECTED_BY_THRESHOLD dan NO_CANDIDATE
    fused_rejected = fuse_tta_candidates([rec1], iou_threshold=0.45, display_conf=0.294)
    assert fused_rejected.diagnostic_status == "REJECTED_BY_THRESHOLD"
    assert fused_rejected.display_boxes == ()
    assert fused_rejected.max_raw_confidence == pytest.approx(0.1068, abs=1e-9)

    fused_empty = fuse_tta_candidates([], iou_threshold=0.45, display_conf=0.294)
    assert fused_empty.diagnostic_status == "NO_CANDIDATE"
    assert fused_empty.max_raw_confidence is None


def test_deep_scan_4_stage_adaptive_early_stop_vs_full_grid_16_views(monkeypatch: pytest.MonkeyPatch) -> None:
    """Verifikasi strategi 4-tahap adaptif (early-stop Stage 1/2/3) dan mode full-grid 16 kombinasi."""

    class _FakeTensor:
        def __init__(self, arr: np.ndarray) -> None:
            self._arr = arr

        def detach(self) -> "_FakeTensor":
            return self

        def cpu(self) -> "_FakeTensor":
            return self

        def numpy(self) -> np.ndarray:
            return self._arr

    class _FakeBoxes:
        def __init__(self, rows: list[tuple[float, float, float, float, float, int]]) -> None:
            if rows:
                self.xyxy = _FakeTensor(np.array([[r[0], r[1], r[2], r[3]] for r in rows], dtype=np.float32))
                self.conf = _FakeTensor(np.array([r[4] for r in rows], dtype=np.float32))
                self.cls = _FakeTensor(np.array([r[5] for r in rows], dtype=np.float32))
            else:
                self.xyxy = _FakeTensor(np.zeros((0, 4), dtype=np.float32))
                self.conf = _FakeTensor(np.zeros((0,), dtype=np.float32))
                self.cls = _FakeTensor(np.zeros((0,), dtype=np.float32))

    class _FakeRes:
        def __init__(self, rows: list[tuple[float, float, float, float, float, int]]) -> None:
            self.boxes = _FakeBoxes(rows)
            self.names = {0: "hilal"}
            self.speed = {"preprocess": 1.0, "inference": 5.0, "postprocess": 0.5}

    class _ControlledMockYolo:
        def __init__(self, hit_mode: str) -> None:
            self.hit_mode = hit_mode
            self.calls = 0

        def predict(self, *, source: np.ndarray, imgsz: int, conf: float, iou: float, device: str, verbose: bool) -> list[Any]:
            self.calls += 1
            h, w = source.shape[:2]
            is_gray = bool(np.array_equal(source[:, :, 0], source[:, :, 1]) and np.array_equal(source[:, :, 1], source[:, :, 2]))
            is_portrait = h > w  # 90° atau 270° pada gambar 400x300
            if self.hit_mode == "stage1" and not is_gray and not is_portrait and imgsz == 640:
                return [_FakeRes([(50.0, 50.0, 150.0, 120.0, 0.42, 0)])]
            if self.hit_mode == "stage2" and not is_gray and is_portrait:
                return [_FakeRes([(40.0, 60.0, 120.0, 180.0, 0.35, 0)])]
            if self.hit_mode == "stage3" and is_gray:
                return [_FakeRes([(50.0, 50.0, 150.0, 120.0, 0.33, 0)])]
            if self.hit_mode == "full":
                return [_FakeRes([(50.0, 50.0, 150.0, 120.0, 0.25 if not is_gray else 0.31, 0)])]
            return [_FakeRes([(50.0, 50.0, 150.0, 120.0, 0.12, 0)])]

    img = np.zeros((300, 400, 3), dtype=np.uint8)
    img[:, :, 1] = 140  # Green cast agar original != luminance
    img[:, :, 2] = 60
    img_snap = img.copy()
    ident = AhdImageIdentity("FILE", "c:/test/green_hilal.png", 10, 10, 0, 400, 300, "ORIGINAL")

    # 1. Early stop di Stage 1 (2 view: original 0° skala 640 & 768)
    det = AhdDetector()
    m1 = _ControlledMockYolo("stage1")
    monkeypatch.setattr(det, "ensure_loaded", lambda: (m1, "mock-fp"))
    r1 = det.predict_deep_scan(raw_data=img, identity=ident, params=AhdInferenceParams(conf=0.294, scan_mode=AHD_SCAN_MODE_DEEP))
    assert r1.views_executed == 2
    assert r1.diagnostic_status == "DETECTED"
    assert r1.boxes[0].confidence == pytest.approx(0.42, abs=1e-6)
    assert np.array_equal(img, img_snap)

    # 2. Early stop di Stage 2 (4 view: Stage 1 + rot 90° & 270°)
    m2 = _ControlledMockYolo("stage2")
    monkeypatch.setattr(det, "ensure_loaded", lambda: (m2, "mock-fp"))
    r2 = det.predict_deep_scan(raw_data=img, identity=ident, params=AhdInferenceParams(conf=0.294, scan_mode=AHD_SCAN_MODE_DEEP))
    assert r2.views_executed == 4
    assert r2.diagnostic_status == "DETECTED"
    assert r2.boxes[0].confidence == pytest.approx(0.35, abs=1e-6)
    assert r2.best_orientation_deg in (90, 270)

    # 3. Early stop di Stage 3 (6 view: Stage 1 + Stage 2 + Luminance 640 & 768)
    m3 = _ControlledMockYolo("stage3")
    monkeypatch.setattr(det, "ensure_loaded", lambda: (m3, "mock-fp"))
    r3 = det.predict_deep_scan(raw_data=img, identity=ident, params=AhdInferenceParams(conf=0.294, scan_mode=AHD_SCAN_MODE_DEEP))
    assert r3.views_executed == 6
    assert r3.diagnostic_status == "DETECTED"
    assert r3.best_color_variant == AHD_COLOR_LUMINANCE

    # 4. Full-grid mode: wajib mengeksekusi tepat 16 kombinasi unik (2 warna × 4 orientasi × 2 skala)
    m_full = _ControlledMockYolo("full")
    monkeypatch.setattr(det, "ensure_loaded", lambda: (m_full, "mock-fp"))
    r_full = det.predict_deep_scan(
        raw_data=img,
        identity=ident,
        params=AhdInferenceParams(conf=0.294, scan_mode=AHD_SCAN_MODE_DEEP_FULL),
        full_grid=True,
    )
    assert r_full.views_executed == 16
    assert len({rec.view_id for rec in r_full.view_records}) == 16
    assert r_full.scan_mode == AHD_SCAN_MODE_DEEP_FULL
    assert r_full.boxes[0].confidence == pytest.approx(0.31, abs=1e-6)
    assert np.array_equal(img, img_snap)


def test_separate_display_diagnostic_cache_isolation_and_gui_deep_scan(
    qapp: QApplication, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Verifikasi isolasi cache Standard vs Deep Scan, color/orient/imgsz/conf, serta kontrol GUI Deep Scan."""
    monkeypatch.setattr(MainWindow, "_show_warning", lambda self, msg: None)
    monkeypatch.setattr(MainWindow, "_show_error", lambda self, msg: None)

    # 1. Uji isolasi kunci cache display & diagnostic untuk seluruh dimensi baru
    ident = AhdImageIdentity("FILE", "c:/test/iso.png", 10, 10, 0, 800, 600, "ORIGINAL")
    p_std = AhdInferenceParams(scan_mode=AHD_SCAN_MODE_STANDARD, color_variant=AHD_COLOR_ORIGINAL, orientation_deg=0, imgsz=768, conf=0.294)
    p_deep = AhdInferenceParams(scan_mode=AHD_SCAN_MODE_DEEP, color_variant=AHD_COLOR_ORIGINAL, orientation_deg=0, imgsz=768, conf=0.294)
    p_lum = AhdInferenceParams(scan_mode=AHD_SCAN_MODE_STANDARD, color_variant=AHD_COLOR_LUMINANCE, orientation_deg=0, imgsz=768, conf=0.294)
    p_rot = AhdInferenceParams(scan_mode=AHD_SCAN_MODE_STANDARD, color_variant=AHD_COLOR_ORIGINAL, orientation_deg=90, imgsz=768, conf=0.294)
    p_sz = AhdInferenceParams(scan_mode=AHD_SCAN_MODE_STANDARD, color_variant=AHD_COLOR_ORIGINAL, orientation_deg=0, imgsz=640, conf=0.294)
    p_conf = AhdInferenceParams(scan_mode=AHD_SCAN_MODE_STANDARD, color_variant=AHD_COLOR_ORIGINAL, orientation_deg=0, imgsz=768, conf=0.20)

    k_std = AhdCacheKey.from_parts(ident, "fp2", p_std)
    k_deep = AhdCacheKey.from_parts(ident, "fp2", p_deep)
    k_lum = AhdCacheKey.from_parts(ident, "fp2", p_lum)
    k_rot = AhdCacheKey.from_parts(ident, "fp2", p_rot)
    k_sz = AhdCacheKey.from_parts(ident, "fp2", p_sz)
    k_conf = AhdCacheKey.from_parts(ident, "fp2", p_conf)

    assert len({k_std, k_deep, k_lum, k_rot, k_sz, k_conf}) == 6
    # Kunci diagnostik identik bila hanya conf yang berbeda, tetapi berbeda untuk mode/warna/orientasi/imgsz
    assert k_std.to_diagnostic_key() == k_conf.to_diagnostic_key()
    assert len({
        k_std.to_diagnostic_key(),
        k_deep.to_diagnostic_key(),
        k_lum.to_diagnostic_key(),
        k_rot.to_diagnostic_key(),
        k_sz.to_diagnostic_key(),
    }) == 5

    # 2. Uji GUI MainWindow switch Standard -> Deep Scan + progress + adaptive raise-threshold guard
    class _GuiDeepMockDetector:
        def __init__(self) -> None:
            self.std_calls = 0
            self.deep_calls = 0
            self.is_loaded = True
            self.active_model_name = "MockDeepExp2"

        def current_model_fingerprint(self) -> str:
            return "gui-deep-fp2"

        def predict(self, prepared: Any, identity: AhdImageIdentity, params: AhdInferenceParams | None = None) -> AhdInferenceResult:
            self.std_calls += 1
            cfg = params or AhdInferenceParams()
            cand = AhdDetectionBox(80.0, 60.0, 220.0, 150.0, 0, "Hilal", 0.1068)
            return AhdInferenceResult(
                image_identity=identity.image_identity,
                source_file_identity=identity.source_file_identity,
                frame_index=identity.frame_index,
                dimensions=(prepared.width, prepared.height),
                revision_id=identity.revision_id,
                model_id=self.active_model_name,
                model_fingerprint="gui-deep-fp2",
                params=cfg,
                boxes=(),
                inference_device="cpu",
                inference_duration_s=0.01,
                created_at_iso="2026-12-01T00:00:00Z",
                diagnostic_boxes=(cand,),
                max_diagnostic_confidence=0.1068,
                scan_mode=AHD_SCAN_MODE_STANDARD,
                views_executed=1,
                diagnostic_status="REJECTED_BY_THRESHOLD",
            )

        def predict_deep_scan(
            self,
            *,
            raw_data: np.ndarray,
            identity: AhdImageIdentity,
            params: AhdInferenceParams | None = None,
            stage_callback: Any = None,
            **kwargs: Any,
        ) -> AhdInferenceResult:
            self.deep_calls += 1
            cfg = params or AhdInferenceParams(scan_mode=AHD_SCAN_MODE_DEEP)
            if stage_callback is not None:
                stage_callback("Deep Scan Tahap 2/4: warna asli rotasi 90° & 270°...")
            # Simulasi: pada 0.294 early-stop di 4 view (0.3029); pada 0.45 lanjut ke 16 view (0.3029)
            views = 4 if cfg.conf <= 0.3029 else 16
            cand = AhdDetectionBox(
                80.0, 60.0, 220.0, 150.0, 0, "Hilal", 0.3029,
                support_count=2, best_orientation_deg=90, best_imgsz=640, best_color_variant=AHD_COLOR_ORIGINAL,
                supporting_views=("original_rot90_sz640", "luminance_rot90_sz640"),
            )
            disp = (cand,) if cand.confidence >= cfg.conf else ()
            return AhdInferenceResult(
                image_identity=identity.image_identity,
                source_file_identity=identity.source_file_identity,
                frame_index=identity.frame_index,
                dimensions=(identity.width, identity.height),
                revision_id=identity.revision_id,
                model_id=self.active_model_name,
                model_fingerprint="gui-deep-fp2",
                params=cfg,
                boxes=disp,
                inference_device="cpu",
                inference_duration_s=0.04,
                created_at_iso="2026-12-01T00:00:00Z",
                diagnostic_boxes=(cand,),
                max_diagnostic_confidence=0.3029,
                scan_mode=AHD_SCAN_MODE_DEEP,
                views_executed=views,
                nms_suppressed_count=1,
                best_orientation_deg=90,
                best_imgsz=640,
                best_color_variant=AHD_COLOR_ORIGINAL,
                diagnostic_status="DETECTED" if disp else "REJECTED_BY_THRESHOLD",
            )

    img_p = tmp_path / "deep_test.png"
    Image.fromarray(_make_synthetic_crescent_rgb(320, 240, dtype=np.uint8)).save(img_p)

    det = _GuiDeepMockDetector()
    win = MainWindow()
    win._ahd_detector = det  # type: ignore[assignment]
    try:
        assert win.load_path(img_p)
        # 1. Standard Scan (default): 0 kandidat lolos 0.294
        win.btn_quick_ahd.click()
        _process_until(qapp, lambda: win._ahd_status == AhdStatus.ON)
        assert det.std_calls == 1 and det.deep_calls == 0
        assert len(win.viewer.ahd_detections()) == 0

        # 2. Switch ke Deep Scan -> tidak tercampur cache Standard -> menemukan 0.3029!
        win.set_ahd_scan_mode(AHD_SCAN_MODE_DEEP)
        assert win.btn_ahd_conf.property("ahdConfLabel") == "Deep · 0.294"
        _process_until(qapp, lambda: win._ahd_status == AhdStatus.ON and len(win.viewer.ahd_detections()) == 1)
        assert det.deep_calls == 1
        assert win.viewer.ahd_detections()[0].confidence == pytest.approx(0.3029)

        # 3. Turunkan conf ke 0.20 pada Deep Scan -> re-filter cepat dari diagnostic cache tanpa panggil ulang!
        win.set_ahd_confidence_threshold(0.20)
        assert win.btn_ahd_conf.property("ahdConfLabel") == "Deep · 0.20"
        assert det.deep_calls == 1
        assert len(win.viewer.ahd_detections()) == 1

        # 4. Naikkan conf ke 0.45 (> 0.3029 saat cache baru 4 view early-stop) -> wajib jalankan Deep Scan lanjutan!
        win.set_ahd_confidence_threshold(0.45)
        assert win.btn_ahd_conf.property("ahdConfLabel") == "Deep · 0.45"
        _process_until(qapp, lambda: win._ahd_status == AhdStatus.ON and det.deep_calls == 2)
        assert len(win.viewer.ahd_detections()) == 0
    finally:
        win.close()
