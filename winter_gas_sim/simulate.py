"""
Turkiye Winter Natural Gas Security & Tuz Golu Salt Cavern Stress Test
======================================================================
First-principles engineering model combining:
1. Official 2025-2026 BOTAS / EPDK nameplate withdrawal, LNG/FSRU capacity,
   domestic Sakarya + Trakya output, and ship-free tank buffer duration.
2. CoolProp real-gas (Methane EOS) salt cavern thermodynamics across 60-210 bar
   operating bounds, temperature sensitivity (40-60 C), and mass cushion gas.
"""

import os
import sys
import numpy as np
import CoolProp.CoolProp as CP

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

# --- 1. Official Infrastructure & Demand Parameters (M Sm3/day, Billion Sm3) ---
PEAK_WINTER_DEMAND = 333.7      # 24 Feb 2025 BOTAS all-time daily record
WINTER_TOTAL_STOCK_B_SM3 = 5.95 # EPDK pre-winter total stock (~5.69 B in UGS)

TUZ_GOLU_WORK = 1700.0          # 1.7 B Sm3 working capacity (June 2026 official update)
TUZ_GOLU_DRAW = 80.0            # 80 M Sm3/day nameplate withdrawal

SILIVRI_WORK = 4600.0           # 4.6 B Sm3 working capacity (depleted gas field)
SILIVRI_DRAW = 75.0             # 75 M Sm3/day peak withdrawal (declines with fill level)

LNG_MARMARA_EREGLISI = 37.0
LNG_EGEGAZ_ALIAGA = 40.0
LNG_ETKI_ALIAGA = 28.0
LNG_ERTUGRUL_GAZI = 28.0
LNG_SAROS = 28.0

LNG_TERMINALS = {
    "Marmara Ereglisi": LNG_MARMARA_EREGLISI,
    "EgeGaz (Aliaga)": LNG_EGEGAZ_ALIAGA,
    "Etki FSRU (Aliaga)": LNG_ETKI_ALIAGA,
    "Ertugrul Gazi FSRU": LNG_ERTUGRUL_GAZI,
    "Saros FSRU": LNG_SAROS,
}

DOMESTIC_SAKARYA = 9.5          # Black Sea Sakarya field (~9.5 M Sm3/day)
DOMESTIC_TRAKYA = 1.0           # Thrace (~1.0 M Sm3/day)

CARGO_LNG_M3 = 170000.0         # Standard LNG carrier
CARGO_GAS_M_SM3 = 110.0         # ~110 M Sm3 regasified gas per 170k m3 cargo
ME_STORAGE_LNG_M3 = 255000.0    # Marmara Ereglisi onshore LNG tank


def run_national_stress_test() -> dict:
    """Compute paper nameplate coverage vs ship-free physical buffer walls."""
    ugs_draw = TUZ_GOLU_DRAW + SILIVRI_DRAW
    ugs_work = TUZ_GOLU_WORK + SILIVRI_WORK
    lng_draw = sum(LNG_TERMINALS.values())
    aliaga_draw = LNG_EGEGAZ_ALIAGA + LNG_ETKI_ALIAGA
    aliaga_share_pct = 100.0 * (aliaga_draw / lng_draw)
    domestic_draw = DOMESTIC_SAKARYA + DOMESTIC_TRAKYA

    paper_no_dom = ugs_draw + lng_draw
    paper_with_dom = paper_no_dom + domestic_draw
    peak_pct_no_dom = 100.0 * paper_no_dom / PEAK_WINTER_DEMAND
    peak_pct_with_dom = 100.0 * paper_with_dom / PEAK_WINTER_DEMAND

    ships_per_day = lng_draw / CARGO_GAS_M_SM3
    ships_per_month = ships_per_day * 30.0
    fsru_tank_days = CARGO_GAS_M_SM3 / LNG_ERTUGRUL_GAZI
    me_gas_m_sm3 = CARGO_GAS_M_SM3 * (ME_STORAGE_LNG_M3 / CARGO_LNG_M3)
    me_tank_days = me_gas_m_sm3 / LNG_MARMARA_EREGLISI

    # Multi-day trajectory when pipeline imports stop (0 new LNG ships)
    days = np.arange(0.0, 15.25, 0.25)
    supply_curve = []
    for d in days:
        # LNG stays near nameplate while onboard tanks last (~3.93-4.46 days), then drops
        lng_active = 0.0
        for name, cap in LNG_TERMINALS.items():
            limit = me_tank_days if "Marmara" in name else fsru_tank_days
            if d <= limit:
                lng_active += cap
            elif d <= limit + 0.5:
                # Ramp down across residual heel
                lng_active += cap * max(0.0, 1.0 - (d - limit) / 0.5)
        # Depleted reservoir deliverability in Silivri gradually tapers as pressure/fill falls
        sil_factor = max(0.72, 1.0 - 0.015 * d)
        ugs_active = TUZ_GOLU_DRAW + SILIVRI_DRAW * sil_factor
        supply_curve.append(round(ugs_active + lng_active + domestic_draw, 2))

    return {
        "peak_record_m_day": PEAK_WINTER_DEMAND,
        "ugs_draw_m_day": ugs_draw,
        "ugs_work_b_sm3": ugs_work / 1000.0,
        "lng_draw_m_day": lng_draw,
        "aliaga_draw_m_day": aliaga_draw,
        "aliaga_share_pct": round(aliaga_share_pct, 1),
        "domestic_m_day": domestic_draw,
        "paper_no_dom_m_day": paper_no_dom,
        "paper_with_dom_m_day": paper_with_dom,
        "peak_pct_no_dom": round(peak_pct_no_dom, 1),
        "peak_pct_with_dom": round(peak_pct_with_dom, 1),
        "gap_with_dom_m_day": round(PEAK_WINTER_DEMAND - paper_with_dom, 1),
        "ships_per_day": round(ships_per_day, 2),
        "ships_per_month": round(ships_per_month, 1),
        "fsru_tank_days": round(fsru_tank_days, 2),
        "me_tank_days": round(me_tank_days, 2),
        "trajectory_days": days.tolist(),
        "trajectory_supply_m_day": supply_curve,
    }


