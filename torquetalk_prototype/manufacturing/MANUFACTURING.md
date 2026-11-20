# B: Manufacturing engineering

Two plant questions with numbers behind them.

## B1. How accurate must the mold be for Signature? ([`signature_tolerance.py`](signature_tolerance.py))

Signature works in wheel angle, so **uniform shrinkage (about 1.5 % after cure) cancels out exactly**. What could hurt is random groove-position error (engraving, venting, flash) and **uneven** shrinkage around the ring. The tyre is simulated with perturbed grooves, and the decoder reads it against the ideal codebook.

Read rate (correct ID + wear in 16 s, 8 tyres per cell):

| Uneven shrink (once-per-rev, peak) | σ 0 – 1.5 mm | σ 2.0 mm | σ 3.0 mm |
|---|---|---|---|
| 0 % | **100 %** | 100 % | 100 % |
| 1 % | **100 %** | 100 % | 100 % |
| 2 % | 100 % | 88 % | 75 % |
| 4 % | **0 %** (never accepted) | 0 % | 0 % |

- **Groove accuracy is not the limit.** A typical CNC/EDM mold is ±0.05–0.1 mm, and the decoder still reads at σ = 3 mm.
- **Uneven shrinkage is the limit.** At 2 % with large groove errors, **3 wrong reads were accepted (wrong wear stage)**. At 4 % the decoder refuses to answer, which is safe.
- **Spec for the mold drawing and cure process:** pitch positions **±0.5 mm**, and circumferential shrink non-uniformity **≤ 1 %** (normal tyre practice is well under 0.5 %). This costs nothing over a standard pitch-sequenced mold. Inside this window the sweep found zero wrong reads.
- **Follow-up:** tighten the wear-stage accept rule (`WEAR_MIN`) if field data ever shows uneven shrink above 1 %.

## B2. Press cure time and capacity ([`cure.py`](cure.py))

1-D transient conduction through the thickest sections (mold 165 °C outside, steam bladder 180 °C inside), then demolding into 35 °C air. Cure continues while the core is still hot. The cure state uses the shop-floor equivalent-cure-time (Arrhenius) method against the rheometer t90 at 160 °C.

| | Crown | Bead (governs) | Press time | Tyres per two-cavity press per day |
|---|---|---|---|---|
| ICE baseline (CB tread, no breaker) | 12.2 mm | 14 mm | **8.3 min** | 295 |
| Equa (CoolCore + Spine breaker) | 13.8 mm | 14 mm | **9.4 min** | 265 (**−10 %**) |

**What this changes in the plan:**
- **Cost:** the slower silica cure (t90 9.0 vs 7.5 min) costs about 10 % press capacity. Curing is roughly 8–10 % of conversion cost, so that adds about ₹8–10 per tyre. It is not in the ₹920 figure, which should be updated.
- **Overcure risk:** the surface reaches 3.7× t90 against a 3× reversion guide. The fix is a lower mold temperature (160 °C) with a longer cycle, or a faster accelerator package (more DPG). That is a compound-lab trade-off to settle on the rheometer.
- **All inputs are typical values:** replace them with MDR curves of the real compounds and thermocouple data from a trial cure.
