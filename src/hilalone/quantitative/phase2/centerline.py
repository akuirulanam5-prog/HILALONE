"""Ekstraksi centerline terurut (P0 -> Pn), pemangkasan cabang noise terkontrol, dan panjang sabit.

Bekerja pada crop bounding box dari mask komponen utama agar sangat cepat dan hemat RAM
bahkan pada citra astronomi resolusi tinggi (>20 MP).
"""

from __future__ import annotations

import heapq
import math

import numpy as np
from skimage.morphology import skeletonize

from hilalone.quantitative.phase2.models import CenterlineResult, PixelScaleCalibration

_SQRT2 = math.sqrt(2.0)
_NEIGHBORS_8 = (
    (-1, -1, _SQRT2),
    (-1, 0, 1.0),
    (-1, 1, _SQRT2),
    (0, -1, 1.0),
    (0, 1, 1.0),
    (1, -1, _SQRT2),
    (1, 0, 1.0),
    (1, 1, _SQRT2),
)


def _build_skeleton_graph(
    coords_yx: np.ndarray,
    *,
    scale_x: float = 1.0,
    scale_y: float = 1.0,
) -> list[list[tuple[int, float, float]]]:
    """Membangun adjacency list 8-connected: ``(neighbor_idx, dist_px, dist_cal)``."""
    n = int(coords_yx.shape[0])
    index_map = {(int(coords_yx[i, 0]), int(coords_yx[i, 1])): i for i in range(n)}
    adj: list[list[tuple[int, float, float]]] = [[] for _ in range(n)]
    for i in range(n):
        y, x = int(coords_yx[i, 0]), int(coords_yx[i, 1])
        for dy, dx, d_px in _NEIGHBORS_8:
            j = index_map.get((y + dy, x + dx))
            if j is not None:
                d_cal = math.hypot(dx * scale_x, dy * scale_y)
                adj[i].append((j, d_px, d_cal))
    return adj


def _prune_short_spurs(
    coords_yx: np.ndarray,
    min_spur_length_px: float,
) -> tuple[np.ndarray, int]:
    """Memangkas cabang spur pendek (derajat 1 hingga simpul percabangan) secara terkontrol.

    Tidak pernah menghapus skeleton utama (selalu menyisakan komponen inti).
    """
    if coords_yx.shape[0] <= 3 or min_spur_length_px <= 0:
        return coords_yx, 0

    active = np.ones(coords_yx.shape[0], dtype=bool)
    adj = _build_skeleton_graph(coords_yx)
    pruned_total = 0

    for _ in range(6):
        deg = np.array(
            [sum(1 for nb, _, _ in adj[i] if active[nb]) if active[i] else 0 for i in range(len(adj))],
            dtype=np.int32,
        )
        endpoints = [i for i in range(len(adj)) if active[i] and deg[i] == 1]
        if len(endpoints) <= 2:
            break

        removed_any = False
        # Urutkan spur dari terpendek agar cabang utama tidak terpotong
        candidate_spurs: list[tuple[float, list[int]]] = []
        for ep in endpoints:
            branch: list[int] = [ep]
            length = 0.0
            cur = ep
            prev = -1
            hit_junction = False
            while True:
                nbs = [(nb, dpx) for nb, dpx, _ in adj[cur] if active[nb] and nb != prev]
                if len(nbs) != 1:
                    hit_junction = len(nbs) >= 2
                    break
                nxt, dpx = nbs[0]
                length += dpx
                if deg[nxt] >= 3:
                    hit_junction = True
                    break
                branch.append(nxt)
                prev = cur
                cur = nxt
                if length > min_spur_length_px:
                    break
            if hit_junction and length <= min_spur_length_px:
                candidate_spurs.append((length, branch))

        if not candidate_spurs:
            break
        candidate_spurs.sort(key=lambda item: item[0])
        # Pastikan tidak menghapus seluruh endpoint (sisakan minimal 2)
        remaining_ep = len(endpoints)
        for _len, branch in candidate_spurs:
            if remaining_ep <= 2:
                break
            if int(np.count_nonzero(active)) - len(branch) < 3:
                break
            for node in branch:
                if active[node]:
                    active[node] = False
                    pruned_total += 1
                    removed_any = True
            remaining_ep -= 1
        if not removed_any:
            break

    return coords_yx[active], pruned_total


