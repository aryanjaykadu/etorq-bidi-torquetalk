"""A2-A3 — full 3D tyre model (90/90-12), generated in Python, solved by ANSYS Mechanical APDL (batch).

Half model (lateral symmetry at the tyre mid-plane y = 0), 360 deg, fine mesh around the contact.
  * rubber: SOLID185 mixed u-P, Mooney-Rivlin, NLGEOM; 4 element layers through the wall
    (liner | cushion | base | tread in the crown; sidewall and hard apex elsewhere)
  * cords: SHELL181 membranes embedded on the carcass and breaker surfaces, layered orthotropic
    sections (+a / -a), bias angle from the pantograph law, per meridian row
  * bead: clamped to the rim (bead face fixed);  road: rigid flat plane (TARGE170 + pilot), CONTA174, mu
Load steps:  1 inflation (inner pressure)  ->  2 road pushed up (vertical load)  ->  3 road sheared (Fx).
Smeared tread: grooves are not modelled here (their effect is the tread-block study); the tread layer uses
the net-to-gross ratio to scale its modulus.
"""
from __future__ import annotations

import json
import math
import os
import subprocess
import time
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from .materials import PLIES, RUBBERS, STRUCTURES, bias_angle

HERE = Path(__file__).resolve().parent
RUNS = HERE / "runs"
AWP = r"C:\Program Files\ANSYS Inc\ANSYS Student\v261"
EXE = AWP + r"\ansys\bin\winx64\ANSYS261.exe"

# ---- 90/90-12 geometry (mm)
R_OUT = 233.4                  # crown outer radius
CARC_A_R, CARC_A_Y = 33.4, 41.0   # carcass-line ellipse semi-axes (radial, lateral)
T_IN = 1.2                     # liner thickness inside the carcass line
Y_BEAD = 27.3                  # half rim width (MT2.15)
NTG = 0.72                     # tread net-to-gross ratio (smeared tread modulus scale)
MAT_IDS = {"liner": 1, "base": 2, "tread": 3, "sidewall": 4, "apex": 5}
SOLID_LAYERS = 4


def t_out(phi_deg: float) -> float:
    """Wall thickness outside the carcass line vs meridian angle (crown 10 mm, sidewall 4 mm, bead 9 mm)."""
    if phi_deg <= 50:
        return 10.0
    if phi_deg <= 70:
        return 10.0 - 6.0 * (phi_deg - 50) / 20
    if phi_deg <= 118:
        return 4.0
    return 4.0 + 5.0 * min(1.0, (phi_deg - 118) / 20)


