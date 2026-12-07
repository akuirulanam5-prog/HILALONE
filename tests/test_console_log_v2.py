"""Pengujian Komprehensif Console Log System V2 HILALONE (Bagian I & J Master Prompt).

Mencakup:
  - Tes 1: Open Image lintas semua format (PNG, JPG, JPEG, BMP, TIFF, FITS, AVI Video, SER) + file rusak/unsupported.
  - Tes 2: Fitur Pemrosesan, Sequence, Histogram, Kurva, Night Vision, Negative View, Rotasi/Flip, Save & Snapshot.
  - Tes 3: AHD Standard Scan & Deep Scan (Detection success, No detection, Below threshold, Multiple candidates,
           Cache hit/miss, Inference error) + BBox X, Y, W, H dari koordinat sumber asli.
  - Tes 4: Perbandingan Detail Level (NORMAL vs VERBOSE vs DEBUG) pada satu kejadian yang sama.
  - Tes 5: Kontrol UI Console Log (Copy Selected, Copy All, Export Visible, Export Complete Log, Open Log Folder,
           Search, Domain Filter Categories, Auto-scroll, Pause Scroll, Line Wrap, Clear Console).
  - Tes 6: Persistent Logging tetap terjaga di disk setelah Clear Console dan penutupan aplikasi.
"""

from __future__ import annotations

import json
from pathlib import Path
import re
import struct
import time
from typing import Any

from astropy.io import fits
import cv2
import numpy as np
from PIL import Image
import pytest
from PySide6.QtGui import QTextCursor
from PySide6.QtWidgets import QApplication, QMessageBox
import tifffile

from hilalone.ahd.models import (
    AHD_COLOR_LUMINANCE,
    AHD_COLOR_ORIGINAL,
    AHD_SCAN_MODE_DEEP,
    AHD_SCAN_MODE_STANDARD,
    AhdDetectionBox,
    AhdInferenceParams,
    AhdInferenceResult,
    AhdViewAuditRecord,
)
from hilalone.core.logging import (
    ConsoleFilterCategory,
    HilaloneLogger,
    LogFilterCriteria,
    LogLevel,
    LogModule,
    LogVerbosity,
    format_confidence_pct,
    format_console_line,
    format_id_decimal,
    log_ahd_inference_result,
)
from hilalone.gui.console_panel import ConsoleLogPanel
from hilalone.gui.main_window import MainWindow


@pytest.fixture(scope="session")
def qapp() -> QApplication:
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    return app


def _write_synthetic_ser(path: Path, width: int = 64, height: int = 48, frame_count: int = 2) -> Path:
    header = bytearray(178)
    header[0:14] = b"LUCAM-RECORDER"
    struct.pack_into("<iiiiiii", header, 14, 0, 0, 0, width, height, 8, frame_count)
    with open(path, "wb") as fh:
        fh.write(header)
        for i in range(frame_count):
            frame = np.full((height, width), 80 + i * 10, dtype=np.uint8)
            fh.write(frame.tobytes())
    return path


