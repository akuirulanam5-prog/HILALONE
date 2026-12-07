"""Cache inferensi AHD persisten dalam memori sesi aplikasi (bounded LRU).

Menyediakan pemisahan tegas antara:
  * Display cache   (``AhdCacheKey``)           — menyertakan ``conf`` dan seluruh parameter tampilan.
  * Diagnostic cache (``AhdDiagnosticCacheKey``) — menyimpan seluruh kandidat mentah di atas
    diagnostic floor tanpa ``conf``, tetapi tetap terisolasi berdasarkan ``scan_mode``,
    ``color_variant``, ``orientation_deg``, ``imgsz``, ``preprocessing_mode``, ``iou``, dan
    ``model_fingerprint``.
"""

from __future__ import annotations

from collections import OrderedDict
from dataclasses import dataclass
import threading

from hilalone.ahd.models import (
    AHD_COLOR_ORIGINAL,
    AHD_DEFAULT_PREPROCESSING_MODE,
    AHD_DEFAULT_SCAN_MODE,
    AhdImageIdentity,
    AhdInferenceParams,
    AhdInferenceResult,
)


@dataclass(frozen=True)
class AhdDiagnosticCacheKey:
    """Kunci cache diagnostik (tanpa ``conf``) agar pergantian threshold tidak memicu inferensi ulang."""

    source_kind: str
    source_file_identity: str
    frame_index: int | None
    width: int
    height: int
    revision_id: str
    revision_counter: int
    orientation_token: tuple[int, bool, bool]
    model_fingerprint: str
    imgsz: int
    iou: float
    preprocessing_mode: str = AHD_DEFAULT_PREPROCESSING_MODE
    scan_mode: str = AHD_DEFAULT_SCAN_MODE
    color_variant: str = AHD_COLOR_ORIGINAL
    orientation_deg: int = 0

    @classmethod
    def from_parts(
        cls,
        identity: AhdImageIdentity,
        model_fingerprint: str,
        params: AhdInferenceParams,
    ) -> "AhdDiagnosticCacheKey":
        return cls(
            source_kind=identity.source_kind,
            source_file_identity=identity.source_file_identity,
            frame_index=identity.frame_index,
            width=int(identity.width),
            height=int(identity.height),
            revision_id=str(identity.revision_id),
            revision_counter=int(identity.revision_counter),
            orientation_token=tuple(identity.orientation_token),  # type: ignore[arg-type]
            model_fingerprint=str(model_fingerprint),
            imgsz=int(params.imgsz),
            iou=round(float(params.iou), 6),
            preprocessing_mode=str(params.preprocessing_mode),
            scan_mode=str(params.scan_mode),
            color_variant=str(params.color_variant),
            orientation_deg=int(params.orientation_deg) % 360,
        )

    def as_string(self) -> str:
        """Mengembalikan representasi string unik kunci diagnostik."""
        fidx = self.frame_index if self.frame_index is not None else -1
        rot, fh, fv = self.orientation_token
        return (
            f"DIAG|{self.source_kind}|{self.source_file_identity}|frame={fidx}|"
            f"{self.width}x{self.height}|{self.revision_id}#{self.revision_counter}|"
            f"d4=({rot},{int(fh)},{int(fv)})|model={self.model_fingerprint}|"
            f"mode={self.scan_mode}|color={self.color_variant}|rot={self.orientation_deg}|"
            f"imgsz={self.imgsz}|iou={self.iou:.6f}|pre={self.preprocessing_mode}"
        )


