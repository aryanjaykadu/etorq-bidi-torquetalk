"""A1 — material models for the full-tyre FEA (units: mm, N, MPa, tonne, s; thermal W/mm/K).

Rubber: Mooney-Rivlin hyperelastic (same family as the tread-block study) + loss factor tan(delta)
with a temperature shift. Values are LITERATURE-TYPICAL for scooter-tyre compounds, not lab data
for our compounds: the method and the comparison are the point; absolute numbers need DMA tests.

Cord plies: embedded membrane layers whose stiffness is computed here from cord properties
(dtex, ends per dm, cord modulus) — the "rebar" approach used in tyre FEA.
"""
from __future__ import annotations

import json
import math
from dataclasses import asdict, dataclass
from pathlib import Path

OUT = Path(__file__).resolve().parent / "out"


@dataclass
class Rubber:
    name: str
    c10: float            # Mooney-Rivlin (MPa); shear modulus G = 2 (c10 + c01)
    c01: float
    tan_d60: float        # loss factor at 60 degC, 10 Hz, ~5 % strain
    dtan_dT: float        # fractional change per K (tan(delta) falls as rubber warms)
    k: float = 0.25e-3    # thermal conductivity W/(mm K)
    rho: float = 1.15e-9  # density t/mm^3
    source: str = ""

    def tan_d(self, t_c: float) -> float:
        return self.tan_d60 * math.exp(-self.dtan_dT * (t_c - 60.0))

    @property
    def G(self) -> float:
        return 2 * (self.c10 + self.c01)


# literature-typical ranges (e.g. silica "green tyre" vs carbon-black treads: tan d @60C 0.08-0.13 vs 0.15-0.22)
RUBBERS = {
    "tread_cb":    Rubber("Tread cap, carbon black SBR/BR (ICE baseline)", 0.55, 0.10, 0.19, 0.012,
                          source="typical CB tread, tan d(60C) 0.15-0.22"),
    "tread_cool":  Rubber("CoolCore cap, f-SSBR/NR/BR + 55 phr silica (1/2 rice-husk)", 0.55, 0.10, 0.115, 0.010,
                          source="typical silica 'green' tread, tan d(60C) 0.08-0.13"),
    "base_std":    Rubber("Undertread, standard", 0.42, 0.08, 0.11, 0.010, source="typical base 0.09-0.13"),
    "base_cool":   Rubber("Cool-Base undertread (low-hysteresis NR)", 0.42, 0.08, 0.06, 0.008, source="low-hysteresis NR 0.04-0.07"),
    "sidewall":    Rubber("Sidewall NR/BR", 0.35, 0.07, 0.10, 0.010, source="typical 0.08-0.12"),
    "apex":        Rubber("Bead apex / chafer (hard)", 1.60, 0.30, 0.14, 0.010, source="hard apex 0.12-0.18"),
    "liner":       Rubber("Inner liner + carcass skim (BIIR/NR)", 0.30, 0.06, 0.14, 0.010, source="BIIR liner 0.2-0.3, skim 0.08"),
}


@dataclass
class Ply:
    name: str
    cord_dtex: float      # per cord (all filaments x plies)
    density_gcc: float
    E_cord: float         # MPa, treated & twisted cord
    epdm: float           # ends per decimetre
    angle_crown_from_meridian: float   # deg, at the crown (bias: angle grows toward circumferential at the crown)

    def membrane(self, t: float = 1.0) -> dict:
        """Smeared ply as an orthotropic membrane of thickness t: cord stiffness only (rubber is the solid)."""
        area = self.cord_dtex * 1e-4 / self.density_gcc                     # mm^2 (dtex = g / 10 km)
        a_per_mm = area * self.epdm / 100.0                                 # cord area per mm of ply width
        E1 = self.E_cord * a_per_mm / t
        return {"E1": round(E1, 1), "E2": 6.0, "G12": 2.0, "nu12": 0.05, "t": t,
                "cord_area_mm2": round(area, 4), "cord_area_per_mm": round(a_per_mm, 4),
                "EA_per_mm_N": round(E1 * t, 1)}


PLIES = {
    "nylon": Ply("Nylon 6,6 carcass ply, 1400 dtex/2, 110 epdm", 2800, 1.14, 3500, 110, 55.0),
    "aramid": Ply("Aramid breaker ply (Spine), 1670 dtex/2, 80 epdm", 3340, 1.44, 40000, 80, 65.0),
}

# the two structures compared
STRUCTURES = {
    "baseline": {"label": "ICE baseline 90/90-12 54J: 2 nylon plies", "carcass": ["nylon", "nylon"], "breaker": []},
    "spine":    {"label": "Equa 90/90-12 58J (Spine): 2 nylon plies + 2 aramid breaker plies",
                 "carcass": ["nylon", "nylon"], "breaker": ["aramid", "aramid"]},
}
# compound sets (only the loss factors differ, so one FEA per structure serves both)
COMPOUNDS = {
    "baseline": {"tread": "tread_cb", "base": "base_std"},
    "coolcore": {"tread": "tread_cool", "base": "base_cool"},
}


def bias_angle(r: float, r_crown: float, a_crown_deg: float) -> float:
    """Pantograph law for bias plies: r cos(a) = const, a measured from the meridian."""
    c = r_crown * math.cos(math.radians(a_crown_deg)) / r
    return math.degrees(math.acos(min(1.0, max(-1.0, c))))


def main():
    OUT.mkdir(exist_ok=True)
    data = {"rubbers": {k: {**asdict(v), "G_MPa": round(v.G, 3)} for k, v in RUBBERS.items()},
            "plies": {k: {**asdict(v), "membrane": v.membrane()} for k, v in PLIES.items()},
            "structures": STRUCTURES, "compounds": COMPOUNDS,
            "note": "Literature-typical values; replace with DMA (tan d vs T, 10 Hz) and uniaxial/biaxial tests of our compounds."}
    (OUT / "materials.json").write_text(json.dumps(data, indent=1))
    for k, v in PLIES.items():
        print(k, v.membrane())
    print("bias angle at r=165 (bead) for crown 55 deg at r=222:", round(bias_angle(165, 222, 55), 1))


if __name__ == "__main__":
    main()