def solve_salt_cavern_thermodynamics(
    p_min_bar: float = 60.0,
    p_max_bar: float = 210.0,
    base_cav_temp_c: float = 45.0,
    fluid: str = "Methane",
) -> dict:
    """Solve CoolProp real-gas EOS cavern density, working gas, and cushion gas fraction."""
    p_std_pa = 101325.0
    pressures_bar = np.linspace(p_min_bar, p_max_bar, 61)
    t_cav_k = base_cav_temp_c + 273.15
    rho_std_15 = CP.PropsSI("D", "T", 15.0 + 273.15, "P", p_std_pa, fluid)

    real_sm3_per_m3 = []
    ideal_sm3_per_m3 = []
    z_factors = []
    r_molar_methane = 8.3144626 / 0.0160425
    for p_b in pressures_bar:
        p_pa = float(p_b) * 1e5
        rho_real = CP.PropsSI("D", "T", t_cav_k, "P", p_pa, fluid)
        z_val = CP.PropsSI("Z", "T", t_cav_k, "P", p_pa, fluid)
        rho_ideal = p_pa / (r_molar_methane * t_cav_k)
        real_sm3_per_m3.append(rho_real / rho_std_15)
        ideal_sm3_per_m3.append(rho_ideal / rho_std_15)
        z_factors.append(z_val)

    matrix = []
    for t_std_c, std_label in [(15.0, "Sm3 (15 C)"), (0.0, "Nm3 (0 C)")]:
        rho_std = CP.PropsSI("D", "T", t_std_c + 273.15, "P", p_std_pa, fluid)
        for t_c in (40.0, 45.0, 60.0):
            tk = t_c + 273.15
            rho_max = CP.PropsSI("D", "T", tk, "P", p_max_bar * 1e5, fluid)
            rho_min = CP.PropsSI("D", "T", tk, "P", p_min_bar * 1e5, fluid)
            z_max = CP.PropsSI("Z", "T", tk, "P", p_max_bar * 1e5, fluid)
            z_min = CP.PropsSI("Z", "T", tk, "P", p_min_bar * 1e5, fluid)
            net_per_m3 = (rho_max - rho_min) / rho_std
            cushion_mass_pct = 100.0 * (rho_min / rho_max)
            matrix.append({
                "std_label": std_label,
                "t_cav_c": t_c,
                "z_min": round(z_min, 3),
                "z_max": round(z_max, 3),
                "net_sm3_per_m3": round(net_per_m3, 1),
                "cushion_mass_pct": round(cushion_mass_pct, 1),
            })

    base_row = next(r for r in matrix if r["std_label"] == "Sm3 (15 C)" and r["t_cav_c"] == base_cav_temp_c)
    phase1_12_cavern_b_sm3 = round(12.0 * 630000.0 * base_row["net_sm3_per_m3"] / 1e9, 2)

    return {
        "pressures_bar": pressures_bar.tolist(),
        "real_sm3_per_m3": [round(v, 2) for v in real_sm3_per_m3],
        "ideal_sm3_per_m3": [round(v, 2) for v in ideal_sm3_per_m3],
        "z_factors": [round(v, 3) for v in z_factors],
        "matrix": matrix,
        "base_net_sm3_per_m3": base_row["net_sm3_per_m3"],
        "base_cushion_mass_pct": base_row["cushion_mass_pct"],
        "base_z_210": base_row["z_max"],
        "pressure_ratio_pct": round(100.0 * p_min_bar / p_max_bar, 1),
        "phase1_12_cavern_b_sm3": phase1_12_cavern_b_sm3,
    }