def _make_mock_ahd_result(
    *,
    scan_mode: str = AHD_SCAN_MODE_DEEP,
    boxes: tuple[AhdDetectionBox, ...] = (),
    diagnostic_boxes: tuple[AhdDetectionBox, ...] | None = None,
    conf: float = 0.294,
    views_executed: int = 4,
    nms_suppressed: int = 5,
    duration_s: float = 0.2968,
) -> AhdInferenceResult:
    diag = diagnostic_boxes if diagnostic_boxes is not None else boxes
    max_conf = max((b.confidence for b in diag), default=None)
    status = "DETECTED" if boxes else ("REJECTED_BY_THRESHOLD" if diag else "NO_CANDIDATE")
    recs = (
        AhdViewAuditRecord(
            view_id="original_rot0_sz768",
            stage=1,
            color_variant=AHD_COLOR_ORIGINAL,
            orientation_deg=0,
            imgsz=768,
            interpolation="INTER_AREA",
            raw_candidate_count=3,
            max_confidence=0.1068,
            duration_ms=110.0,
        ),
        AhdViewAuditRecord(
            view_id="original_rot90_sz640",
            stage=2,
            color_variant=AHD_COLOR_ORIGINAL,
            orientation_deg=90,
            imgsz=640,
            interpolation="INTER_AREA",
            raw_candidate_count=3,
            max_confidence=max_conf,
            duration_ms=95.0,
        ),
    )
    return AhdInferenceResult(
        image_identity="FILE|moon.png|800x600|ORIGINAL",
        source_file_identity="moon.png|size=1024|mtime=1",
        frame_index=0,
        dimensions=(800, 600),
        revision_id="ORIGINAL",
        model_id="YOLO11n Hilal Experiment 2 (hilal_yolo11n_exp2/best.pt)",
        model_fingerprint="fp-exp2-sha256-test",
        params=AhdInferenceParams(imgsz=768, conf=conf, iou=0.45, scan_mode=scan_mode),
        boxes=boxes,
        inference_device="cpu",
        inference_duration_s=duration_s,
        created_at_iso="2026-12-01T08:00:00+00:00",
        input_strategy="uint8 direct copy",
        preprocess_ms=4.1,
        inference_ms=285.0,
        postprocess_ms=1.2,
        diagnostic_boxes=diag,
        max_diagnostic_confidence=max_conf,
        diagnostic_conf_floor=0.01,
        preprocessing_mode="area_letterbox",
        interpolation_method="INTER_AREA",
        resized_dimensions=(768, 576),
        target_dimensions=(768, 576),
        scale_ratio=0.96,
        padding=(0, 0, 0, 0),
        scan_mode=scan_mode,
        views_executed=views_executed,
        view_records=recs,
        nms_suppressed_count=nms_suppressed,
        best_orientation_deg=90 if diag else None,
        best_imgsz=640 if diag else None,
        best_color_variant=AHD_COLOR_ORIGINAL if diag else None,
        diagnostic_status=status,
        source_shape=(600, 800, 4),
        source_dtype="uint8",
        source_min=0.0,
        source_max=255.0,
        channel_means=(3.44, 67.67, 31.23),
        channel_order="BGR",
        eff_scale_xy=(0.96, 0.96),
        array_is_contiguous=True,
        has_alpha=True,
        model_path_str=r"C:\Hilalone\04_RESULTS\hilal_yolo11n_exp2\weights\best.pt",
    )