@dataclass
class TyreModel:
    name: str
    structure: str = "spine"            # baseline | spine
    pressure: float = 0.225             # MPa (2.25 bar)
    n_s: int = 36                       # meridian elements (crown centre -> bead)
    fine_deg: float = 25.0              # +/- fine region around the contact (deg)
    n_fine: int = 40
    n_coarse: int = 40
    mu: float = 1.0
    road_gap: float = 4.0               # initial road clearance below the uninflated crown
    fz_work: float = 1305.0             # working wheel load (N): rear share of scooter + rider + battery
    fz_rated: float = 2315.0            # rated load (N): LI 58 = 236 kg
    d_work: float = 11.0                # step 2 road travel beyond the initial gap (mm)
    d_rated: float = 19.0               # step 5 road travel beyond the initial gap (mm)
    shear: float = 2.0                  # step 4 road shear along x (mm)
    substeps: int = 30
    breaker_phi: float = 55.0           # breaker extends from the crown centre to this meridian angle (deg)
    sidewall_scale: float = 1.0         # sidewall compound modulus scale (softer sidewall < 1)
    phi_b: float = field(init=False)
    r0: float = field(init=False)

    def __post_init__(self):
        self.phi_b = 180 - math.degrees(math.asin(Y_BEAD / CARC_A_Y))
        self.r0 = R_OUT - 10.0 - CARC_A_R

    # ------------------------------------------------------------- section
    def section(self):
        """Node (r, y) for every meridian station i and through-thickness layer l (5 node layers)."""
        phis = np.linspace(0.0, self.phi_b, self.n_s + 1)
        rs, ys = [], []
        for p in phis:
            a = math.radians(p)
            c = np.array([self.r0 + CARC_A_R * math.cos(a), CARC_A_Y * math.sin(a)])
            n = np.array([math.cos(a) / CARC_A_R, math.sin(a) / CARC_A_Y]); n /= np.linalg.norm(n)
            t = t_out(p)
            offs = [-T_IN, 0.0, 0.15 * t, 0.45 * t, t]
            pts = [c + o * n for o in offs]
            rs.append([q[0] for q in pts]); ys.append([q[1] for q in pts])
        return phis, np.array(rs), np.array(ys)

    def thetas(self):
        f = np.linspace(-self.fine_deg, self.fine_deg, self.n_fine + 1)
        c = np.linspace(self.fine_deg, 360 - self.fine_deg, self.n_coarse + 1)[1:-1]
        return np.concatenate([f, c])          # n_fine + n_coarse sectors around (closed ring)

    def material(self, phi_mid: float, layer: int) -> str:
        if layer == 0:
            return "liner"
        if phi_mid > 120:
            return "apex"
        if layer == 3 and phi_mid < 66:
            return "tread"
        if phi_mid < 58:
            return "base"
        return "sidewall"

    # ------------------------------------------------------------- 3D mesh
    def build(self):
        phis, R, Y = self.section()
        th = np.radians(self.thetas())
        ns1, nl, nt = self.n_s + 1, SOLID_LAYERS + 1, len(th)
        nid = lambda i, l, j: 1 + (j % nt) * ns1 * nl + i * nl + l
        nodes = {}
        for j, t in enumerate(th):
            for i in range(ns1):
                for l in range(nl):
                    r = R[i, l]
                    nodes[nid(i, l, j)] = (r * math.sin(t), Y[i, l], -r * math.cos(t))
        solids, meta = [], []
        for j in range(nt):
            for i in range(self.n_s):
                pm = 0.5 * (phis[i] + phis[i + 1])
                for l in range(SOLID_LAYERS):
                    bot = [nid(i, l, j), nid(i + 1, l, j), nid(i + 1, l + 1, j), nid(i, l + 1, j)]
                    top = [nid(i, l, j + 1), nid(i + 1, l, j + 1), nid(i + 1, l + 1, j + 1), nid(i, l + 1, j + 1)]
                    P = [np.array(nodes[n]) for n in bot + top]
                    if np.dot(np.cross(P[1] - P[0], P[3] - P[0]), P[4] - P[0]) < 0:
                        bot, top = bot[::-1], top[::-1]
                    solids.append(bot + top)
                    meta.append((i, l, j, self.material(pm, l), pm))
        # membranes: carcass on node layer 1 everywhere, breaker on node layer 2 in the crown
        shells = []                 # (nodes, section id)
        r_crown = R[0, 1]
        for j in range(nt):
            for i in range(self.n_s):
                pm = 0.5 * (phis[i] + phis[i + 1])
                q = lambda l: [nid(i, l, j), nid(i + 1, l, j), nid(i + 1, l, j + 1), nid(i, l, j + 1)]
                shells.append((q(0), 100 + i))      # cords on the inner surface: pressure acts on cord-backed nodes
                if STRUCTURES[self.structure]["breaker"] and pm < self.breaker_phi:
                    shells.append((q(2), 200 + i))
        sections = {}
        for i in range(self.n_s):
            rm = 0.5 * (R[i, 1] + R[i + 1, 1])
            plies = STRUCTURES[self.structure]["carcass"]
            a = bias_angle(rm, r_crown, PLIES[plies[0]].angle_crown_from_meridian)
            sections[100 + i] = [(plies[k], a if k % 2 == 0 else -a) for k in range(len(plies))]
            br = STRUCTURES[self.structure]["breaker"]
            if br:
                ab = PLIES[br[0]].angle_crown_from_meridian
                sections[200 + i] = [(br[k], ab if k % 2 == 0 else -ab) for k in range(len(br))]
        # pressure faces (inner surface) and road-contact candidate elements (tread, near the bottom)
        inner = {nid(i, 0, j) for i in range(ns1) for j in range(nt)}
        faces = [(0, 1, 2, 3), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7), (4, 5, 6, 7)]
        press = []
        for e, (conn, m) in enumerate(zip(solids, meta)):
            if m[1] == 0:
                for fno, f in enumerate(faces):
                    if all(conn[k] in inner for k in f):
                        press.append((e + 1, fno + 1))
        thdeg = self.thetas()
        contact_elems = [e + 1 for e, m in enumerate(meta)
                         if m[3] == "tread" and abs(((thdeg[m[2]] + 180) % 360) - 180) <= self.fine_deg + 1e-6]
        return dict(nodes=nodes, solids=solids, meta=meta, shells=shells, sections=sections, press=press,
                    contact=contact_elems, outer_nodes={nid(i, 4, j) for i in range(ns1) for j in range(nt)},
                    sym_nodes={nid(0, l, j) for l in range(nl) for j in range(nt)},
                    bead_nodes={nid(self.n_s, l, j) for l in range(nl) for j in range(nt)},
                    phis=phis, R=R, Y=Y, thetas=thdeg, nid=nid, ns1=ns1, nl=nl, nt=nt)

    # ------------------------------------------------------------- APDL deck
    def deck(self, m: dict, target_fz: list[float] | None = None) -> str:
        L = []
        w = L.append
        w("/BATCH\n/NERR,500,99999999\n/PREP7")
        w("ET,1,SOLID185\nKEYOPT,1,6,1")   # B-bar + mixed u-P (enhanced strain was unstable when inflated)
        w("ET,2,SHELL181\nKEYOPT,2,1,1\nKEYOPT,2,3,2\nKEYOPT,2,8,2")   # membrane, all-layer results
        w("ET,3,CONTA174\nKEYOPT,3,2,0\nKEYOPT,3,9,0\nKEYOPT,3,10,2\nET,4,TARGE170")
        for k, mid in MAT_IDS.items():
            rb = RUBBERS[{"base": "base_std", "tread": "tread_cb"}.get(k, k)]
            s = NTG if k == "tread" else (self.sidewall_scale if k == "sidewall" else 1.0)
            w(f"TB,HYPE,{mid},,2,MOONEY\nTBDATA,1,{rb.c10 * s:.5f},{rb.c01 * s:.5f},0.001")
        pm = {}
        for k, (pname, ply) in enumerate(PLIES.items()):
            mid = 20 + k; pm[pname] = mid
            mb = ply.membrane()
            w(f"MP,EX,{mid},{mb['E1']}\nMP,EY,{mid},{mb['E2']}\nMP,EZ,{mid},{mb['E2']}")
            w(f"MP,PRXY,{mid},{mb['nu12']}\nMP,PRYZ,{mid},0.05\nMP,PRXZ,{mid},0.05")
            w(f"MP,GXY,{mid},{mb['G12']}\nMP,GYZ,{mid},{mb['G12']}\nMP,GXZ,{mid},{mb['G12']}")
        w(f"MP,MU,30,{self.mu}")
        for sid, layers in m["sections"].items():
            w(f"SECTYPE,{sid},SHELL")
            for pname, ang in layers:
                w(f"SECDATA,1.0,{pm[pname]},{ang:.3f},3")
            w("SECOFFSET,MID")
        for n, (x, y, z) in sorted(m["nodes"].items()):
            w(f"N,{n},{x:.6f},{y:.6f},{z:.6f}")
        w("NSEL,NONE")
        for n in sorted(m["bead_nodes"]):
            w(f"NSEL,A,NODE,,{n}")
        w("CM,BEAD,NODE\nALLSEL")
        w("TYPE,1")
        cur = None
        for conn, meta in zip(m["solids"], m["meta"]):
            mid = MAT_IDS[meta[3]]
            if mid != cur:
                w(f"MAT,{mid}"); cur = mid
            w("E," + ",".join(map(str, conn)))
        nsol = len(m["solids"])
        w("TYPE,2")
        cur = None
        for conn, sid in m["shells"]:
            if sid != cur:
                w(f"SECNUM,{sid}"); cur = sid
            w("E," + ",".join(map(str, conn)))
        # contact: tread outer faces near the road (ESURF on the selected tread elements + outer nodes)
        w("ESEL,NONE")
        for e in m["contact"]:
            w(f"ESEL,A,ELEM,,{e}")
        w("NSEL,NONE")
        outer = sorted(m["outer_nodes"])
        for n in outer:
            w(f"NSEL,A,NODE,,{n}")
        w("TYPE,3\nREAL,3\nMAT,30\nR,3,0,0,0.1\nESURF\nALLSEL")
        # rigid road + pilot
        z0 = -(R_OUT + self.road_gap)
        b = 900000
        w(f"N,{b+1},-160,-5,{z0}\nN,{b+2},160,-5,{z0}\nN,{b+3},160,90,{z0}\nN,{b+4},-160,90,{z0}\nN,{b+9},0,0,{z0}")
        w(f"TYPE,4\nREAL,3\nMAT,30\nTSHAP,QUAD\nE,{b+1},{b+2},{b+3},{b+4}\nTSHAP,PILO\nE,{b+9}\nALLSEL")
        # surface pressure on the inner faces
        w("FINISH\n/SOLU\nANTYPE,STATIC\nNLGEOM,ON\nNROPT,UNSYM\nAUTOTS,ON\nPRED,OFF\nOUTRES,ALL,ALL\nCNVTOL,F,,0.01")
        for e, f in m["press"]:
            w(f"SFE,{e},{f},PRES,,{self.pressure}")
        for n in sorted(m["sym_nodes"]):
            w(f"D,{n},UY,0")
        for n in sorted(m["bead_nodes"]):
            w(f"D,{n},UX,0,,,,UY,UZ")
        p = b + 9
        w(f"D,{p},UX,0\nD,{p},UY,0\nD,{p},UZ,0\nD,{p},ROTX,0\nD,{p},ROTY,0\nD,{p},ROTZ,0")
        w("NCNV,2")                                         # if a step fails, stop solving but still post-process
        g = self.road_gap
        # 1 inflate
        w("NSUBST,5,50,3\nTIME,1\nSOLVE")
        # 2 road up past the working load (displacement control: stable through first contact)
        w(f"D,{p},UZ,{g + self.d_work}")
        w(f"NSUBST,{self.substeps},{self.substeps * 10},{self.substeps // 2}\nTIME,2\nSOLVE")
        # 3 shear the road (longitudinal stiffness), 4 release it
        w(f"D,{p},UX,{self.shear}\nNSUBST,8,80,4\nTIME,3\nSOLVE")
        w(f"D,{p},UX,0\nNSUBST,4,40,2\nTIME,4\nSOLVE")
        # 5 road up past the rated load
        w(f"D,{p},UZ,{g + self.d_rated}\nNSUBST,{self.substeps},{self.substeps * 10},{self.substeps // 2}\nTIME,5\nSOLVE")
        w("FINISH")
        # ---------------- post
        w("/POST1")
        w("LOCAL,11,1,0,0,0,0,90,0\nCSYS,0")
        w("*GET,NSETS,ACTIVE,0,SET,NSET\n*DIM,PT,,NSETS\n*DIM,PZ,,NSETS\n*DIM,PX,,NSETS\n*DIM,PFX,,NSETS\n*DIM,PFZ,,NSETS\nSET,FIRST")
        w(f"*DO,KK,1,NSETS\n*GET,PT(KK),ACTIVE,0,SET,TIME\n*GET,PZ(KK),NODE,{p},U,Z\n*GET,PX(KK),NODE,{p},U,X")
        w(f"*GET,PFX(KK),NODE,{p},RF,FX\n*GET,PFZ(KK),NODE,{p},RF,FZ")
        # strain + footprint + cord snapshot at every loaded set of steps 2 and 5 (interpolated to target loads)
        w("_SNAP=0\n*IF,PT(KK),GT,1.001,AND,PT(KK),LE,2.0001,THEN\n_SNAP=1\n*ENDIF\n*IF,PT(KK),GT,4.001,THEN\n_SNAP=1\n*ENDIF")
        w("*IF,_SNAP,EQ,1,THEN")
        w("RSYS,11\nESEL,S,TYPE,,1\nETABLE,VO,VOLU")
        for k, c in enumerate(["X", "Y", "Z", "XY", "YZ", "XZ"]):
            w(f"ETABLE,E{k},EPTO,{c}")
        w(f"*DEL,VOA\n*DIM,VOA,,{nsol}\n*VGET,VOA(1),ELEM,1,ETAB,VO")
        for k in range(6):
            w(f"*DEL,EA{k}\n*DIM,EA{k},,{nsol}\n*VGET,EA{k}(1),ELEM,1,ETAB,E{k}")
        w("*CFOPEN,'snap_E%KK%',txt\n*VWRITE,VOA(1),EA0(1),EA1(1),EA2(1),EA3(1),EA4(1),EA5(1)\n(7E16.7)\n*CFCLOS\nRSYS,0")
        w("ESEL,S,TYPE,,3\n*GET,EMX,ELEM,0,NUM,MAX\nETABLE,CP,CONT,PRES\nETABLE,CX,CENT,X\nETABLE,CY,CENT,Y\nETABLE,CS,CONT,STAT")
        w("*DEL,CPA\n*DEL,CXA\n*DEL,CYA\n*DEL,CSA\n*DEL,TYA\n*DIM,CPA,,EMX\n*DIM,CXA,,EMX\n*DIM,CYA,,EMX\n*DIM,CSA,,EMX\n*DIM,TYA,,EMX")
        w("*VGET,CPA(1),ELEM,1,ETAB,CP\n*VGET,CXA(1),ELEM,1,ETAB,CX\n*VGET,CYA(1),ELEM,1,ETAB,CY\n*VGET,CSA(1),ELEM,1,ETAB,CS")
        w("ALLSEL\n*VGET,TYA(1),ELEM,1,ATTR,TYPE")
        w("*CFOPEN,'snap_F%KK%',txt\n*VWRITE,TYA(1),CXA(1),CYA(1),CPA(1),CSA(1)\n(5E16.7)\n*CFCLOS")
        self._write_shell(w, nsol, len(m["shells"]), "'snap_C%KK%'")
        w("*ENDIF\nALLSEL\nSET,NEXT\n*ENDDO")
        w("*CFOPEN,pilot,txt\n*VWRITE,PT(1),PZ(1),PX(1),PFX(1),PFZ(1)\n(5E16.7)\n*CFCLOS")
        w("SET,1,LAST")
        self._write_nodes(w, m, "infl")
        self._write_shell(w, nsol, len(m["shells"]), "cord_infl")
        w("FINISH")
        return "\n".join(L) + "\n"

    @staticmethod
    def _write_nodes(w, m, tag):
        n = len(m["nodes"])
        w(f"*DEL,DXA\n*DEL,DYA\n*DEL,DZA\n*DIM,DXA,,{n}\n*DIM,DYA,,{n}\n*DIM,DZA,,{n}")
        w("*VGET,DXA(1),NODE,1,U,X\n*VGET,DYA(1),NODE,1,U,Y\n*VGET,DZA(1),NODE,1,U,Z")
        w(f"*CFOPEN,disp_{tag},txt\n*VWRITE,DXA(1),DYA(1),DZA(1)\n(3E16.7)\n*CFCLOS")

    @staticmethod
    def _write_shell(w, nsol, nsh, tag):
        # layer-1 stress along the cords (layer coordinate system)
        w(f"ESEL,S,TYPE,,2\nRSYS,LSYS\nLAYER,1\nETABLE,SC1,S,X\nLAYER,2\nETABLE,SC2,S,X\nRSYS,0\n*DEL,SC1A\n*DEL,SC2A")
        w(f"*DIM,SC1A,,{nsol + nsh}\n*DIM,SC2A,,{nsol + nsh}")
        w("*VGET,SC1A(1),ELEM,1,ETAB,SC1\n*VGET,SC2A(1),ELEM,1,ETAB,SC2")
        w(f"*CFOPEN,{tag},txt\n*VWRITE,SC1A({nsol + 1}),SC2A({nsol + 1})\n(2E16.7)\n*CFCLOS\nALLSEL")
        w("*DEL,SC1A\n*DEL,SC2A")

    # ------------------------------------------------------------- run
    def run(self, force: bool = False) -> dict:
        d = RUNS / self.name
        done = d / "mesh.json"
        if done.exists() and (d / "pilot.txt").exists() and not force:
            return json.loads(done.read_text())
        d.mkdir(parents=True, exist_ok=True)
        m = self.build()
        (d / "model.inp").write_text(self.deck(m), encoding="ascii")
        env = dict(os.environ, AWP_ROOT261=AWP, ANSYS261_DIR=AWP + r"\ANSYS")
        for f in list(d.glob("file.*")) + list(d.glob("*.txt")):
            try: f.unlink()
            except OSError: pass
        t0 = time.time()
        subprocess.run([EXE, "-b", "-i", str(d / "model.inp"), "-o", str(d / "solve.out"), "-dir", str(d), "-np", "4"],
                       env=env, cwd=d, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        info = {"name": self.name, "structure": self.structure, "nodes": len(m["nodes"]), "solids": len(m["solids"]),
                "shells": len(m["shells"]), "solve_s": round(time.time() - t0, 1),
                "ok": (d / "pilot.txt").exists(),
                "meta": [list(x[:4]) + [round(x[4], 2)] for x in m["meta"]], "thetas": m["thetas"].tolist(),
                "phis": m["phis"].tolist(), "R": m["R"].tolist(), "Y": m["Y"].tolist(),
                "ns1": m["ns1"], "nl": m["nl"], "nt": m["nt"], "params": {k: v for k, v in self.__dict__.items()}}
        done.write_text(json.dumps(info))
        for f in d.glob("file.*"):
            if f.suffix.lower() in (".rst", ".esav", ".full", ".emat", ".osav", ".page", ".db", ".ldhi", ".rdb", ".mntr"):
                try: f.unlink()
                except OSError: pass
        return info
