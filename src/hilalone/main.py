"""Titik masuk aplikasi HILALONE: menyiapkan Qt, diagnostik, profiling startup, dan menampilkan jendela utama."""

import time

_T_PROCESS_START = time.perf_counter()

import faulthandler
import logging
import os
from pathlib import Path
import sys
import traceback

from PySide6.QtCore import QSettings, QTimer
from PySide6.QtWidgets import QApplication

from hilalone import APP_NAME, __version__
from hilalone.gui.resources import get_user_config_path, get_user_log_dir

_T_FIRST_IMPORT_DONE = time.perf_counter()


def _setup_windows_app_id() -> None:
    """Mengatur Application User Model ID khusus Windows.

    Langkah ini memastikan Windows menampilkan ikon aplikasi resmi pada taskbar
    dan Alt+Tab, alih-alih mengelompokkannya di bawah ikon Python generic.
    """
    if sys.platform == "win32":
        try:
            import ctypes

            app_id = "hilalone.hilalone.desktop.1.0"
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(app_id)
        except Exception:
            # Lewati tanpa menghentikan startup bila OS tidak mendukung
            pass


def _enable_diagnostic_console() -> None:
    """Membuka console Windows khusus untuk mode diagnostik executable windowed."""
    if sys.platform != "win32":
        return
    try:
        import ctypes

        if sys.stdout is None or sys.stderr is None:
            kernel32 = ctypes.windll.kernel32
            if not kernel32.AttachConsole(-1):
                kernel32.AllocConsole()
            if sys.stdout is None:
                sys.stdout = open("CONOUT$", "w", encoding="utf-8", buffering=1)
            if sys.stderr is None:
                sys.stderr = open("CONOUT$", "w", encoding="utf-8", buffering=1)
    except Exception:
        pass


def _setup_logging_and_crash_hooks(diagnostic_mode: bool = False) -> Path | None:
    """Mengonfigurasi log runtime & crash handler di folder data pengguna Windows (`%LOCALAPPDATA%\\HILALONE\\Logs`)."""
    log_dir: Path | None = None
    try:
        log_dir = get_user_log_dir()
        app_log_dir = log_dir / "application"
        diag_log_dir = log_dir / "diagnostics"
        app_log_dir.mkdir(parents=True, exist_ok=True)
        diag_log_dir.mkdir(parents=True, exist_ok=True)

        runtime_log = app_log_dir / "application_latest.log"
        crash_log = diag_log_dir / "crash.log"

        handlers: list[logging.Handler] = [
            logging.FileHandler(runtime_log, mode="a", encoding="utf-8"),
        ]
        if diagnostic_mode or sys.stderr is not None:
            handlers.append(logging.StreamHandler(sys.stderr))

        logging.basicConfig(
            level=logging.DEBUG if diagnostic_mode else logging.INFO,
            format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
            handlers=handlers,
            force=True,
        )

        # Tangkap fatal crash level C / PySide jika terjadi saat frozen
        try:
            fh = open(crash_log, "a", encoding="utf-8")
            faulthandler.enable(file=fh, all_threads=False)
        except Exception:
            pass

        def _excepthook(exc_type: type[BaseException], exc_val: BaseException, exc_tb: object) -> None:
            tb_text = "".join(traceback.format_exception(exc_type, exc_val, exc_tb))
            logging.critical("Uncaught exception:\n%s", tb_text)
            try:
                from hilalone.core.logging import LogModule, get_logger

                get_logger().critical(
                    LogModule.ERROR,
                    f"Unhandled exception: {exc_type.__name__}: {exc_val}",
                    exc=exc_val,
                )
            except Exception:
                pass
            try:
                with open(crash_log, "a", encoding="utf-8") as cf:
                    cf.write("\n=== HILALONE UNCAUGHT EXCEPTION ===\n")
                    cf.write(tb_text)
            except Exception:
                pass
            if sys.__excepthook__ is not None:
                sys.__excepthook__(exc_type, exc_val, exc_tb)

        sys.excepthook = _excepthook
    except Exception:
        pass
    return log_dir


def _read_initial_night_vision_pref() -> bool:
    """Membaca preferensi tema Night Vision secara ringan sebelum stylesheet awal diterapkan."""
    if "PYTEST_CURRENT_TEST" in os.environ:
        return False
    try:
        cfg = get_user_config_path()
        if not cfg.exists():
            return False
        settings = QSettings(str(cfg), QSettings.Format.IniFormat)
        raw = settings.value("ui/night_vision", False)
        if isinstance(raw, bool):
            return raw
        return str(raw).strip().lower() in {"1", "true", "yes", "on"}
    except Exception:
        return False


