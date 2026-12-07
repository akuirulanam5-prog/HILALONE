"""Ekspor hasil Phase 1 — Photometric Analysis ke CSV, JSON lengkap, ROI JSON, dan Histogram CSV."""

from __future__ import annotations

import csv
import json
from pathlib import Path

from hilalone.quantitative.phase1.models import PhotometricResult


def export_photometry_json(result: PhotometricResult, path: str | Path) -> Path:
    """Menyimpan seluruh hasil fotometri, metadata sumber, ROI, dan rumus ke berkas JSON."""
    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result.to_dict(), indent=2, ensure_ascii=False), encoding="utf-8")
    return out


def export_photometry_csv(result: PhotometricResult, path: str | Path) -> Path:
    """Menyimpan ringkasan metrik fotometri dan statistik setiap region ke berkas CSV."""
    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["section", "name", "value", "status", "unit", "notes"])
        w.writerow(["source", "filename", result.filename, "OK", "", ""])
        w.writerow(["source", "source_layer", result.source_layer.value, "OK", "", ""])
        w.writerow(["source", "source_domain", result.source_domain.value, "OK", "", ""])
        w.writerow(["source", "data_class", result.data_class.value, "OK", "", ""])
        w.writerow(["source", "channel", result.channel_used.value, "OK", "", result.channel_description])
        w.writerow(["source", "dtype", result.source_dtype, "OK", "", f"{result.image_width}x{result.image_height}"])

        for metric in (
            result.local_snr,
            result.integrated_snr,
            result.cnr,
            result.relative_contrast,
            result.weber_contrast,
        ):
            w.writerow([
                "metric",
                metric.name,
                "" if metric.value is None else f"{metric.value:.6g}",
                metric.status.value,
                metric.unit,
                metric.reason,
            ])

        w.writerow([
            "flux",
            "Net Flux (sum(S - B))",
            "" if result.net_flux is None else f"{result.net_flux:.6g}",
            "AVAILABLE" if result.net_flux is not None else "NOT AVAILABLE",
            "intensity*px",
            "",
        ])

        regions = []
        if result.signal_stats is not None:
            regions.append(("signal_roi", result.signal_stats))
        for r in result.background_regions:
            regions.append(("background_roi", r))
        if result.combined_background is not None:
            regions.append(("background_combined", result.combined_background))

        for sec, st in regions:
            for field_name in (
                "used_pixels",
                "valid_pixels",
                "invalid_pixels",
                "clipped_pixels",
                "saturated_pixels",
                "mean",
                "median",
                "std",
                "robust_sigma_mad",
                "minimum",
                "maximum",
                "p5",
                "p25",
                "p75",
                "p95",
                "integrated_intensity",
            ):
                val = getattr(st, field_name)
                w.writerow([sec, f"{st.region_id}.{field_name}", "" if val is None else f"{val:.6g}", "OK", "", st.label])
    return out


def export_roi_json(result: PhotometricResult, path: str | Path) -> Path:
    """Menyimpan definisi geometri ROI ke berkas JSON terpisah."""
    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "filename": result.filename,
        "image_width": result.image_width,
        "image_height": result.image_height,
        "roi_geometry": result.roi_summary,
    }
    out.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    return out


def export_histogram_csv(result: PhotometricResult, path: str | Path) -> Path:
    """Menyimpan data bin histogram Signal vs Background ke CSV."""
    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["bin_start", "bin_end", "signal_count", "background_count", "signal_density", "background_density"])
        h = result.histogram
        if h is not None:
            for i in range(len(h.signal_counts)):
                w.writerow([
                    f"{h.bin_edges[i]:.6g}",
                    f"{h.bin_edges[i + 1]:.6g}",
                    h.signal_counts[i],
                    h.background_counts[i],
                    f"{h.signal_density[i]:.6g}",
                    f"{h.background_density[i]:.6g}",
                ])
    return out