def _dijkstra(
    adj: list[list[tuple[int, float, float]]],
    start: int,
) -> tuple[np.ndarray, np.ndarray]:
    """Menjalankan Dijkstra berdasarkan jarak piksel (8-connected)."""
    n = len(adj)
    dist = np.full(n, np.inf, dtype=np.float64)
    parent = np.full(n, -1, dtype=np.int32)
    dist[start] = 0.0
    heap: list[tuple[float, int]] = [(0.0, start)]
    while heap:
        d, u = heapq.heappop(heap)
        if d > dist[u] + 1e-12:
            continue
        for v, w_px, _ in adj[u]:
            nd = d + w_px
            if nd < dist[v] - 1e-12:
                dist[v] = nd
                parent[v] = u
                heapq.heappush(heap, (nd, v))
    return dist, parent


def _reconstruct_path(parent: np.ndarray, start: int, end: int) -> list[int]:
    path: list[int] = []
    cur = int(end)
    guard = len(parent) + 2
    while cur != -1 and guard > 0:
        path.append(cur)
        if cur == start:
            break
        cur = int(parent[cur])
        guard -= 1
    path.reverse()
    return path


def extract_centerline(
    primary_mask: np.ndarray,
    *,
    min_spur_length_px: float = 4.0,
    manual_endpoint_a: tuple[float, float] | None = None,
    manual_endpoint_b: tuple[float, float] | None = None,
    calibration: PixelScaleCalibration | None = None,
) -> CenterlineResult:
    """Mengekstrak centerline terurut ``P0 -> Pn`` dari mask komponen utama."""
    cal = calibration or PixelScaleCalibration()
    sx = float(cal.scale_x) if cal.enabled else 1.0
    sy = float(cal.scale_y) if cal.enabled else 1.0
    warnings: list[str] = []

    ys, xs = np.nonzero(primary_mask)
    if ys.size == 0:
        return CenterlineResult(
            points_xy=(),
            arc_positions_px=(),
            arc_positions_cal=(),
            endpoint_a=None,
            endpoint_b=None,
            endpoints_manual=False,
            path_length_px=None,
            path_length_cal=None,
            chord_length_px=None,
            chord_length_cal=None,
            skeleton_pixel_count=0,
            pruned_spur_pixels=0,
            warnings=("Mask kosong; centerline tidak dapat diekstrak.",),
        )

    # Crop ketat dengan padding 2 px untuk skeletonize yang cepat & akurat
    h, w = primary_mask.shape
    y0 = max(0, int(ys.min()) - 2)
    y1 = min(h, int(ys.max()) + 3)
    x0 = max(0, int(xs.min()) - 2)
    x1 = min(w, int(xs.max()) + 3)
    sub_mask = np.asarray(primary_mask[y0:y1, x0:x1], dtype=bool)

    skel = skeletonize(sub_mask)
    sy_idx, sx_idx = np.nonzero(skel)
    if sy_idx.size == 0:
        # Fallback jika mask 1 piksel
        sy_idx, sx_idx = np.nonzero(sub_mask)

    coords_yx = np.column_stack([sy_idx + y0, sx_idx + x0])
    raw_skel_count = int(coords_yx.shape[0])

    if raw_skel_count == 1:
        px, py = float(coords_yx[0, 1]), float(coords_yx[0, 0])
        warnings.append("Skeleton hanya memiliki 1 piksel; panjang sabit tidak dapat diukur secara akurat.")
        return CenterlineResult(
            points_xy=((px, py),),
            arc_positions_px=(0.0,),
            arc_positions_cal=(0.0,),
            endpoint_a=(px, py),
            endpoint_b=(px, py),
            endpoints_manual=False,
            path_length_px=0.0,
            path_length_cal=0.0,
            chord_length_px=0.0,
            chord_length_cal=0.0,
            skeleton_pixel_count=1,
            pruned_spur_pixels=0,
            warnings=tuple(warnings),
        )

    pruned_yx, pruned_cnt = _prune_short_spurs(coords_yx, min_spur_length_px=float(min_spur_length_px))
    adj = _build_skeleton_graph(pruned_yx, scale_x=sx, scale_y=sy)
    n_nodes = len(adj)

    # Pastikan kita bekerja pada komponen terhubung terbesar dari skeleton
    visited = np.zeros(n_nodes, dtype=bool)
    best_comp: list[int] = []
    for i in range(n_nodes):
        if visited[i]:
            continue
        stack = [i]
        visited[i] = True
        comp = []
        while stack:
            u = stack.pop()
            comp.append(u)
            for v, _, _ in adj[u]:
                if not visited[v]:
                    visited[v] = True
                    stack.append(v)
        if len(comp) > len(best_comp):
            best_comp = comp

    if len(best_comp) < n_nodes:
        warnings.append("Skeleton terpecah kecil; hanya cabang terpanjang utama yang digunakan.")
        comp_set = set(best_comp)
        pruned_yx = pruned_yx[sorted(comp_set)]
        adj = _build_skeleton_graph(pruned_yx, scale_x=sx, scale_y=sy)
        n_nodes = len(adj)

    endpoints_manual = False
    if manual_endpoint_a is not None and manual_endpoint_b is not None:
        endpoints_manual = True
        ax, ay = float(manual_endpoint_a[0]), float(manual_endpoint_a[1])
        bx, by = float(manual_endpoint_b[0]), float(manual_endpoint_b[1])
        pts_xy_arr = np.column_stack([pruned_yx[:, 1].astype(np.float64), pruned_yx[:, 0].astype(np.float64)])
        da = np.hypot(pts_xy_arr[:, 0] - ax, pts_xy_arr[:, 1] - ay)
        db = np.hypot(pts_xy_arr[:, 0] - bx, pts_xy_arr[:, 1] - by)
        start_idx = int(np.argmin(da))
        end_idx = int(np.argmin(db))
        if float(da[start_idx]) > 8.0 or float(db[end_idx]) > 8.0:
            warnings.append(
                f"Endpoint manual agak jauh dari skeleton (snap distance A={da[start_idx]:.1f} px, B={db[end_idx]:.1f} px)."
            )
        dist_from_a, parent_a = _dijkstra(adj, start_idx)
        if not math.isfinite(float(dist_from_a[end_idx])):
            warnings.append("Endpoint manual tidak terhubung pada skeleton; fallback ke deteksi otomatis.")
            endpoints_manual = False
        else:
            path_nodes = _reconstruct_path(parent_a, start_idx, end_idx)

    if not endpoints_manual:
        # Dua kali Dijkstra untuk menemukan diameter (jalur geodesik terpanjang) skeleton
        d0, _ = _dijkstra(adj, 0)
        finite0 = np.where(np.isfinite(d0), d0, -1.0)
        ep_a_idx = int(np.argmax(finite0))
        d1, parent1 = _dijkstra(adj, ep_a_idx)
        finite1 = np.where(np.isfinite(d1), d1, -1.0)
        ep_b_idx = int(np.argmax(finite1))
        path_nodes = _reconstruct_path(parent1, ep_a_idx, ep_b_idx)

    # Susun urutan P0 -> Pn konsisten (dari ujung dengan y lebih kecil, lalu x lebih kecil)
    if len(path_nodes) >= 2 and not endpoints_manual:
        p0 = pruned_yx[path_nodes[0]]
        pn = pruned_yx[path_nodes[-1]]
        if (int(pn[0]), int(pn[1])) < (int(p0[0]), int(p0[1])):
            path_nodes.reverse()

    pts_xy: list[tuple[float, float]] = []
    arc_px: list[float] = [0.0]
    arc_cal: list[float] = [0.0]
    for k, node in enumerate(path_nodes):
        y, x = float(pruned_yx[node, 0]), float(pruned_yx[node, 1])
        pts_xy.append((x, y))
        if k > 0:
            px0, py0 = pts_xy[k - 1]
            dx = x - px0
            dy = y - py0
            arc_px.append(arc_px[-1] + math.hypot(dx, dy))
            arc_cal.append(arc_cal[-1] + math.hypot(dx * sx, dy * sy))

    ep_a = pts_xy[0] if pts_xy else None
    ep_b = pts_xy[-1] if pts_xy else None
    path_len_px = float(arc_px[-1]) if arc_px else 0.0
    path_len_cal = float(arc_cal[-1]) if arc_cal else 0.0

    if ep_a is not None and ep_b is not None:
        chord_px = float(math.hypot(ep_b[0] - ep_a[0], ep_b[1] - ep_a[1]))
        chord_cal = float(math.hypot((ep_b[0] - ep_a[0]) * sx, (ep_b[1] - ep_a[1]) * sy))
    else:
        chord_px = None
        chord_cal = None

    if len(pts_xy) < 5:
        warnings.append(f"Centerline sangat pendek ({len(pts_xy)} titik); hasil lengkungan mungkin tidak stabil.")

    return CenterlineResult(
        points_xy=tuple(pts_xy),
        arc_positions_px=tuple(arc_px),
        arc_positions_cal=tuple(arc_cal),
        endpoint_a=ep_a,
        endpoint_b=ep_b,
        endpoints_manual=endpoints_manual,
        path_length_px=path_len_px,
        path_length_cal=path_len_cal,
        chord_length_px=chord_px,
        chord_length_cal=chord_cal,
        skeleton_pixel_count=raw_skel_count,
        pruned_spur_pixels=int(pruned_cnt),
        warnings=tuple(warnings),
    )
