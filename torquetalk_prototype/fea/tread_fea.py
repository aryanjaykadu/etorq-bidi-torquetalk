"""E-TORQ BiDi tread-block FEA, solved with ANSYS Mechanical APDL (Student 2026 R1) in batch.

Model (units mm, N, MPa):
  * a row of 3 tread blocks + 2 grooves on a base (undertread) layer; half-width model,
    symmetry at y = 0 (block centreline), base bonded to the belt (z = 0 fixed)
  * hyperelastic rubber (Mooney-Rivlin), SOLID185 mixed u-P, large deformation (NLGEOM)
  * rigid road (TARGE170 + pilot) in frictional contact (mu 1.0) with the block tops (CONTA174)
  * load step 1: road pressed down with a constant contact force (~0.3 MPa)
  * load step 2: road sheared +d (drive) or -d (regen) at constant vertical force
Geometry options: directional wall angles, single/double chamfers, groove tie-bars,
centre sipe (zero-thickness slit with frictional face contact), wear depth.

Output: tangential stiffness K = |Fx| / d of the 3-block row, per case.
"""
from __future__ import annotations

import json
import math
import os
import subprocess
import sys
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUNS = HERE / "runs"
AWP = r"C:\Program Files\ANSYS Inc\ANSYS Student\v261"
EXE = AWP + r"\ansys\bin\winx64\ANSYS261.exe"

DX, DY, DZ_BASE, DZ_TREAD = 0.5, 1.0, 0.5, 0.25


@dataclass
class Case:
    name: str
    tread_new: float = 5.5          # new tread depth (mm)
    wear_mm: float = 0.0            # tread removed from the top
    base_t: float = 2.0             # undertread thickness
    block_len: float = 12.0         # circumferential block length at the new top
    groove: float = 4.0             # groove width at the new top
    half_width: float = 10.0        # half of a 20 mm wide block (symmetry at y = 0)
    n_blocks: int = 3
    wall_left_deg: float = 5.0      # leading wall draft
    wall_right_deg: float = 20.0    # trailing wall draft (buttress) — directional pattern
    chamfer_left: float = 0.8
    chamfer_right: float = 0.0
    tiebar_h: float = 0.0           # tie-bar height above groove bottom (0 = none)
    tiebar_half_w: float = 2.0      # tie-bar half-width (4 mm wide bar at block centreline)
    sipe_depth: float = 0.0         # centre sipe bottom, depth from the new top (0 = none)
    sipe_top_depth: float = 0.0     # where the sipe starts below the new top (>0 = hidden / emerging sipe)
    plots: bool = False             # write ANSYS contour PNGs
    hidden_groove_w: float = 0.0    # emerging-groove width (0 = none)
    hidden_groove_top: float = 2.75 # depth below the new top where the hidden groove starts
    hidden_groove_bot: float = 5.0  # depth below the new top where it ends
    mu_road: float = 1.0
    mu_sipe: float = 0.8
    pressure: float = 0.30          # nominal contact pressure on the new block tops (MPa)
    shear: float = 0.30             # road shear displacement (mm), sign = direction
    cap: tuple = (0.55, 0.10)       # Mooney-Rivlin C10, C01 of the tread cap (G ~ 1.3 MPa)
    base: tuple = (0.42, 0.08)      # Cool-Base


