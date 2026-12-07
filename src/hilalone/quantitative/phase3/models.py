"""Model data untuk Phase 3 — Geometrical & Curvature Characterization Engine."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any

from hilalone.quantitative.phase2.models import PixelScaleCalibration

IMAGE_PLANE_DISCLAIMER = (
    "Image-Plane Arc Geometry: sudut busur, jari-jari kelengkungan, dan klasifikasi 180° diukur "
    "pada bidang citra 2D dari centerline mask segmentasi — BUKAN sudut fase bulan astronomis "
    "(lunar phase angle) dan BUKAN pengukuran langsung radius fisik atau jarak bulan."
)


class SmoothingMode(str, Enum):
    """Mode penghalusan centerline sebelum perhitungan kelengkungan."""

    NONE = "NONE"
    LIGHT = "LIGHT"
    MODERATE = "MODERATE"
    CUSTOM = "CUSTOM"


class RobustLossType(str, Enum):
    """Fungsi loss untuk nonlinear geometric circle fitting."""

    SOFT_L1 = "soft_l1"
    HUBER = "huber"
    LINEAR = "linear"


class FitQualityStatus(str, Enum):
    """Status kualitas fitting lingkaran."""

    EXCELLENT = "EXCELLENT"
    GOOD = "GOOD"
    ACCEPTABLE = "ACCEPTABLE"
    POOR = "POOR"
    UNRELIABLE = "UNRELIABLE"


class HalfCircleClass(str, Enum):
    """Klasifikasi geometris apakah busur citra mencapai setengah lingkaran (180°)."""

    LESS_THAN_180 = "LESS THAN 180°"
    APPROXIMATELY_180 = "APPROXIMATELY 180°"
    GREATER_THAN_180 = "GREATER THAN 180°"
    INDETERMINATE = "INDETERMINATE"


class ModelSuitability(str, Enum):
    """Hasil perbandingan model Circle (3 parameter) vs Ellipse (5 parameter)."""

    CIRCLE_PREFERRED = "CIRCLE_PREFERRED"
    ELLIPSE_BETTER_FIT = "ELLIPSE_BETTER_FIT"
    COMPARABLE = "COMPARABLE"
    INCONCLUSIVE_SHORT_ARC = "INCONCLUSIVE_SHORT_ARC"
    NOT_AVAILABLE = "NOT_AVAILABLE"


@dataclass(frozen=True)
class Phase3Config:
    """Konfigurasi perhitungan Phase 3 — Geometrical & Curvature Characterization."""

    smoothing_mode: SmoothingMode = SmoothingMode.LIGHT
    custom_savgol_window: int = 9
    custom_savgol_polyorder: int = 3
    resample_step_px: float = 1.0
    robust_loss: RobustLossType = RobustLossType.SOFT_L1
    robust_f_scale: float = 1.0
    half_circle_tolerance_deg: float = 5.0
    short_arc_unreliable_deg: float = 15.0
    short_arc_warning_deg: float = 35.0
    straight_kappa_eps: float = 1e-4  # |kappa| <= eps dianggap hampir lurus
    tangent_window_fraction: float = 0.12
    calibration: PixelScaleCalibration = field(default_factory=PixelScaleCalibration)
    run_sensitivity_propagation: bool = True

    def to_dict(self) -> dict[str, Any]:
        return {
            "smoothing_mode": self.smoothing_mode.value,
            "custom_savgol_window": int(self.custom_savgol_window),
            "custom_savgol_polyorder": int(self.custom_savgol_polyorder),
            "resample_step_px": float(self.resample_step_px),
            "robust_loss": self.robust_loss.value,
            "robust_f_scale": float(self.robust_f_scale),
            "half_circle_tolerance_deg": float(self.half_circle_tolerance_deg),
            "short_arc_unreliable_deg": float(self.short_arc_unreliable_deg),
            "short_arc_warning_deg": float(self.short_arc_warning_deg),
            "straight_kappa_eps": float(self.straight_kappa_eps),
            "tangent_window_fraction": float(self.tangent_window_fraction),
            "calibration": self.calibration.to_dict(),
            "run_sensitivity_propagation": self.run_sensitivity_propagation,
        }


@dataclass(frozen=True)
class PreparedCenterline:
    """Centerline terurut dalam koordinat citra (raw & smoothed) serta ruang Kartesian kerja."""

    raw_img_xy: tuple[tuple[float, float], ...]
    smoothed_img_xy: tuple[tuple[float, float], ...]
    work_cart_xy: tuple[tuple[float, float], ...]  # (x * sx, -y * sy)
    arc_s: tuple[float, ...]  # Arc-length kumulatif dalam ruang kerja
    total_length: float
    duplicates_removed: int
    discontinuity_count: int
    smoothing_applied: SmoothingMode
    warnings: tuple[str, ...] = ()


@dataclass(frozen=True)
class CircleFitResult:
    """Hasil Circular Arc Fitting (inisialisasi aljabar + penyempurnaan nonlinear geometris)."""

    success: bool
    center_work_xy: tuple[float, float] | None  # Ruang Kartesian kerja
    center_img_xy: tuple[float, float] | None  # Ruang piksel citra untuk overlay
    radius: float | None  # Dalam satuan kerja (px atau terkalibrasi)
    radius_px: float | None
    global_curvature: float | None  # 1 / R
    loss_used: RobustLossType
    init_method: str
    residuals_signed: tuple[float, ...]
    mean_signed_residual: float | None
    median_abs_residual: float | None
    std_residual: float | None
    rmse: float | None
    max_abs_residual: float | None
    p95_abs_residual: float | None
    nrmse_chord: float | None
    nrmse_radius: float | None
    fit_quality: FitQualityStatus
    is_nearly_straight: bool = False
    warnings: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return {
            "success": self.success,
            "center_img_xy": list(self.center_img_xy) if self.center_img_xy else None,
            "radius": self.radius,
            "radius_px": self.radius_px,
            "global_curvature": self.global_curvature,
            "loss_used": self.loss_used.value,
            "init_method": self.init_method,
            "mean_signed_residual": self.mean_signed_residual,
            "median_abs_residual": self.median_abs_residual,
            "std_residual": self.std_residual,
            "rmse": self.rmse,
            "max_abs_residual": self.max_abs_residual,
            "p95_abs_residual": self.p95_abs_residual,
            "nrmse_chord": self.nrmse_chord,
            "nrmse_radius": self.nrmse_radius,
            "fit_quality": self.fit_quality.value,
            "is_nearly_straight": self.is_nearly_straight,
            "warnings": list(self.warnings),
        }


@dataclass(frozen=True)
class ArcGeometryResult:
    """Hasil pengukuran busur, tali busur, sagitta, dan klasifikasi setengah lingkaran (180°)."""

    central_angle_rad: float | None
    central_angle_deg: float | None
    signed_sweep_deg: float | None  # +CCW / -CW dalam koordinat Kartesian
    start_angle_rad: float | None
    end_angle_rad: float | None
    unwrapped_angles_deg: tuple[float, ...]
    arc_length_fitted: float | None  # R * theta
    arc_length_measured: float | None  # Panjang centerline terukur
    chord_measured: float | None
    chord_theoretical: float | None  # 2 R sin(theta / 2)
    chord_consistency_error_pct: float | None
    sagitta_fitted: float | None  # R * (1 - cos(theta / 2)), akurat 0..360 deg
    sagitta_measured: float | None
    ratio_q_arc_to_chord: float | None  # L / c (180° -> pi/2 = 1.5708)
    ratio_s_sagitta_to_chord: float | None  # s / c (180° -> 0.5000)
    half_circle_fraction: float | None  # theta_deg / 180
    delta_from_180_deg: float | None  # theta_deg - 180
    half_circle_class: HalfCircleClass
    half_circle_reason: str
    disclaimer: str = IMAGE_PLANE_DISCLAIMER
    warnings: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return {
            "central_angle_rad": self.central_angle_rad,
            "central_angle_deg": self.central_angle_deg,
            "signed_sweep_deg": self.signed_sweep_deg,
            "arc_length_fitted": self.arc_length_fitted,
            "arc_length_measured": self.arc_length_measured,
            "chord_measured": self.chord_measured,
            "chord_theoretical": self.chord_theoretical,
            "chord_consistency_error_pct": self.chord_consistency_error_pct,
            "sagitta_fitted": self.sagitta_fitted,
            "sagitta_measured": self.sagitta_measured,
            "ratio_q_arc_to_chord": self.ratio_q_arc_to_chord,
            "ratio_s_sagitta_to_chord": self.ratio_s_sagitta_to_chord,
            "half_circle_fraction": self.half_circle_fraction,
            "delta_from_180_deg": self.delta_from_180_deg,
            "half_circle_class": self.half_circle_class.value,
            "half_circle_reason": self.half_circle_reason,
            "disclaimer": self.disclaimer,
            "warnings": list(self.warnings),
        }


@dataclass(frozen=True)
class CurvatureSample:
    """Satu titik sampel kelengkungan lokal sepanjang centerline."""

    index: int
    arc_s: float
    arc_fraction: float
    img_xy: tuple[float, float]
    signed_kappa: float
    abs_kappa: float
    local_radius: float | None  # None bila hampir lurus (|kappa| <= eps)
    is_nearly_straight: bool


@dataclass(frozen=True)
class CurvatureResult:
    """Hasil analisis kelengkungan lokal κ(s) dan perbandingan terhadap kelengkungan global."""

    samples: tuple[CurvatureSample, ...]
    mean_abs_kappa: float | None
    median_abs_kappa: float | None
    std_abs_kappa: float | None
    mad_abs_kappa: float | None
    min_abs_kappa: float | None
    max_abs_kappa: float | None
    curvature_cv: float | None  # std / mean (mengukur keseragaman kelengkungan)
    median_local_radius: float | None
    global_vs_local_kappa_ratio: float | None
    integrated_turning_angle_deg: float | None
    nearly_straight_fraction: float
    warnings: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return {
            "sample_count": len(self.samples),
            "mean_abs_kappa": self.mean_abs_kappa,
            "median_abs_kappa": self.median_abs_kappa,
            "std_abs_kappa": self.std_abs_kappa,
            "mad_abs_kappa": self.mad_abs_kappa,
            "min_abs_kappa": self.min_abs_kappa,
            "max_abs_kappa": self.max_abs_kappa,
            "curvature_cv": self.curvature_cv,
            "median_local_radius": self.median_local_radius,
            "global_vs_local_kappa_ratio": self.global_vs_local_kappa_ratio,
            "integrated_turning_angle_deg": self.integrated_turning_angle_deg,
            "nearly_straight_fraction": self.nearly_straight_fraction,
            "warnings": list(self.warnings),
        }


@dataclass(frozen=True)
class EndpointTangentResult:
    """Analisis arah vektor tangen di kedua ujung sabit (Endpoint A & Endpoint B)."""

    tangent_a_cart: tuple[float, float] | None
    tangent_b_cart: tuple[float, float] | None
    tangent_a_img: tuple[float, float] | None
    tangent_b_img: tuple[float, float] | None
    angle_a_deg: float | None
    angle_b_deg: float | None
    tangent_direction_diff_deg: float | None  # Sudut antara vektor tangen A dan B (0..180)
    window_points_used: int

    def to_dict(self) -> dict[str, Any]:
        return {
            "tangent_a_img": list(self.tangent_a_img) if self.tangent_a_img else None,
            "tangent_b_img": list(self.tangent_b_img) if self.tangent_b_img else None,
            "angle_a_deg": self.angle_a_deg,
            "angle_b_deg": self.angle_b_deg,
            "tangent_direction_diff_deg": self.tangent_direction_diff_deg,
            "window_points_used": self.window_points_used,
        }


@dataclass(frozen=True)
class EllipseFitResult:
    """Hasil Ellipse Fitting dan perbandingan kompleksitas model terhadap Circle Fitting."""

    success: bool
    center_img_xy: tuple[float, float] | None
    semi_major_a: float | None
    semi_minor_b: float | None
    angle_deg: float | None
    eccentricity: float | None
    axis_ratio_b_over_a: float | None
    rmse: float | None
    max_abs_residual: float | None
    circle_rmse: float | None
    rmse_improvement_pct: float | None
    delta_bic: float | None  # BIC(ellipse) - BIC(circle); negatif berarti elips lebih baik secara statistik
    suitability: ModelSuitability
    recommendation: str
    warnings: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return {
            "success": self.success,
            "center_img_xy": list(self.center_img_xy) if self.center_img_xy else None,
            "semi_major_a": self.semi_major_a,
            "semi_minor_b": self.semi_minor_b,
            "angle_deg": self.angle_deg,
            "eccentricity": self.eccentricity,
            "axis_ratio_b_over_a": self.axis_ratio_b_over_a,
            "rmse": self.rmse,
            "max_abs_residual": self.max_abs_residual,
            "circle_rmse": self.circle_rmse,
            "rmse_improvement_pct": self.rmse_improvement_pct,
            "delta_bic": self.delta_bic,
            "suitability": self.suitability.value,
            "recommendation": self.recommendation,
            "warnings": list(self.warnings),
        }


@dataclass(frozen=True)
class Phase3SensitivityRange:
    """Rentang ketidakpastian sudut busur & radius dari perturbasi mask segmentasi (BUKAN naive i.i.d. bootstrap)."""

    label: str = "Segmentation Sensitivity Range"
    variant_angles_deg: dict[str, float] = field(default_factory=dict)
    variant_radii: dict[str, float] = field(default_factory=dict)
    angle_min_deg: float | None = None
    angle_max_deg: float | None = None
    angle_span_deg: float | None = None
    radius_min: float | None = None
    radius_max: float | None = None
    straddles_180_deg: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "label": self.label,
            "variant_angles_deg": dict(self.variant_angles_deg),
            "variant_radii": dict(self.variant_radii),
            "angle_min_deg": self.angle_min_deg,
            "angle_max_deg": self.angle_max_deg,
            "angle_span_deg": self.angle_span_deg,
            "radius_min": self.radius_min,
            "radius_max": self.radius_max,
            "straddles_180_deg": self.straddles_180_deg,
        }


@dataclass(frozen=True)
class Phase3Result:
    """Hasil lengkap Phase 3 — Geometrical & Curvature Characterization."""

    filename: str
    unit_label: str
    config: Phase3Config
    prepared: PreparedCenterline
    circle_fit: CircleFitResult
    arc_geometry: ArcGeometryResult
    curvature: CurvatureResult
    tangents: EndpointTangentResult
    ellipse_fit: EllipseFitResult
    sensitivity_range: Phase3SensitivityRange | None = None
    warnings: tuple[str, ...] = ()
    elapsed_ms: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        return {
            "phase": "PHASE_3_GEOMETRICAL_CHARACTERIZATION",
            "filename": self.filename,
            "unit": self.unit_label,
            "config": self.config.to_dict(),
            "centerline_summary": {
                "raw_points": len(self.prepared.raw_img_xy),
                "resampled_points": len(self.prepared.smoothed_img_xy),
                "total_length": self.prepared.total_length,
                "duplicates_removed": self.prepared.duplicates_removed,
                "discontinuity_count": self.prepared.discontinuity_count,
                "smoothing_mode": self.prepared.smoothing_applied.value,
            },
            "circle_fit": self.circle_fit.to_dict(),
            "arc_geometry": self.arc_geometry.to_dict(),
            "curvature": self.curvature.to_dict(),
            "endpoint_tangents": self.tangents.to_dict(),
            "ellipse_comparison": self.ellipse_fit.to_dict(),
            "segmentation_sensitivity_range": (
                self.sensitivity_range.to_dict() if self.sensitivity_range else None
            ),
            "warnings": list(self.warnings),
            "elapsed_ms": round(float(self.elapsed_ms), 3),
        }