def main() -> int:
    """Menjalankan aplikasi dan mengembalikan kode keluar (0 = normal)."""
    diagnostic_mode = (
        "--diagnostic" in sys.argv
        or "--console" in sys.argv
        or os.environ.get("HILALONE_DIAGNOSTIC") == "1"
    )
    if diagnostic_mode:
        _enable_diagnostic_console()

    _setup_logging_and_crash_hooks(diagnostic_mode=diagnostic_mode)
    _setup_windows_app_id()
    logging.info("Memulai %s v%s (frozen=%s)", APP_NAME, __version__, hasattr(sys, "_MEIPASS"))
    logging.info("[STARTUP] 1. Process start: 0.000 s")
    logging.info("[STARTUP] 2. First Python import: %.3f s", _T_FIRST_IMPORT_DONE - _T_PROCESS_START)

    try:
        from hilalone.gui.resources import get_app_icon
        from hilalone.gui.styles import ThemeMode, get_theme_stylesheet

        qt_args = [arg for arg in sys.argv if arg not in {"--diagnostic", "--console"}]
        app = QApplication(qt_args)
        app.setApplicationName(APP_NAME)
        app.setApplicationVersion(__version__)
        t_qapp = time.perf_counter()
        logging.info("[STARTUP] 3. QApplication created: %.3f s", t_qapp - _T_PROCESS_START)

        initial_night_vision = _read_initial_night_vision_pref()
        t_cfg = time.perf_counter()
        logging.info("[STARTUP] 4. Settings loaded: %.3f s", t_cfg - _T_PROCESS_START)

        theme_mode = ThemeMode.NIGHT_VISION_RED if initial_night_vision else ThemeMode.STANDARD_DARK
        # Set QPalette gelap di tingkat QApplication agar native HWND Windows tidak pernah flash putih
        from PySide6.QtGui import QColor, QPalette

        app_pal = app.palette()
        bg_hex = "#0d0404" if initial_night_vision else "#080c14"
        app_pal.setColor(QPalette.ColorRole.Window, QColor(bg_hex))
        app_pal.setColor(QPalette.ColorRole.Base, QColor(bg_hex))
        app.setPalette(app_pal)
        # Pasang ikon resmi pada tingkat QApplication (mempengaruhi dialog dan taskbar)
        app_icon = get_app_icon(night_vision=initial_night_vision)
        if not app_icon.isNull():
            app.setWindowIcon(app_icon)
        t_theme = time.perf_counter()
        logging.info("[STARTUP] 5. ThemeManager initialized: %.3f s", t_theme - _T_PROCESS_START)

        if "--bundle-verify" in sys.argv:
            app.setStyleSheet(get_theme_stylesheet(theme_mode))
            idx = sys.argv.index("--bundle-verify")
            target = Path(sys.argv[idx + 1]) if idx + 1 < len(sys.argv) else Path.cwd() / "bundle_verify_out"
            from hilalone._bundle_verify import run_bundle_verification

            return run_bundle_verification(target, app)

        from hilalone.gui.main_window import MainWindow

        window = MainWindow(startup_t0=_T_PROCESS_START)
        # Terapkan global stylesheet satu kali setelah pohon widget selesai dibangun (menghindari 2x QSS polish ~600ms)
        app.setStyleSheet(get_theme_stylesheet(theme_mode))
        t_constructed = time.perf_counter()
        logging.info("[STARTUP] 6. MainWindow constructed: %.3f s", t_constructed - _T_PROCESS_START)

        # Aktifkan Windows DWM Dark Mode, samakan title bar & Win32 brush gelap, lalu cloak DWM
        # sampai first paint selesai agar title bar & isi aplikasi muncul serentak tanpa layar putih
        window._sync_windows_titlebar_theme(initial_night_vision)
        window._set_windows_dwm_cloak(True)
        window.show()
        # Pengaman agar jendela tidak pernah tetap ter-cloak bila paintEvent tertunda
        QTimer.singleShot(500, lambda: window._set_windows_dwm_cloak(False))
        t_first_show = time.perf_counter()
        logging.info("[STARTUP] 7. First show: %.3f s", t_first_show - _T_PROCESS_START)

        def _on_gui_ready() -> None:
            t_evloop = time.perf_counter()
            logging.info("[STARTUP] 9. Event loop started: %.3f s", t_evloop - _T_PROCESS_START)
            window.run_post_startup_background_init()
            t_ready = time.perf_counter()
            logging.info(
                "[STARTUP] 10. Startup ready (Background init: %.3f s): %.3f s",
                t_ready - t_evloop,
                t_ready - _T_PROCESS_START,
            )
            auto_quit_raw = os.environ.get("HILALONE_AUTO_QUIT_MS", "").strip()
            if auto_quit_raw.isdigit() and int(auto_quit_raw) > 0:
                QTimer.singleShot(int(auto_quit_raw), window.close)

        QTimer.singleShot(0, _on_gui_ready)
        return app.exec()
    except Exception:
        logging.critical("Kesalahan fatal saat menjalankan HILALONE:\n%s", traceback.format_exc())
        if "--bundle-verify" in sys.argv:
            return 1
        raise


if __name__ == "__main__":
    sys.exit(main())