@dataclass(frozen=True)
class AhdCacheKey:
    """Kunci cache tampilan deterministik berbasis identitas citra, model, mode scan, & parameter."""

    source_kind: str
    source_file_identity: str
    frame_index: int | None
    width: int
    height: int
    revision_id: str
    revision_counter: int
    orientation_token: tuple[int, bool, bool]
    model_fingerprint: str
    imgsz: int
    conf: float
    iou: float
    preprocessing_mode: str = AHD_DEFAULT_PREPROCESSING_MODE
    scan_mode: str = AHD_DEFAULT_SCAN_MODE
    color_variant: str = AHD_COLOR_ORIGINAL
    orientation_deg: int = 0

    @classmethod
    def from_parts(
        cls,
        identity: AhdImageIdentity,
        model_fingerprint: str,
        params: AhdInferenceParams,
    ) -> "AhdCacheKey":
        return cls(
            source_kind=identity.source_kind,
            source_file_identity=identity.source_file_identity,
            frame_index=identity.frame_index,
            width=int(identity.width),
            height=int(identity.height),
            revision_id=str(identity.revision_id),
            revision_counter=int(identity.revision_counter),
            orientation_token=tuple(identity.orientation_token),  # type: ignore[arg-type]
            model_fingerprint=str(model_fingerprint),
            imgsz=int(params.imgsz),
            conf=round(float(params.conf), 6),
            iou=round(float(params.iou), 6),
            preprocessing_mode=str(params.preprocessing_mode),
            scan_mode=str(params.scan_mode),
            color_variant=str(params.color_variant),
            orientation_deg=int(params.orientation_deg) % 360,
        )

    def to_diagnostic_key(self) -> AhdDiagnosticCacheKey:
        """Menurunkan kunci cache diagnostik (tanpa ``conf``) dari kunci cache tampilan."""
        return AhdDiagnosticCacheKey(
            source_kind=self.source_kind,
            source_file_identity=self.source_file_identity,
            frame_index=self.frame_index,
            width=self.width,
            height=self.height,
            revision_id=self.revision_id,
            revision_counter=self.revision_counter,
            orientation_token=self.orientation_token,
            model_fingerprint=self.model_fingerprint,
            imgsz=self.imgsz,
            iou=self.iou,
            preprocessing_mode=self.preprocessing_mode,
            scan_mode=self.scan_mode,
            color_variant=self.color_variant,
            orientation_deg=self.orientation_deg,
        )

    def as_string(self) -> str:
        """Mengembalikan representasi string unik untuk komparasi asinkron worker."""
        fidx = self.frame_index if self.frame_index is not None else -1
        rot, fh, fv = self.orientation_token
        return (
            f"{self.source_kind}|{self.source_file_identity}|frame={fidx}|"
            f"{self.width}x{self.height}|{self.revision_id}#{self.revision_counter}|"
            f"d4=({rot},{int(fh)},{int(fv)})|model={self.model_fingerprint}|"
            f"mode={self.scan_mode}|color={self.color_variant}|rot={self.orientation_deg}|"
            f"imgsz={self.imgsz}|conf={self.conf:.6f}|iou={self.iou:.6f}|"
            f"pre={self.preprocessing_mode}"
        )