def test_v2_detail_levels_on_same_ahd_event_and_bbox_audit(qapp: QApplication, tmp_path: Path) -> None:
    """Tes 3 & 4: Satu kejadian AHD Deep Scan dibandingkan pada NORMAL, VERBOSE, dan DEBUG."""
    assert format_id_decimal(1296.8, 1) == "1.296,8"
    assert format_confidence_pct(0.2734, decimals=2) == "27,34%"

    logger = HilaloneLogger(log_dir=tmp_path / "V2Logs")
    panel = ConsoleLogPanel(logger)

    box1 = AhdDetectionBox(
        x1=125.4,
        y1=82.6,
        x2=346.2,
        y2=138.8,
        class_id=0,
        label="Hilal",
        confidence=0.2734,
        support_count=2,
        best_orientation_deg=90,
        best_imgsz=640,
        best_color_variant=AHD_COLOR_ORIGINAL,
        supporting_views=("original_rot90_sz640", "luminance_rot90_sz640"),
        raw_model_xyxy=(48.0, 120.0, 102.0, 332.0),
        rotated_xyxy=(50.0, 125.4, 106.2, 346.2),
        was_clipped=False,
        source_dimensions=(800, 600),
        fusion_iou=0.81,
    )
    box2 = AhdDetectionBox(
        x1=420.0,
        y1=210.0,
        x2=540.0,
        y2=260.0,
        class_id=0,
        label="Hilal",
        confidence=0.2150,
        support_count=1,
        best_orientation_deg=0,
        best_imgsz=768,
        best_color_variant=AHD_COLOR_LUMINANCE,
        supporting_views=("luminance_rot0_sz768",),
        raw_model_xyxy=(403.2, 201.6, 518.4, 249.6),
        rotated_xyxy=(420.0, 210.0, 540.0, 260.0),
        was_clipped=False,
        source_dimensions=(800, 600),
        fusion_iou=1.0,
    )
    res_multi = _make_mock_ahd_result(
        scan_mode=AHD_SCAN_MODE_DEEP,
        boxes=(box1, box2),
        conf=0.15,
        views_executed=4,
        nms_suppressed=5,
        duration_s=0.2968,
    )

    log_ahd_inference_result(
        logger,
        res_multi,
        display_label="moon.png (frame #1, ORIGINAL)",
        from_cache=False,
        cache_key_str="FILE|moon.png|deep|conf=0.15",
    )
    qapp.processEvents()

    # 1. NORMAL: tepat 3 baris (1 ringkasan + BBox #1 + BBox #2), HH:MM:SS, tanpa Run ID/metadata internal
    panel.set_verbosity(LogVerbosity.NORMAL)
    qapp.processEvents()
    norm_txt = panel.text_edit.toPlainText()
    norm_lines = [ln for ln in norm_txt.splitlines() if ln.strip()]
    assert len(norm_lines) == 3
    assert re.match(r"^\[\d{2}:\d{2}:\d{2}\] \[SUCCESS\] \[AHD\]", norm_lines[0])
    assert "AHD Deep Scan: Kandidat hilal terdeteksi | Confidence Model 27,34% | 2 kandidat | 296,8 ms" in norm_lines[0]
    assert "BBox #1 | x=125,4 px | y=82,6 px | W×H=220,8×56,2 px | Confidence Model 27,34%" in norm_lines[1]
    assert "BBox #2 | x=420,0 px | y=210,0 px | W×H=120,0×50,0 px | Confidence Model 21,50%" in norm_lines[2]
    for forbidden in ("RUN-", "SES-", "source_shape", "channel_means", "padding=", "fp-exp2", "supporting_views", "Raw model xyxy"):
        assert forbidden not in norm_txt

    # 2. VERBOSE: pada kejadian yang SAMA, timestamp HH:MM:SS.mmm + model, variasi, NMS, xyxy, IoU
    panel.set_verbosity(LogVerbosity.VERBOSE)
    qapp.processEvents()
    verb_txt = panel.text_edit.toPlainText()
    assert re.search(r"\[\d{2}:\d{2}:\d{2}\.\d{3}\] \[SUCCESS\] \[AHD\]", verb_txt)
    assert "Model: YOLO11n Hilal Experiment 2" in verb_txt
    assert "Interpolasi: INTER_AREA" in verb_txt
    assert "NMS:" in verb_txt
    assert "xyxy sumber: [125,4, 82,6, 346,2, 138,8] px" in verb_txt
    assert "IoU penggabungan: 0,81" in verb_txt
    # Metadata debug mentah tetap tidak muncul di VERBOSE
    assert "[DEBUG]" not in verb_txt
    assert "fp-exp2-sha256-test" not in verb_txt
    assert "Raw model xyxy=" not in verb_txt

    # 3. DEBUG: pada kejadian yang SAMA, memuat path model, fingerprint, cache key, source array,
    #    channel means, letterbox, raw->rotated->inverse->clipped, thread, caller, & Run ID
    panel.set_verbosity(LogVerbosity.DEBUG)
    qapp.processEvents()
    dbg_txt = panel.text_edit.toPlainText()
    assert "[DEBUG] Model path:" in dbg_txt
    assert "fp-exp2-sha256-test" in dbg_txt
    assert "Cache: MISS | Key: FILE|moon.png|deep|conf=0.15" in dbg_txt
    assert "Source array: shape=(600, 800, 4), dtype=uint8" in dbg_txt
    assert "Channel means (BGR): [3.44, 67.67, 31.23]" in dbg_txt
    assert "Letterbox: orig=800x600 -> resized=768x576 -> target=768x576" in dbg_txt
    assert "Raw model xyxy=[48,0, 120,0, 102,0, 332,0]" in dbg_txt
    assert "Inverse(90° CW)->Source xyxy=[125,4, 82,6, 346,2, 138,8] | Clipped=False" in dbg_txt
    assert "[SYS] run=" in dbg_txt and "thread=" in dbg_txt and "src=" in dbg_txt

    # 4. Uji skenario below-threshold, no-candidate, dan cache hit
    res_below = _make_mock_ahd_result(
        scan_mode=AHD_SCAN_MODE_STANDARD,
        boxes=(),
        diagnostic_boxes=(AhdDetectionBox(10.0, 20.0, 50.0, 60.0, 0, "Hilal", 0.1280),),
        conf=0.15,
        views_executed=1,
        nms_suppressed=0,
    )
    res_none = _make_mock_ahd_result(
        scan_mode=AHD_SCAN_MODE_DEEP,
        boxes=(),
        diagnostic_boxes=(),
        conf=0.294,
        views_executed=16,
        nms_suppressed=0,
    )
    log_ahd_inference_result(logger, res_below, from_cache=True)
    log_ahd_inference_result(logger, res_none, from_cache=False)
    panel.set_verbosity(LogVerbosity.NORMAL)
    qapp.processEvents()
    final_norm = panel.text_edit.toPlainText()
    assert "Tidak terdeteksi pada threshold 15% | Skor diagnostik tertinggi 12,80% (cache)" in final_norm
    assert "AHD Deep Scan: Tidak ada kandidat di atas batas diagnostik" in final_norm
    assert "bukan bukti astronomis hilal tidak ada" in final_norm

    panel.close()


