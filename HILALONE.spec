# -*- mode: python ; coding: utf-8 -*-
"""Konfigurasi PyInstaller (mode ONE-DIR) untuk HILALONE Windows Desktop."""

from pathlib import Path

from PyInstaller.utils.hooks import collect_data_files, collect_dynamic_libs, collect_submodules

PROJECT_ROOT = Path(SPECPATH).resolve()
SRC_DIR = PROJECT_ROOT / "src"
ENTRY_SCRIPT = SRC_DIR / "hilalone" / "main.py"
ICON_PATH = PROJECT_ROOT / "assets" / "branding" / "hilalone_app_icon.ico"
VERSION_FILE = PROJECT_ROOT / "file_version_info.txt"

# Aset resmi HILALONE (Standard Dark, Night Vision Red, App Icon, beserta cadangan)
branding_files = [
    (str(p), "assets/branding")
    for p in sorted((PROJECT_ROOT / "assets" / "branding").glob("*"))
    if p.is_file()
]

# Ikon SVG vektor Quantitative Hilal Analysis (Lucide-style outline)
svg_icon_files = [
    (str(p), "hilalone/resources/icons")
    for p in sorted((SRC_DIR / "hilalone" / "resources" / "icons").glob("*.svg"))
    if p.is_file()
]

# Bobot & metadata model AHD ALPHA (Eksperimen 3 aktif + Eksperimen 2 & 1 cadangan rollback)
ahd_model_files = []
for rel_src, dest_dir in [
    (Path("04_RESULTS/hilal_yolo11n_exp3/weights/best.pt"), "04_RESULTS/hilal_yolo11n_exp3/weights"),
    (Path("04_RESULTS/hilal_yolo11n_exp3/model_metadata.json"), "04_RESULTS/hilal_yolo11n_exp3"),
    (Path("04_RESULTS/hilal_yolo11n_exp2/weights/best.pt"), "04_RESULTS/hilal_yolo11n_exp2/weights"),
    (Path("04_RESULTS/hilal_yolo11n_exp2/model_metadata.json"), "04_RESULTS/hilal_yolo11n_exp2"),
    (Path("04_RESULTS/hilal_yolo11n_exp1/weights/best.pt"), "04_RESULTS/hilal_yolo11n_exp1/weights"),
]:
    abs_src = PROJECT_ROOT / rel_src
    if abs_src.is_file():
        ahd_model_files.append((str(abs_src), dest_dir))

# Data wajib untuk Astropy IERS dan konfigurasi internal Ultralytics (YAML)
astropy_iers_datas = collect_data_files("astropy_iers_data")
ultralytics_datas = collect_data_files("ultralytics")

# Binari native torchvision 0.29+ (_C_stable.pyd, image_stable.pyd, & DLL pendukung untuk operator torchvision::nms)
torchvision_binaries = collect_dynamic_libs("torchvision")
try:
    import torchvision as _tv_mod

    _tv_dir = Path(_tv_mod.__file__).resolve().parent
    for _bin in list(_tv_dir.glob("*.pyd")) + list(_tv_dir.glob("*.dll")):
        entry = (str(_bin), "torchvision")
        if entry not in torchvision_binaries:
            torchvision_binaries.append(entry)
except Exception:
    pass

datas = branding_files + svg_icon_files + ahd_model_files + astropy_iers_datas + ultralytics_datas