def run_all_benchmarks() -> dict:
    """Run national stress test and CoolProp cavern EOS sensitivity checks."""
    stress = run_national_stress_test()
    cavern = solve_salt_cavern_thermodynamics()
    return {"stress": stress, "cavern": cavern}


def export_readme_charts(out_dir: str = None) -> list:
    """Generate publication-grade dark engineering charts for README.md."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    if out_dir is None:
        out_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "docs")
    os.makedirs(out_dir, exist_ok=True)

    res = run_all_benchmarks()
    st = res["stress"]
    cv = res["cavern"]

    plt.rcParams.update({
        "figure.facecolor": "#0B111C",
        "axes.facecolor": "#111A2B",
        "axes.edgecolor": "#2B3A55",
        "axes.labelcolor": "#E2E8F0",
        "text.color": "#F8FAFC",
        "xtick.color": "#94A3B8",
        "ytick.color": "#94A3B8",
        "grid.color": "#1E293B",
        "font.size": 10,
    })

    # Chart 1: Nameplate vs Ship-Free Multi-Day Stress Curve
    p1 = os.path.join(out_dir, "01_winter_stress_breakdown.png")
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.5, 5.2), dpi=160)

    bars_x = ["Tuz Golu", "Silivri", "5x LNG/FSRU", "Yerli Uretim", "Toplam Plaka"]
    bars_y = [TUZ_GOLU_DRAW, SILIVRI_DRAW, st["lng_draw_m_day"], st["domestic_m_day"], st["paper_with_dom_m_day"]]
    colors = ["#38BDF8", "#0EA5E9", "#F59E0B", "#10B981", "#EAB308"]
    ax1.bar(bars_x, bars_y, color=colors, width=0.58)
    ax1.axhline(PEAK_WINTER_DEMAND, color="#EF4444", linestyle="--", linewidth=2.0, label="24 Subat 2025 Rekoru (333.7 M)")
    for i, v in enumerate(bars_y):
        ax1.text(i, v + 7.0, f"{v:.1f} M", ha="center", va="bottom", fontweight="bold", color="#F8FAFC")
    ax1.set_ylim(0, 385)
    ax1.set_ylabel("Milyon Sm3 / Gun")
    ax1.set_title("Kagit Ustu Anlik Plaka: %97.8 (326.5 / 333.7 M)")
    ax1.grid(axis="y", alpha=0.5)
    ax1.legend(loc="upper left", frameon=True, facecolor="#0B111C", edgecolor="#334155")

    days = np.array(st["trajectory_days"])
    sup = np.array(st["trajectory_supply_m_day"])
    ax2.plot(days, sup, color="#38BDF8", linewidth=2.8, label="Yeni Gemi Gelmezse Arz (M Sm3/gun)")
    ax2.axhline(PEAK_WINTER_DEMAND, color="#EF4444", linestyle="--", linewidth=1.6, label="Kis Rekoru (333.7 M)")
    ax2.axvline(st["fsru_tank_days"], color="#F59E0B", linestyle=":", linewidth=1.8, label=f"FSRU Tank Siniri (~{st['fsru_tank_days']:.1f} gun)")
    ax2.fill_between(days, sup, PEAK_WINTER_DEMAND, where=(sup < PEAK_WINTER_DEMAND), color="#EF4444", alpha=0.18)
    ax2.set_xlim(0, 15)
    ax2.set_ylim(0, 385)
    ax2.set_xlabel("Boru Kesintisi Sonrasi Gun")
    ax2.set_ylabel("Milyon Sm3 / Gun")
    ax2.set_title("Gemisiz Fiziksel Duvar: ~4. Gun Cokusu")
    ax2.grid(True, alpha=0.5)
    ax2.legend(loc="upper right", frameon=True, facecolor="#0B111C", edgecolor="#334155")

    fig.suptitle("Turkiye Kis Dogalgaz Stres Testi (2026 Resmi Kapasite + Lojistik Siniri)", fontsize=13, fontweight="bold")
    fig.tight_layout()
    fig.savefig(p1)
    plt.close(fig)

    # Chart 2: CoolProp Salt Cavern Real-Gas EOS & Cushion Gas
    p2 = os.path.join(out_dir, "02_tuz_golu_coolprop_eos.png")
    fig, ax = plt.subplots(figsize=(9.5, 5.2), dpi=160)
    pb = np.array(cv["pressures_bar"])
    r_sm3 = np.array(cv["real_sm3_per_m3"])
    i_sm3 = np.array(cv["ideal_sm3_per_m3"])
    ax.plot(pb, r_sm3, color="#38BDF8", linewidth=2.8, label=f"CoolProp Gercek Gaz (45 C, Z_210={cv['base_z_210']:.3f})")
    ax.plot(pb, i_sm3, color="#94A3B8", linestyle="--", linewidth=2.0, label="Ideal Gaz Varsayimi (Z = 1.000)")
    ax.axvspan(60.0, 72.0, color="#F59E0B", alpha=0.18, label=f"Yastik Gazi Siniri (60 bar | %{cv['base_cushion_mass_pct']:.1f} Kutle)")
    ax.scatter([60.0, 210.0], [r_sm3[0], r_sm3[-1]], color="#FFE600", zorder=5, s=60)
    ax.annotate(f"60 bar: {r_sm3[0]:.1f} Sm3/m3", (63.0, r_sm3[0] + 6.0), color="#FDE047", fontweight="bold")
    ax.annotate(f"210 bar: {r_sm3[-1]:.1f} Sm3/m3\nNet Calisma: {cv['base_net_sm3_per_m3']:.1f} Sm3/m3", (184.0, 204.0), ha="right", color="#38BDF8", fontweight="bold")
    ax.set_xlabel("Kaverna Basinci (bar)")
    ax.set_ylabel("Birim Kaya Hacmi Basina Depolanan Gaz (Sm3 / m3)")
    ax.set_title("Tuz Golu Yeralti Kavernasi (60-210 bar): Gercek Gaz Fiziği & Yastik Gazi")
    ax.grid(True, alpha=0.5)
    ax.legend(loc="upper left", frameon=True, facecolor="#0B111C", edgecolor="#334155")
    fig.tight_layout()
    fig.savefig(p2)
    plt.close(fig)

    return [p1, p2]


def main() -> None:
    res = run_all_benchmarks()
    st = res["stress"]
    cv = res["cavern"]

    print("=== TURKIYE KIS DOGALGAZ ARZ GUVENLIGI STRES TESTI (2026) ===")
    print(f"24 Subat 2025 pik rekor       : {st['peak_record_m_day']:.1f} M Sm3/gun")
    print(f"Yeralti cekis (TG 80 + Sil 75): {st['ugs_draw_m_day']:.1f} M Sm3/gun (Depo: {st['ugs_work_b_sm3']:.1f} milyar Sm3)")
    print(f"LNG/FSRU isim plakasi (5 nokta): {st['lng_draw_m_day']:.1f} M Sm3/gun (Aliaga: %{st['aliaga_share_pct']:.1f} = {st['aliaga_draw_m_day']:.0f} M)")
    print(f"Yerli uretim (Sakarya+Trakya) : {st['domestic_m_day']:.1f} M Sm3/gun")
    print(f"Kagit ustu toplam (+yerli)    : {st['paper_with_dom_m_day']:.1f} M Sm3/gun (%{st['peak_pct_with_dom']:.1f} pik | acik: {st['gap_with_dom_m_day']:.1f} M)")
    print(f"Surekli 161 M LNG icin gemi   : {st['ships_per_day']:.2f} gemi/gun (~{st['ships_per_month']:.1f} gemi/ay)")
    print(f"Gemisiz tank omru (FSRU / ME) : {st['fsru_tank_days']:.2f} gun / {st['me_tank_days']:.2f} gun")

    print("\n=== TUZ GOLU COOLPROP GERCEK GAZ HASSASIYET MATRISI (60-210 bar) ===")
    for row in cv["matrix"]:
        print(
            f"{row['std_label']:10s} | T={row['t_cav_c']:4.0f} C | Z60={row['z_min']:.3f}, Z210={row['z_max']:.3f} "
            f"| Net={row['net_sm3_per_m3']:5.1f} | Kutle Yastik=%{row['cushion_mass_pct']:.1f}"
        )
    print(f"12 x 630k m3 baz hacim        : {cv['phase1_12_cavern_b_sm3']:.2f} milyar Sm3")

    charts = export_readme_charts()
    for ch in charts:
        print(f"[CHART OK] {ch}")


if __name__ == "__main__":
    main()
