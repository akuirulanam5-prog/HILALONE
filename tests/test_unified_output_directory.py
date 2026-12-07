"""Pengujian unit lengkap (Test A–I) untuk HILALONE Unified Output Directory System."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
import threading

import pytest

from hilalone.core.logging import LogManager, LogModule
from hilalone.core.storage import (
    SourceDirectoryManager,
    StoragePermissionError,
    atomic_write_bytes,
    atomic_write_text,
    build_output_filename,
    get_source_directory_manager,
    reset_source_directory_manager,
    resolve_collision_path,
    resolve_source_context,
    sanitize_filename_component,
    validate_output_directory,
)


@pytest.fixture(autouse=True)
def _isolate_storage_manager():
    """Memastikan setiap tes memakai instance SourceDirectoryManager yang bersih."""
    reset_source_directory_manager()
    yield
    reset_source_directory_manager()


# ------------------------------------------------------------------ Test A: Single Image
def test_a_single_image_unified_outputs(tmp_path: Path) -> None:
    obs_dir = tmp_path / "Observasi_2026"
    obs_dir.mkdir()
    img_path = obs_dir / "hilal_syawal.fits"
    img_path.write_bytes(b"FAKE_FITS")

    mgr = get_source_directory_manager()
    ctx = mgr.set_active_source(img_path)
    assert ctx.source_directory == obs_dir
    assert ctx.source_stem == "hilal_syawal"

    ts = datetime(2026, 12, 7, 15, 45, 0)
    hist_png = mgr.get_export_path("histogram", "png", timestamp=ts)
    hist_csv = mgr.get_export_path("histogram_data", "csv", timestamp=ts)
    snap_png = mgr.get_export_path("snapshot", "png", timestamp=ts)
    proc_tif = mgr.get_export_path("processed", "tif", timestamp=ts)
    log_path = mgr.get_session_log_path()

    assert hist_png == obs_dir / "hilal_syawal_histogram_20261207_154500.png"
    assert hist_csv == obs_dir / "hilal_syawal_histogram_data_20261207_154500.csv"
    assert snap_png == obs_dir / "hilal_syawal_snapshot_20261207_154500.png"
    assert proc_tif == obs_dir / "hilal_syawal_processed_20261207_154500.tif"
    assert log_path is not None and log_path.parent == obs_dir
    assert log_path.name.startswith("hilal_syawal_HILALONE_Log_")


# ------------------------------------------------------------------ Test B: Video
def test_b_video_source_directory_resolution(tmp_path: Path) -> None:
    vid_dir = tmp_path / "Video_Observasi"
    vid_dir.mkdir()
    vid_path = vid_dir / "moon.avi"
    vid_path.write_bytes(b"RIFF_AVI")

    mgr = get_source_directory_manager()
    mgr.set_active_source(vid_path)
    ts = datetime(2026, 12, 7, 15, 45, 0)

    assert mgr.get_default_output_directory() == vid_dir
    assert mgr.get_export_path("snapshot", "png", timestamp=ts).parent == vid_dir
    assert mgr.get_export_path("histogram", "png", timestamp=ts).parent == vid_dir
    assert mgr.get_export_path("AHD_detection", "png", timestamp=ts) == vid_dir / "moon_AHD_detection_20261207_154500.png"
    assert mgr.get_export_path("phase1_photometry", "csv", timestamp=ts).parent == vid_dir
    assert mgr.get_session_log_path() is not None
    assert mgr.get_session_log_path().parent == vid_dir


# ------------------------------------------------------------------ Test C: Multiple Images
def test_c_multiple_images_same_and_different_folders(tmp_path: Path) -> None:
    # 1. Satu folder yang sama
    same_dir = tmp_path / "batch_same"
    same_dir.mkdir()
    f1 = same_dir / "frame_01.png"
    f2 = same_dir / "frame_02.png"
    f1.write_bytes(b"1")
    f2.write_bytes(b"2")

    ctx_same = resolve_source_context([f1, f2])
    assert ctx_same.source_directory == same_dir
    assert ctx_same.is_multi_folder is False
    assert ctx_same.needs_user_directory_choice is False

    # 2. Dua subfolder di bawah parent observasi yang sama
    parent_obs = tmp_path / "obs_parent"
    sub_a = parent_obs / "cam_a"
    sub_b = parent_obs / "cam_b"
    sub_a.mkdir(parents=True)
    sub_b.mkdir(parents=True)
    fa = sub_a / "a.png"
    fb = sub_b / "b.png"
    fa.write_bytes(b"a")
    fb.write_bytes(b"b")

    ctx_multi = resolve_source_context([fa, fb])
    assert ctx_multi.is_multi_folder is True
    assert ctx_multi.source_directory == parent_obs
    assert ctx_multi.needs_user_directory_choice is False

    # 3. Lintas drive (Windows) -> tidak boleh memilih root drive, harus minta pilihan user
    ctx_cross = resolve_source_context([Path("C:/FolderA/a.png"), Path("D:/FolderB/b.png")])
    assert ctx_cross.is_multi_folder is True
    assert ctx_cross.source_directory is None
    assert ctx_cross.needs_user_directory_choice is True


# ------------------------------------------------------------------ Test D: Change Source & Worker Snapshot
def test_d_change_source_preserves_worker_context_and_old_log(tmp_path: Path) -> None:
    dir_a = tmp_path / "Folder_A"
    dir_b = tmp_path / "Folder_B"
    dir_a.mkdir()
    dir_b.mkdir()
    img_a = dir_a / "hilal_a.png"
    img_b = dir_b / "hilal_b.png"
    img_a.write_bytes(b"A")
    img_b.write_bytes(b"B")

    mgr = get_source_directory_manager()
    mgr.set_active_source(img_a)
    worker_ctx_a = mgr.get_active_context()
    log_a = mgr.get_session_log_path()
    assert log_a is not None and log_a.parent == dir_a
    mgr.session_log.append_line("[INFO] Proses A dimulai")

    # Pindah sumber ke Folder_B sementara worker A masih berjalan
    mgr.switch_active_source(img_b)
    log_b = mgr.get_session_log_path()
    assert mgr.get_default_output_directory() == dir_b
    assert log_b is not None and log_b.parent == dir_b
    mgr.session_log.append_line("[INFO] Sumber B dibuka")

    # Worker A tetap menyimpan ke Folder_A memakai snapshot SourceContext-nya
    worker_a_out = mgr.get_export_path("processed", "tif", source_context=worker_ctx_a)
    assert worker_a_out.parent == dir_a
    assert worker_a_out.name.startswith("hilal_a_processed_")

    # Log lama di Folder_A tetap utuh (tidak dipindahkan ke Folder_B)
    assert log_a.exists()
    assert "Proses A dimulai" in log_a.read_text(encoding="utf-8")
    assert "Sumber B dibuka" in log_b.read_text(encoding="utf-8")


# ------------------------------------------------------------------ Test E: Save Dialog Initial Paths (GUI)
def test_e_save_dialog_initial_paths_match_source(tmp_path: Path, qapp) -> None:
    from hilalone.gui.main_window import MainWindow

    obs_dir = tmp_path / "Obs_Dialog"
    obs_dir.mkdir()
    src = obs_dir / "moon_test.png"
    src.write_bytes(b"PNG")

    w = MainWindow()
    try:
        w._sync_active_source_storage(src)
        assert w.storage_manager.get_default_output_directory() == obs_dir
        assert w.log_manager.resolve_export_directory(emit_fallback_log=False) == obs_dir
        assert w.act_open_source_folder.isEnabled() is True

        # Simulasi semua ekspor: nama & direktori langsung di obs_dir
        for kind, ext in [
            ("snapshot", "png"),
            ("histogram", "png"),
            ("histogram_data", "csv"),
            ("phase1_photometry", "csv"),
            ("phase2_morphometry", "json"),
            ("phase3_geometry", "json"),
        ]:
            out = w.storage_manager.get_export_path(kind, ext)
            assert out.parent == obs_dir
            assert out.name.startswith(f"moon_test_{kind}_")
    finally:
        w.close()


# ------------------------------------------------------------------ Test F: Collision & Atomic Write & Source Guard
def test_f_filename_collision_and_source_protection(tmp_path: Path) -> None:
    src = tmp_path / "moon.png"
    src.write_bytes(b"ORIGINAL_SOURCE_BYTES")

    # 1. Collision auto-suffix _001, _002
    p1 = atomic_write_text(tmp_path / "moon_snapshot.png", "first", allow_overwrite=False, source_paths=[src])
    p2 = atomic_write_text(tmp_path / "moon_snapshot.png", "second", allow_overwrite=False, source_paths=[src])
    p3 = atomic_write_text(tmp_path / "moon_snapshot.png", "third", allow_overwrite=False, source_paths=[src])
    assert p1.name == "moon_snapshot.png"
    assert p2.name == "moon_snapshot_001.png"
    assert p3.name == "moon_snapshot_002.png"
    assert p1.read_text(encoding="utf-8") == "first"
    assert p2.read_text(encoding="utf-8") == "second"
    assert p3.read_text(encoding="utf-8") == "third"

    # 2. Menimpa file sumber dengan allow_overwrite=True HARUS ditolak
    with pytest.raises(StoragePermissionError):
        atomic_write_bytes(src, b"CORRUPTED", allow_overwrite=True, source_paths=[src])
    assert src.read_bytes() == b"ORIGINAL_SOURCE_BYTES"

    # 3. Tidak ada file .tmp tertinggal
    assert list(tmp_path.glob("*.tmp")) == []

    # 4. Sanitasi nama berkas karakter Windows terlarang
    assert sanitize_filename_component('hilal:2026*?"<>|') == "hilal_2026"
    assert sanitize_filename_component("CON") == "CON_file"


# ------------------------------------------------------------------ Test G: Permission & Invalid Directory
def test_g_permission_and_invalid_directory_handling(tmp_path: Path, monkeypatch) -> None:
    missing = tmp_path / "tidak_ada_drive_putus"
    ok, msg = validate_output_directory(missing)
    assert ok is False
    assert "tidak ditemukan" in msg.lower()

    not_a_dir = tmp_path / "berkas.txt"
    not_a_dir.write_text("hi", encoding="utf-8")
    ok2, msg2 = validate_output_directory(not_a_dir)
    assert ok2 is False
    assert "bukan merupakan folder" in msg2.lower()

    # Simulasi read-only / permission denied
    ro_dir = tmp_path / "readonly_dir"
    ro_dir.mkdir()
    import tempfile as _tf

    def _deny(*args, **kwargs):
        raise PermissionError("Access denied")

    monkeypatch.setattr(_tf, "mkstemp", _deny)
    ok3, msg3 = validate_output_directory(ro_dir)
    assert ok3 is False
    assert "izin ditolak" in msg3.lower()
    with pytest.raises(StoragePermissionError):
        atomic_write_text(ro_dir / "out.txt", "data")


# ------------------------------------------------------------------ Test H: Automatic Session Log & Thread Safety
def test_h_automatic_session_log_startup_buffer_and_thread_safety(tmp_path: Path) -> None:
    mgr = get_source_directory_manager()
    logger = LogManager(enable_file_logging=False)

    # Sebelum ada sumber: startup log dibuffer di memori, tidak membuat file sembarangan
    logger.info(LogModule.SYSTEM, "Startup entry 1")
    logger.info(LogModule.SYSTEM, "Startup entry 2")
    assert mgr.get_session_log_path() is None
    assert mgr.session_log.buffered_count >= 2

    # Saat sumber pertama dibuka: buffer disalin TEPAT SATU KALI ke folder sumber
    obs_dir = tmp_path / "Obs_Log"
    obs_dir.mkdir()
    src = obs_dir / "hilal_log_test.fits"
    src.write_bytes(b"FITS")
    mgr.set_active_source(src)

    log_path = mgr.get_session_log_path()
    assert log_path is not None and log_path.exists()
    assert log_path.parent == obs_dir

    # Penulisan paralel dari 4 thread worker
    def _worker(tid: int) -> None:
        for k in range(10):
            logger.info(LogModule.STACKING, f"Worker-{tid} step-{k}")

    threads = [threading.Thread(target=_worker, args=(i,)) for i in range(4)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    content = log_path.read_text(encoding="utf-8")
    # Pastikan startup buffer tidak duplikat (masing-masing muncul tepat 1 kali)
    assert content.count("Startup entry 1") == 1
    assert content.count("Startup entry 2") == 1
    # Pastikan semua 40 baris worker tercatat tanpa hilang/korup
    for i in range(4):
        for k in range(10):
            assert f"Worker-{i} step-{k}" in content

    # Uji fallback bila aplikasi ditutup tanpa pernah membuka sumber
    fresh_mgr = SourceDirectoryManager()
    fresh_mgr.session_log.append_line("[INFO] Startup tanpa gambar")
    fb_dir = tmp_path / "AppData_Fallback"
    fb_path = fresh_mgr.session_log.flush_startup_fallback(fb_dir)
    assert fb_path is not None and fb_path.exists()
    assert "Startup tanpa gambar" in fb_path.read_text(encoding="utf-8")