# Hidden imports spesifik yang terdeteksi dari audit pemanggilan dinamis (termasuk AHD YOLO11n)
hiddenimports = [
    "astropy_iers_data",
    "erfa",
    "PIL.Image",
    "PIL.PngImagePlugin",
    "PIL.JpegImagePlugin",
    "PIL.TiffImagePlugin",
    "tifffile",
    "rawpy",
    "av",
    "cv2",
    "torch",
    "torchvision",
    "torchvision._C_stable",
    "torchvision.image_stable",
    "torchvision.ops",
    "torchvision.ops.boxes",
    "yaml",
    "psutil",
    "requests",
    "matplotlib",
    "matplotlib.backends.backend_agg",
    "polars",
    "scipy.interpolate",
    "scipy.ndimage",
    "scipy.optimize",
    "scipy.signal",
    "skimage.exposure",
    "skimage.filters",
    "skimage.measure",
    "skimage.morphology",
    "hilalone.ahd",
    "hilalone.ahd.models",
    "hilalone.ahd.cache",
    "hilalone.ahd.tta_fusion",
    "hilalone.ahd.input_adapter",
    "hilalone.ahd.detector",
    "hilalone.gui.ahd_worker",
    "hilalone.quantitative",
    "hilalone.quantitative.data_source",
    "hilalone.quantitative.roi",
    "hilalone.quantitative.phase1",
    "hilalone.quantitative.phase2",
    "hilalone.quantitative.phase3",
    "hilalone.gui.quantitative",
    "hilalone.gui.components",
    "hilalone.gui.components.icon_registry",
    "hilalone.gui.theme",
    "hilalone.gui.theme.main_processing_tokens",
    "hilalone.core",
    "hilalone.core.storage",
    "hilalone.core.storage.filename_generator",
    "hilalone.core.storage.output_path_resolver",
    "hilalone.core.storage.safe_file_writer",
    "hilalone.core.storage.session_log_manager",
    "hilalone.core.storage.source_directory_manager",
    "hilalone.core.logging",
    "hilalone.core.logging.aligned_summary",
    "hilalone.core.logging.workflow_timeline",
    "hilalone.updates",
] + collect_submodules("ultralytics")

# Kecualikan paket dev & submodul PySide6 berat yang tidak digunakan HILALONE
excludes = [
    "pytest",
    "_pytest",
    "astropy.visualization.wcsaxes",
    "tkinter",
    "_tkinter",
    "PySide6.Qt3DAnimation",
    "PySide6.Qt3DCore",
    "PySide6.Qt3DExtras",
    "PySide6.Qt3DInput",
    "PySide6.Qt3DLogic",
    "PySide6.Qt3DRender",
    "PySide6.QtBluetooth",
    "PySide6.QtCharts",
    "PySide6.QtDataVisualization",
    "PySide6.QtDesigner",
    "PySide6.QtGraphs",
    "PySide6.QtGraphsWidgets",
    "PySide6.QtHelp",
    "PySide6.QtLocation",
    "PySide6.QtMultimedia",
    "PySide6.QtMultimediaWidgets",
    "PySide6.QtNfc",
    "PySide6.QtOpenGL",
    "PySide6.QtOpenGLWidgets",
    "PySide6.QtPdf",
    "PySide6.QtPdfWidgets",
    "PySide6.QtPositioning",
    "PySide6.QtQml",
    "PySide6.QtQuick",
    "PySide6.QtQuick3D",
    "PySide6.QtQuickControls2",
    "PySide6.QtQuickWidgets",
    "PySide6.QtRemoteObjects",
    "PySide6.QtScxml",
    "PySide6.QtSensors",
    "PySide6.QtSerialBus",
    "PySide6.QtSerialPort",
    "PySide6.QtSpatialAudio",
    "PySide6.QtSql",
    "PySide6.QtTest",
    "PySide6.QtTextToSpeech",
    "PySide6.QtWebChannel",
    "PySide6.QtWebEngineCore",
    "PySide6.QtWebEngineQuick",
    "PySide6.QtWebEngineWidgets",
    "PySide6.QtWebSockets",
]

a = Analysis(
    [str(ENTRY_SCRIPT)],
    pathex=[str(SRC_DIR)],
    binaries=torchvision_binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[str(PROJECT_ROOT / "hooks")],
    hooksconfig={},
    runtime_hooks=[],
    excludes=excludes,
    noarchive=False,
    optimize=0,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="HILALONE",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=str(ICON_PATH),
    version=str(VERSION_FILE),
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="HILALONE",
)