class AhdInferenceCache:
    """Cache LRU berkapasitas terbatas (terpisah untuk display & diagnostic) selama sesi aktif."""

    def __init__(self, max_entries: int = 128) -> None:
        self._max_entries = max(1, int(max_entries))
        self._store: OrderedDict[AhdCacheKey, AhdInferenceResult] = OrderedDict()
        self._diagnostic_store: OrderedDict[AhdDiagnosticCacheKey, AhdInferenceResult] = OrderedDict()
        self._lock = threading.RLock()
        self._hits: int = 0
        self._misses: int = 0
        self._diagnostic_hits: int = 0
        self._diagnostic_misses: int = 0

    @property
    def max_entries(self) -> int:
        return self._max_entries

    @property
    def hits(self) -> int:
        with self._lock:
            return self._hits

    @property
    def misses(self) -> int:
        with self._lock:
            return self._misses

    @property
    def diagnostic_hits(self) -> int:
        with self._lock:
            return self._diagnostic_hits

    @property
    def diagnostic_misses(self) -> int:
        with self._lock:
            return self._diagnostic_misses

    @property
    def diagnostic_len(self) -> int:
        with self._lock:
            return len(self._diagnostic_store)

    def __len__(self) -> int:
        with self._lock:
            return len(self._store)

    def get(self, key: AhdCacheKey) -> AhdInferenceResult | None:
        """Mengambil hasil display cache jika cocok persis dan memindahkannya ke posisi terbaru (MRU)."""
        with self._lock:
            result = self._store.get(key)
            if result is None:
                self._misses += 1
                return None
            # Pastikan tidak mengembalikan entri basi jika fingerprint/parameter/mode tidak cocok
            if (
                result.model_fingerprint != key.model_fingerprint
                or result.params.imgsz != key.imgsz
                or round(result.params.conf, 6) != key.conf
                or round(result.params.iou, 6) != key.iou
                or result.params.preprocessing_mode != key.preprocessing_mode
                or result.params.scan_mode != key.scan_mode
                or result.params.color_variant != key.color_variant
                or (int(result.params.orientation_deg) % 360) != key.orientation_deg
                or result.dimensions != (key.width, key.height)
            ):
                del self._store[key]
                self._misses += 1
                return None
            self._store.move_to_end(key)
            self._hits += 1
            return result

    def put(self, key: AhdCacheKey, result: AhdInferenceResult) -> None:
        """Menyimpan hasil inferensi ke display cache dan membuang entri terlama bila penuh."""
        with self._lock:
            self._store[key] = result
            self._store.move_to_end(key)
            while len(self._store) > self._max_entries:
                self._store.popitem(last=False)

    def get_diagnostic(self, key: AhdDiagnosticCacheKey) -> AhdInferenceResult | None:
        """Mengambil hasil cache diagnostik (terpisah dari ``conf``) jika konfigurasi cocok."""
        with self._lock:
            result = self._diagnostic_store.get(key)
            if result is None:
                self._diagnostic_misses += 1
                return None
            if (
                result.model_fingerprint != key.model_fingerprint
                or result.params.imgsz != key.imgsz
                or round(result.params.iou, 6) != key.iou
                or result.params.preprocessing_mode != key.preprocessing_mode
                or result.params.scan_mode != key.scan_mode
                or result.params.color_variant != key.color_variant
                or (int(result.params.orientation_deg) % 360) != key.orientation_deg
                or result.dimensions != (key.width, key.height)
            ):
                del self._diagnostic_store[key]
                self._diagnostic_misses += 1
                return None
            self._diagnostic_store.move_to_end(key)
            self._diagnostic_hits += 1
            return result

    def put_diagnostic(self, key: AhdDiagnosticCacheKey, result: AhdInferenceResult) -> None:
        """Menyimpan kandidat diagnostik ke diagnostic cache terpisah (bounded LRU)."""
        with self._lock:
            self._diagnostic_store[key] = result
            self._diagnostic_store.move_to_end(key)
            while len(self._diagnostic_store) > self._max_entries:
                self._diagnostic_store.popitem(last=False)

    def invalidate_source(self, normalized_path: str) -> int:
        """Menghapus seluruh entri display & diagnostic cache dari path berkas tertentu."""
        target = str(normalized_path).strip()
        if not target:
            return 0
        with self._lock:
            to_del = [
                k
                for k in self._store
                if k.source_file_identity.startswith(f"{target}|") or k.source_file_identity == target
            ]
            for k in to_del:
                del self._store[k]
            diag_del = [
                k
                for k in self._diagnostic_store
                if k.source_file_identity.startswith(f"{target}|") or k.source_file_identity == target
            ]
            for k in diag_del:
                del self._diagnostic_store[k]
            return len(to_del) + len(diag_del)

    def invalidate_mismatched_model(self, active_model_fingerprint: str) -> int:
        """Menghapus entri display & diagnostic cache dari versi/checkpoint model lama."""
        with self._lock:
            to_del = [k for k in self._store if k.model_fingerprint != active_model_fingerprint]
            for k in to_del:
                del self._store[k]
            diag_del = [
                k for k in self._diagnostic_store if k.model_fingerprint != active_model_fingerprint
            ]
            for k in diag_del:
                del self._diagnostic_store[k]
            return len(to_del) + len(diag_del)

    def invalidate_mismatched_params(self, params: AhdInferenceParams) -> int:
        """Menghapus entri display cache yang parameternya tidak sesuai konfigurasi aktif."""
        c_conf = round(float(params.conf), 6)
        c_iou = round(float(params.iou), 6)
        c_pre = str(params.preprocessing_mode)
        c_mode = str(params.scan_mode)
        c_color = str(params.color_variant)
        c_rot = int(params.orientation_deg) % 360
        with self._lock:
            to_del = [
                k
                for k in self._store
                if k.imgsz != int(params.imgsz)
                or k.conf != c_conf
                or k.iou != c_iou
                or k.preprocessing_mode != c_pre
                or k.scan_mode != c_mode
                or k.color_variant != c_color
                or k.orientation_deg != c_rot
            ]
            for k in to_del:
                del self._store[k]
            return len(to_del)

    def clear(self) -> None:
        """Mengosongkan seluruh display cache maupun diagnostic cache."""
        with self._lock:
            self._store.clear()
            self._diagnostic_store.clear()