# ----------------------------------------------------------------------------- mesh
def build_mesh(c: Case):
    H, h = c.tread_new, c.tread_new - c.wear_mm
    tb = c.base_t
    z_top_new, z_top = tb + H, tb + h
    nzb = round(tb / DZ_BASE)
    nzt = max(1, round(h / DZ_TREAD))
    zs = [i * DZ_BASE for i in range(nzb + 1)] + [tb + (i + 1) * h / nzt for i in range(nzt)]
    nz = len(zs) - 1
    ny = round(c.half_width / DY)
    ys = [j * DY for j in range(ny + 1)]
    nb_cols, ng_cols, ne_cols = round(c.block_len / DX), round(c.groove / DX), round(c.groove / 2 / DX)
    tl, tr = math.tan(math.radians(c.wall_left_deg)), math.tan(math.radians(c.wall_right_deg))

    # segments along x: end, block, groove, block, groove, block, end
    segs = [("end", ne_cols)]
    for b in range(c.n_blocks):
        segs.append(("block", nb_cols))
        segs.append(("groove" if b < c.n_blocks - 1 else "end", ng_cols if b < c.n_blocks - 1 else ne_cols))
    # top-of-tread x positions of every wall
    x = 0.0
    seg_x = []
    for kind, n in segs:
        w = c.block_len if kind == "block" else (c.groove if kind == "groove" else c.groove / 2)
        seg_x.append((kind, n, x, x + w))
        x += w

    def wall_x(seg_idx: int, side: str, z: float) -> float:
        """x of a block wall at height z (walls lean outwards towards the base)."""
        kind, n, x0, x1 = seg_x[seg_idx]
        depth = max(0.0, z_top_new - max(z, tb))
        return x0 - depth * tl if side == "L" else x1 + depth * tr

    # node x-columns: global column index -> function of z
    col_map = []  # (seg_idx, local_col, n_cols)
    for si, (kind, n, x0, x1) in enumerate(seg_x):
        start = 0 if si == 0 else 1
        for k in range(start, n + 1):
            col_map.append((si, k, n))
    ncol = len(col_map) - 1

    def node_x(ci: int, z: float) -> float:
        si, k, n = col_map[ci]
        kind, _, x0, x1 = seg_x[si]
        if kind == "block":
            xl, xr = wall_x(si, "L", z), wall_x(si, "R", z)
        else:
            xl = wall_x(si - 1, "R", z) if si > 0 else seg_x[0][2] - 0.0
            xr = wall_x(si + 1, "L", z) if si + 1 < len(seg_x) else seg_x[-1][3]
            if si == 0:
                xl = min(seg_x[0][2], xr - 0.5)
            if si == len(seg_x) - 1:
                xr = max(seg_x[-1][3], xl + 0.5)
        return xl + (xr - xl) * k / n

    def cell_kind(ci: int) -> tuple:
        si, k, n = col_map[ci + 1]
        if k == 0:  # first column of a segment belongs to the previous segment's end
            si -= 1
        return seg_x[si][0], si

    nid = lambda i, j, k: 1 + i + (ncol + 1) * (j + (ny + 1) * k)
    # which cells exist
    elems, used = [], set()
    block_cols = {}
    for i in range(ncol):
        kind, si = cell_kind(i)
        block_cols.setdefault(si, []).append(i)
    sipe_planes = {}
    for si, cols in block_cols.items():
        if seg_x[si][0] == "block":
            sipe_planes[si] = cols[0] + len(cols) // 2  # node column index of the sipe plane
    z_sipe_bot = z_top_new - c.sipe_depth
    sipe_active = c.sipe_depth > 0 and z_top > z_sipe_bot + 1e-9
    chamfer_l, chamfer_r = max(0.0, c.chamfer_left - c.wear_mm), max(0.0, c.chamfer_right - c.wear_mm)

    cells = []
    for k in range(nz):
        zc = 0.5 * (zs[k] + zs[k + 1])
        for j in range(ny):
            yc = 0.5 * (ys[j] + ys[j + 1])
            for i in range(ncol):
                kind, si = cell_kind(i)
                if zs[k] < tb - 1e-9:
                    mat = 2
                elif kind == "block":
                    mat = 1
                    # chamfers (staircase), measured from the current top
                    xc = 0.5 * (node_x(i, zc) + node_x(i + 1, zc))
                    dl, dr = xc - wall_x(si, "L", zc), wall_x(si, "R", zc) - xc
                    dtop = z_top - zc
                    if chamfer_l > 0 and dl + dtop < chamfer_l:
                        continue
                    if chamfer_r > 0 and dr + dtop < chamfer_r:
                        continue
                    # emerging (hidden) groove: void channel at the block centre, molded below the surface
                    if c.hidden_groove_w > 0:
                        xmid = 0.5 * (wall_x(si, "L", zc) + wall_x(si, "R", zc))
                        zg_top, zg_bot = z_top_new - c.hidden_groove_top, z_top_new - c.hidden_groove_bot
                        if abs(xc - xmid) < c.hidden_groove_w / 2 and zg_bot < zc < zg_top + 1e-9:
                            continue
                elif kind == "groove" and c.tiebar_h > 0 and zc < tb + c.tiebar_h and yc < c.tiebar_half_w:
                    mat = 1
                else:
                    continue
                cells.append((i, j, k, mat))

    # sipe: slit between z_sipe_bot and z_sipe_top (a hidden/emerging sipe starts below the
    # new surface); nodes on the slit plane are duplicated for the right-hand cells
    DUP = 2_000_000
    k_sipe = min(range(len(zs)), key=lambda kk: abs(zs[kk] - z_sipe_bot))
    z_sipe_top = z_top_new - c.sipe_top_depth
    sipe_open = z_sipe_top >= z_top - 1e-9
    k_t = min(range(len(zs)), key=lambda kk: abs(zs[kk] - min(z_sipe_top, z_top)))
    k_upper = k_t + 1 if sipe_open else k_t        # duplicated node layers: k_sipe < cc < k_upper
    if sipe_active and k_t <= k_sipe:
        sipe_active = False

    def conn(i, j, k):
        base = [(i, j, k), (i + 1, j, k), (i + 1, j + 1, k), (i, j + 1, k),
                (i, j, k + 1), (i + 1, j, k + 1), (i + 1, j + 1, k + 1), (i, j + 1, k + 1)]
        ids = []
        _, si = cell_kind(i)
        for (a, b, cc) in base:
            n = nid(a, b, cc)
            if sipe_active and si in sipe_planes and a == sipe_planes[si] and i == sipe_planes[si] and k_sipe < cc < k_upper:
                n += DUP  # this cell is on the right of the slit
            ids.append(n)
        return ids

    for (i, j, k, mat) in cells:
        ids = conn(i, j, k)
        used.update(ids)
        elems.append((mat, ids))

    def coord(n):
        base = n - DUP if n > DUP else n
        b = base - 1
        i = b % (ncol + 1)
        j = (b // (ncol + 1)) % (ny + 1)
        k = b // ((ncol + 1) * (ny + 1))
        return node_x(i, zs[k]), ys[j], zs[k]

    nodes = {n: coord(n) for n in used}

    # road contact faces = top faces of cells whose top is the current top
    cell_set = {(i, j, k) for (i, j, k, _) in cells}
    top_faces = []
    for (i, j, k, mat) in cells:
        if abs(zs[k + 1] - z_top) < 1e-9 and (i, j, k + 1) not in cell_set:
            ids = conn(i, j, k)
            top_faces.append(ids[4:8])  # +z normal order
    # sipe contact faces
    sipe_c, sipe_t = [], []
    if sipe_active:
        for si, pc in sipe_planes.items():
            for (i, j, k, mat) in cells:
                if k < k_sipe or k >= k_t:
                    continue
                if i == pc - 1:   # left of slit: +x face
                    ids = conn(i, j, k)
                    sipe_c.append([ids[1], ids[2], ids[6], ids[5]])
                if i == pc:       # right of slit: -x face (target)
                    ids = conn(i, j, k)
                    sipe_t.append([ids[0], ids[4], ids[7], ids[3]])
    top_area = 0.0
    for f in top_faces:
        p = [nodes[n] for n in f]
        top_area += abs((p[1][0] - p[0][0]) * (p[3][1] - p[0][1]))
    xmin = min(v[0] for v in nodes.values())
    xmax = max(v[0] for v in nodes.values())
    return dict(nodes=nodes, elems=elems, top=top_faces, sipe_c=sipe_c, sipe_t=sipe_t,
                z_top=z_top, top_area=top_area, xmin=xmin, xmax=xmax, ny=ny, half_width=c.half_width,
                n_nodes=len(nodes), n_elems=len(elems))


# ------------------------------------------------------------------------- APDL deck
def write_deck(c: Case, m: dict, path: Path) -> None:
    L = []
    w = L.append
    w("/BATCH\n/NERR,200,99999999\n/PREP7")
    w("ET,1,SOLID185\nKEYOPT,1,6,1")                # mixed u-P for near-incompressible rubber
    w("ET,2,TARGE170\nET,3,CONTA174\nKEYOPT,3,2,0\nKEYOPT,3,9,0\nKEYOPT,3,10,2")
    w("ET,4,TARGE170\nET,5,CONTA174\nKEYOPT,5,2,0\nKEYOPT,5,10,2")
    for mid, (c10, c01) in ((1, c.cap), (2, c.base)):
        w(f"TB,HYPE,{mid},,2,MOONEY\nTBDATA,1,{c10},{c01},0.001")
    w(f"MP,MU,3,{c.mu_road}\nMP,MU,5,{c.mu_sipe}")
    w("R,3\nR,5")
    for n, (x, y, z) in sorted(m["nodes"].items()):
        w(f"N,{n},{x:.9f},{y:.9f},{z:.9f}")
    w("TYPE,1\nREAL,1")
    for mid in (1, 2):
        w(f"MAT,{mid}")
        for mat, ids in m["elems"]:
            if mat == mid:
                w(f"E,{','.join(map(str, ids))}")
    # rigid road: target quad slightly below the top (small initial penetration -> stable start)
    zt = m["z_top"] - 0.005
    x0, x1, y1 = m["xmin"] - 5, m["xmax"] + 5, m["half_width"] + 3
    base = 9_000_000
    w(f"N,{base+1},{x0},{-3},{zt}\nN,{base+2},{x0},{y1},{zt}\nN,{base+3},{x1},{y1},{zt}\nN,{base+4},{x1},{-3},{zt}")
    w(f"N,{base+9},{0.5*(x0+x1)},0,{zt}")
    w("TYPE,2\nREAL,3\nMAT,3\nTSHAP,QUAD")
    w(f"E,{base+1},{base+2},{base+3},{base+4}")
    w(f"TSHAP,PILO\nE,{base+9}")
    w("TYPE,3\nREAL,3\nMAT,3")
    for f in m["top"]:
        w(f"E,{','.join(map(str, f))}")
    if m["sipe_c"]:
        w("TYPE,4\nREAL,5\nMAT,5\nTSHAP,QUAD")
        for f in m["sipe_t"]:
            w(f"E,{','.join(map(str, f))}")
        w("TYPE,5\nREAL,5\nMAT,5")
        for f in m["sipe_c"]:
            w(f"E,{','.join(map(str, f))}")
    w("FINISH\n/SOLU\nANTYPE,STATIC\nNLGEOM,ON\nNROPT,UNSYM\nAUTOTS,ON\nOUTRES,ALL,LAST")
    w("NSEL,S,LOC,Z,0\nD,ALL,UX,0\nD,ALL,UY,0\nD,ALL,UZ,0")       # bonded to the belt
    w("NSEL,S,LOC,Y,0\nNSEL,R,NODE,,1,8999999\nD,ALL,UY,0\nALLSEL")  # symmetry at block centreline
    fz = c.pressure * c.n_blocks * c.block_len * c.half_width          # same load per block for every wear state
    p = base + 9
    w(f"D,{p},UX,0\nD,{p},UY,0\nD,{p},ROTX,0\nD,{p},ROTY,0\nD,{p},ROTZ,0")
    w(f"F,{p},FZ,{-fz:.6f}")
    w("NSUBST,4,100,2\nTIME,1\nSOLVE")
    w(f"DDELE,{p},UX\nD,{p},UX,{c.shear}")
    w("NSUBST,4,100,2\nTIME,2\nSOLVE\nFINISH")
    w("/POST1\nSET,1,LAST")
    w(f"*GET,UZ1,NODE,{p},U,Z")
    w("SET,2,LAST")
    w(f"*GET,FX2,NODE,{p},RF,FX\n*GET,UZ2,NODE,{p},U,Z\n*GET,UX2,NODE,{p},U,X")
    w("*CFOPEN,result,txt")
    w("*VWRITE,FX2,UX2,UZ1,UZ2\n(4E20.10)")
    w("*CFCLOS")
    if getattr(c, "plots", False):
        # ANSYS-native contour images of the sheared state (shear strain + von Mises)
        w("/GFILE,1600\n/RGB,INDEX,100,100,100,0\n/RGB,INDEX,0,0,0,15\n/PLOPTS,INFO,3\n/PLOPTS,DATE,0")
        w("/VIEW,1,1,-1.2,0.9\n/ANG,1\n/AUTO,1\n/DSCALE,1,3\nESEL,S,TYPE,,1")
        w("/SHOW,PNG\n/TITLE,E-TORQ BiDi tread blocks - shear strain EPEL XZ (regen/drive shear 0.3 mm, x3 scale)")
        w("PLNSOL,EPEL,XZ\n/SHOW,CLOSE")
        w("/SHOW,PNG\n/TITLE,E-TORQ BiDi tread blocks - von Mises stress (MPa)")
        w("PLNSOL,S,EQV\n/SHOW,CLOSE\nALLSEL")
    w("FINISH")
    path.write_text("\n".join(L) + "\n", encoding="ascii")


def run_case(c: Case, force: bool = False) -> dict:
    d = RUNS / c.name
    res_json = d / "result.json"
    if res_json.exists() and not force:
        return json.loads(res_json.read_text())
    d.mkdir(parents=True, exist_ok=True)
    m = build_mesh(c)
    write_deck(c, m, d / "model.inp")
    env = dict(os.environ, AWP_ROOT261=AWP, ANSYS261_DIR=AWP + r"\ANSYS")
    for f in d.glob("file.*"):
        try: f.unlink()
        except OSError: pass
    (d / "result.txt").unlink(missing_ok=True)
    t0 = time.time()
    subprocess.run([EXE, "-b", "-i", str(d / "model.inp"), "-o", str(d / "solve.out"), "-dir", str(d), "-np", "4"],
                   env=env, cwd=d, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    dt = time.time() - t0
    out = {"case": asdict(c), "nodes": m["n_nodes"], "elements": m["n_elems"], "top_area": m["top_area"],
           "solve_s": round(dt, 1), "ok": False}
    rt = d / "result.txt"
    if rt.exists():
        vals = [float(v) for v in rt.read_text().split()]
        if len(vals) >= 4 and abs(vals[1] - c.shear) < 1e-6:
            fx, ux, uz1, uz2 = vals[:4]
            out.update(ok=True, fx=fx, ux=ux, uz_press=uz1, uz_shear=uz2, k=abs(fx) / abs(c.shear))
    if not out["ok"]:
        txt = (d / "solve.out").read_text(errors="ignore") if (d / "solve.out").exists() else ""
        errs = [ln.strip() for ln in txt.splitlines() if "*** ERROR" in ln]
        idx = txt.find("*** ERROR")
        out["error"] = txt[idx: idx + 600] if idx >= 0 else "no result file"
    res_json.write_text(json.dumps(out, indent=1))
    for f in d.glob("file.*"):           # keep the folder small (results are in result.json)
        if f.suffix.lower() in (".rst", ".esav", ".full", ".emat", ".osav", ".mntr", ".page", ".db", ".ldhi", ".rdb"):
            try: f.unlink()
            except OSError: pass
    return out


if __name__ == "__main__":
    c = Case(name=sys.argv[1] if len(sys.argv) > 1 else "smoke_bidi", tiebar_h=1.5, chamfer_right=0.8, sipe_depth=2.75)
    m = build_mesh(c)
    print(f"mesh: {m['n_nodes']} nodes, {m['n_elems']} elements, {len(m['top'])} road faces, {len(m['sipe_c'])} sipe faces")
    r = run_case(c, force=True)
    print(json.dumps({k: v for k, v in r.items() if k != "case"}, indent=1))