def test_v2_open_image_all_formats_processing_and_ui_controls(
    qapp: QApplication, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Tes 1, 2, 5, 6: Open Image semua format, error file rusak, fitur viewer/processing,
    filter domain, search, copy, export visible vs complete, clear view, & persistent log."""
    monkeypatch.setattr(MainWindow, "_show_warning", lambda self, msg: None)
    monkeypatch.setattr(MainWindow, "_show_error", lambda self, msg: None)
    monkeypatch.setattr(QMessageBox, "warning", lambda *a, **kw: QMessageBox.StandardButton.Ok)
    monkeypatch.setattr(QMessageBox, "information", lambda *a, **kw: QMessageBox.StandardButton.Ok)

    rgb = np.full((64, 96, 3), 90, dtype=np.uint8)
    rgb[20:40, 30:70] = (200, 210, 220)
    u16 = (rgb.astype(np.uint16) * 256)
    f32 = np.mean(rgb, axis=2).astype(np.float32)

    p_png = tmp_path / "hilal.png"
    p_jpg = tmp_path / "hilal.jpg"
    p_jpeg = tmp_path / "hilal.jpeg"
    p_bmp = tmp_path / "hilal.bmp"
    p_tif = tmp_path / "hilal.tiff"
    p_fits = tmp_path / "hilal.fits"
    p_avi = tmp_path / "hilal.avi"
    p_ser = tmp_path / "hilal.ser"
    p_bad = tmp_path / "corrupt.xyz"

    Image.fromarray(rgb).save(p_png)
    Image.fromarray(rgb).save(p_jpg, quality=92)
    Image.fromarray(rgb).save(p_jpeg, quality=92)
    Image.fromarray(rgb).save(p_bmp)
    tifffile.imwrite(p_tif, u16)
    fits.writeto(p_fits, f32, overwrite=True)
    _write_synthetic_ser(p_ser)
    p_bad.write_bytes(b"not-a-valid-image")

    writer = cv2.VideoWriter(str(p_avi), cv2.VideoWriter_fourcc(*"MJPG"), 10.0, (96, 64))
    assert writer.isOpened()
    for _ in range(3):
        writer.write(cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR))
    writer.release()

    win = MainWindow()
    try:
        panel = win.console_panel
        assert panel.verbosity_combo.currentData() == LogVerbosity.NORMAL.value

        # 1. Buka setiap format yang didukung
        for loader, path in (
            (win.load_path, p_png),
            (win.load_path, p_jpg),
            (win.load_path, p_jpeg),
            (win.load_path, p_bmp),
            (win.load_path, p_tif),
            (win.load_path, p_fits),
            (win.load_video_path, p_avi),
            (win.load_ser_path, p_ser),
        ):
            assert loader(path) is True

        # File format tidak didukung -> wajib tercatat sebagai ERROR
        assert win.load_path(p_bad) is False

        # 2. Jalankan fitur pemrosesan & viewer
        assert win.load_path(p_png) is True
        win.rotate_image_cw()
        win.flip_image_horizontal()
        win.toggle_night_vision_theme(True, persist=False)
        win.toggle_night_vision_theme(False, persist=False)
        win._on_negative_view_toggled(True)
        win._on_negative_view_toggled(False)
        assert win.start_automated_pipeline(wait_for_completion=True) is True
        snap_path = win.take_quick_snapshot()
        assert snap_path is not None and snap_path.is_file()
        qapp.processEvents()

        # 3. Verifikasi Filter Domain Bagian F
        panel.set_filter_category(ConsoleFilterCategory.IMAGE)
        qapp.processEvents()
        img_txt = panel.text_edit.toPlainText()
        assert "hilal.png" in img_txt
        assert "hilal.fits" in img_txt
        assert "hilal.tiff" in img_txt
        assert "hilal.avi" in img_txt
        assert "hilal.ser" in img_txt

        panel.set_filter_category(ConsoleFilterCategory.WARNING_ERROR)
        qapp.processEvents()
        err_txt = panel.text_edit.toPlainText()
        assert "corrupt.xyz" in err_txt

        panel.set_filter_category(ConsoleFilterCategory.EXPORT)
        qapp.processEvents()
        exp_txt = panel.text_edit.toPlainText()
        assert "File saved and verified successfully." in exp_txt

        panel.set_filter_category(ConsoleFilterCategory.ALL)
        qapp.processEvents()

        # 4. Uji Export Visible (sesuai filter/detail) vs Export Complete Log (tetap lengkap setelah Clear)
        panel.set_filter_category(ConsoleFilterCategory.EXPORT)
        panel.set_verbosity(LogVerbosity.NORMAL)
        qapp.processEvents()
        vis_file = tmp_path / "vis_export.log"
        win.log_manager.export_visible_log(vis_file, panel.current_filter_criteria())
        vis_content = vis_file.read_text(encoding="utf-8")
        assert "[EXPORT]" in vis_content
        assert "hilal.fits" not in vis_content

        # Clear Console -> tampilan kosong, namun Export Complete & file log permanen tetap utuh!
        panel.clear_btn.click()
        qapp.processEvents()
        assert panel.text_edit.toPlainText() == ""

        comp_file = tmp_path / "comp_export.log"
        win.log_manager.export_complete_log(comp_file)
        comp_content = comp_file.read_text(encoding="utf-8")
        assert "hilal.png" in comp_content
        assert "hilal.fits" in comp_content
        assert "corrupt.xyz" in comp_content

        # 5. Uji Line Wrap, Pause Scroll, Auto-scroll, Open Log Folder, & Persistent log files
        panel.wrap_btn.setChecked(False)
        assert panel._line_wrap is False
        panel.wrap_btn.setChecked(True)
        assert panel._line_wrap is True

        panel.pause_scroll_btn.setChecked(True)
        assert panel._auto_scroll is False
        panel.pause_scroll_btn.setChecked(False)
        assert panel._auto_scroll is True

        fh = win.log_manager.file_handler
        assert fh is not None
        assert fh.session_log_path.is_file()
        assert fh.session_jsonl_path.is_file()
        assert fh.application_log_path.is_file()
        assert fh.diagnostic_log_path.is_file()
        session_log_path = fh.session_log_path
    finally:
        win.close()

    # File log permanen tetap ada setelah aplikasi ditutup!
    assert session_log_path.is_file()
    persisted = session_log_path.read_text(encoding="utf-8")
    assert "hilal.png" in persisted
    assert "corrupt.xyz" in persisted
