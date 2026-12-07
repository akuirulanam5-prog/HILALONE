"""Model data dan dokumentasi rumus untuk Phase 1 — Photometric Analysis Engine."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any

from hilalone.quantitative.data_source import (
    AnalysisChannel,
    DataQualityClass,
    SourceDomain,
    SourceLayerKind,
)


class MeasurementStatus(str, Enum):
    """Status ketersediaan suatu metrik pengukuran ilmiah."""

    AVAILABLE = "AVAILABLE"
    NOT_AVAILABLE = "NOT AVAILABLE"
    INSUFFICIENT_DATA = "INSUFFICIENT DATA"
    WARNING = "WARNING"


class BackgroundEstimator(str, Enum):
    """Metode estimasi tingkat intensitas background langit."""

    MEDIAN = "MEDIAN"
    MEAN = "MEAN"


class NoiseEstimator(str, Enum):
    """Metode estimasi fluktuasi noise background."""

    MAD = "MAD"  # 1.4826 * median(|x - median(x)|)
    STD = "STD"  # Simpangan baku standar (ddof=1)


class MultiBackgroundMode(str, Enum):
    """Metode penggabungan ketika terdapat lebih dari satu Background ROI."""

    MEDIAN_OF_MEDIANS = "MEDIAN_OF_MEDIANS"
    POOLED_ROBUST = "POOLED_ROBUST"


FORMULA_DOCS: dict[str, str] = {
    "mad_sigma": "sigma_MAD = 1.4826 * median(|x_i - median(x)|)",
    "local_snr": "SNR_local = (mu_s - mu_b) / sigma_b  [tanda +/- dipertahankan; NOT AVAILABLE bila sigma_b <= 0]",
    "integrated_snr": (
        "SNR_int = sum(S_i - B) / sqrt(Var_signal + N_s^2 * c_est * sigma_b^2 / N_b), "
        "dengan c_est = pi/2 untuk estimator median dan c_est = 1 untuk estimator mean. "
        "Hanya aktif bila variance_map atau (gain + read_noise) eksplisit tersedia pada data linear ilmiah."
    ),
    "cnr": "CNR = |mu_s - mu_b| / sqrt(sigma_s^2 + sigma_b^2)",
    "relative_contrast": "C_rel = (mu_s - mu_b) / (mu_s + mu_b)  [NOT AVAILABLE bila |mu_s + mu_b| <= eps]",
    "weber_contrast": "C_weber = (mu_s - mu_b) / mu_b  [hanya valid bila mu_b > 0 dan tidak mendekati nol]",
}


@dataclass(frozen=True)
class MetricValue:
    """Representasi eksplisit satu metrik kuantitatif tanpa pernah mengganti Not Available dengan 0."""

    name: str
    value: float | None
    status: MeasurementStatus
    unit: str = ""
    reason: str = ""
    formula: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "value": None if self.value is None else float(self.value),
            "status": self.status.value,
            "unit": self.unit,
            "reason": self.reason,
            "formula": self.formula,
        }


@dataclass(frozen=True)
class PhotometricConfig:
    """Konfigurasi perhitungan Phase 1 — Photometric Analysis."""

    channel: AnalysisChannel = AnalysisChannel.LUMINANCE
    background_estimator: BackgroundEstimator = BackgroundEstimator.MEDIAN
    noise_estimator: NoiseEstimator = NoiseEstimator.MAD
    multi_bg_mode: MultiBackgroundMode = MultiBackgroundMode.MEDIAN_OF_MEDIANS
    sigma_clip_enabled: bool = True
    sigma_clip_sigma: float = 3.0
    sigma_clip_max_iters: int = 5
    min_signal_pixels: int = 5
    min_background_pixels: int = 10
    histogram_bins: int = 64
    exclude_overlap_from_bg: bool = True
    spatial_inconsistency_factor: float = 2.0

    def signature(self) -> str:
        return (
            f"ch={self.channel.value}|bg={self.background_estimator.value}|"
            f"noise={self.noise_estimator.value}|mbg={self.multi_bg_mode.value}|"
            f"clip={self.sigma_clip_enabled}:{self.sigma_clip_sigma:.2f}:{self.sigma_clip_max_iters}|"
            f"bins={self.histogram_bins}|exov={self.exclude_overlap_from_bg}"
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "channel": self.channel.value,
            "background_estimator": self.background_estimator.value,
            "noise_estimator": self.noise_estimator.value,
            "multi_bg_mode": self.multi_bg_mode.value,
            "sigma_clip_enabled": self.sigma_clip_enabled,
            "sigma_clip_sigma": float(self.sigma_clip_sigma),
            "sigma_clip_max_iters": int(self.sigma_clip_max_iters),
            "min_signal_pixels": int(self.min_signal_pixels),
            "min_background_pixels": int(self.min_background_pixels),
            "histogram_bins": int(self.histogram_bins),
            "exclude_overlap_from_bg": self.exclude_overlap_from_bg,
            "spatial_inconsistency_factor": float(self.spatial_inconsistency_factor),
        }


@dataclass(frozen=True)
class RegionStatistics:
    """Statistik intensitas lengkap untuk satu wilayah ROI (Signal atau satu patch Background)."""

    region_id: str
    label: str
    total_pixels: int
    valid_pixels: int
    invalid_pixels: int  # NaN / Inf
    clipped_pixels: int  # Ditolak oleh sigma clipping (0 jika clipping nonaktif)
    used_pixels: int  # Piksel aktif setelah masking NaN/Inf dan sigma clipping
    saturated_pixels: int
    saturation_threshold: float | None
    mean: float | None
    median: float | None
    std: float | None
    robust_sigma_mad: float | None
    minimum: float | None
    maximum: float | None
    p5: float | None
    p25: float | None
    p75: float | None
    p95: float | None
    integrated_intensity: float | None
    touches_border: bool = False
    out_of_bounds: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "region_id": self.region_id,
            "label": self.label,
            "total_pixels": self.total_pixels,
            "valid_pixels": self.valid_pixels,
            "invalid_pixels": self.invalid_pixels,
            "clipped_pixels": self.clipped_pixels,
            "used_pixels": self.used_pixels,
            "saturated_pixels": self.saturated_pixels,
            "saturation_threshold": self.saturation_threshold,
            "mean": self.mean,
            "median": self.median,
            "std": self.std,
            "robust_sigma_mad": self.robust_sigma_mad,
            "minimum": self.minimum,
            "maximum": self.maximum,
            "p5": self.p5,
            "p25": self.p25,
            "p75": self.p75,
            "p95": self.p95,
            "integrated_intensity": self.integrated_intensity,
            "touches_border": self.touches_border,
            "out_of_bounds": self.out_of_bounds,
        }


@dataclass(frozen=True)
class HistogramBinData:
    """Data histogram perbandingan distribusi intensitas Signal ROI vs Background ROI."""

    bin_edges: tuple[float, ...]
    signal_counts: tuple[int, ...]
    background_counts: tuple[int, ...]
    signal_density: tuple[float, ...]
    background_density: tuple[float, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "bin_edges": list(self.bin_edges),
            "signal_counts": list(self.signal_counts),
            "background_counts": list(self.background_counts),
            "signal_density": list(self.signal_density),
            "background_density": list(self.background_density),
        }


@dataclass(frozen=True)
class PhotometricResult:
    """Hasil terpadu Phase 1 — Photometric Analysis siap tampil di GUI dan ekspor."""

    # Metadata sumber & integritas data
    filename: str
    source_layer: SourceLayerKind
    source_domain: SourceDomain
    data_class: DataQualityClass
    channel_used: AnalysisChannel
    channel_description: str
    source_dtype: str
    image_width: int
    image_height: int
    config: PhotometricConfig

    # Statistik ROI
    signal_stats: RegionStatistics | None
    background_regions: tuple[RegionStatistics, ...]
    combined_background: RegionStatistics | None

    # Estimasi terpilih yang dipakai pada rumus
    signal_level_used: float | None  # mu_s (mean signal)
    background_level_used: float | None  # mu_b (median atau mean sesuai config)
    background_noise_used: float | None  # sigma_b (MAD atau STD sesuai config)
    signal_noise_used: float | None  # sigma_s
    net_flux: float | None  # sum(S_i - B)

    # Metrik utama
    local_snr: MetricValue
    integrated_snr: MetricValue
    cnr: MetricValue
    relative_contrast: MetricValue
    weber_contrast: MetricValue

    # Variasi spasial multi-background
    bg_spatial_median_std: float | None = None
    bg_spatial_median_range: float | None = None
    bg_spatial_consistent: bool | None = None

    # Audit overlap & kualitas
    overlap_pixel_count: int = 0
    overlapping_bg_ids: tuple[str, ...] = ()
    histogram: HistogramBinData | None = None
    warnings: tuple[str, ...] = ()
    notes: tuple[str, ...] = ()
    elapsed_ms: float = 0.0
    roi_summary: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "phase": "PHASE_1_PHOTOMETRIC_ANALYSIS",
            "source": {
                "filename": self.filename,
                "source_layer": self.source_layer.value,
                "source_domain": self.source_domain.value,
                "data_class": self.data_class.value,
                "channel_used": self.channel_used.value,
                "channel_description": self.channel_description,
                "source_dtype": self.source_dtype,
                "image_width": self.image_width,
                "image_height": self.image_height,
            },
            "config": self.config.to_dict(),
            "formulas": dict(FORMULA_DOCS),
            "signal_stats": self.signal_stats.to_dict() if self.signal_stats else None,
            "background_regions": [r.to_dict() for r in self.background_regions],
            "combined_background": self.combined_background.to_dict() if self.combined_background else None,
            "selected_estimators": {
                "signal_level_mu_s": self.signal_level_used,
                "background_level_mu_b": self.background_level_used,
                "background_noise_sigma_b": self.background_noise_used,
                "signal_noise_sigma_s": self.signal_noise_used,
                "net_flux": self.net_flux,
            },
            "metrics": {
                "local_snr": self.local_snr.to_dict(),
                "integrated_snr": self.integrated_snr.to_dict(),
                "cnr": self.cnr.to_dict(),
                "relative_contrast": self.relative_contrast.to_dict(),
                "weber_contrast": self.weber_contrast.to_dict(),
            },
            "multi_background_spatial": {
                "region_count": len(self.background_regions),
                "median_std": self.bg_spatial_median_std,
                "median_range": self.bg_spatial_median_range,
                "spatially_consistent": self.bg_spatial_consistent,
            },
            "quality_audit": {
                "overlap_pixel_count": self.overlap_pixel_count,
                "overlapping_bg_ids": list(self.overlapping_bg_ids),
                "warnings": list(self.warnings),
                "notes": list(self.notes),
            },
            "roi_geometry": self.roi_summary,
            "histogram": self.histogram.to_dict() if self.histogram else None,
            "elapsed_ms": round(float(self.elapsed_ms), 3),
        }
