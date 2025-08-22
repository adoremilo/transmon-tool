#  coding:utf-8 #
"""
Superconducting Qubit & Resonator (CLI edition)
Author : zhangzile

Functions:
1) transmon-from-ic-c        Calculate qubit parameters from device parameters
2) transmon-from-f01-alpha   Back-calculate device parameters from design targets
3) resonator                 Design and optimize resonator frequency and quality factor
4) coupling                  Estimate coupling strength
5) purcell                   Estimate coherence time T1

Units: SI (Hz, F, A, s, J)
"""

from __future__ import annotations
import math
import argparse

# Physical constants
h = 6.62607015e-34  # Planck's constant
hbar = h / (2 * math.pi)  # Reduced Planck's constant
e = 1.602176634e-19  # Elementary charge
phi0 = h / (2*e)  # Magnetic flux quantum
c0 = 299792458  # Speed of light in vacuum (m/s)
GHz = 1e9  # conversion factor from GHz to Hz

# Unit conversion functions
def J_to_GHz(E_J: float) -> float:
    return E_J / h / 1e9

def GHz_to_J(f_GHz: float) -> float:
    return f_GHz * 1e9 * h

def GHz_to_MHz(alpha_GHz: float) -> float:
    return alpha_GHz * 1e3

def w_to_f(w_Hz: float) -> float:
    return w_Hz / (2.0 * math.pi)

#
# -- Transmon Parameter-- #
def EJ_from_ic(ic_A: float) -> float:
    return phi0 * ic_A / (2.0 * math.pi)

def EC_from_csigma(csigma_F: float) -> float:
    return e * e / (2.0 * csigma_F)  

def f01_GHz_from_EJ_EC(EJ_J: float, EC_J: float) -> float:
    return J_to_GHz(math.sqrt(8.0 * EJ_J * EC_J) - EC_J)

def alpha_GHz_from_EC(EC_J: float) -> float:
    return -GHz_to_MHz(J_to_GHz(EC_J))

def EJ_EC_ratio(EJ_J: float, EC_J: float) -> float:
    return EJ_J / EC_J

def invert_transmon_from_f01_alpha(f01_GHz: float, alpha_GHz: float):
    EC_J = GHz_to_J(-alpha_GHz) 
    EJ_J = GHz_to_J(f01_GHz - alpha_GHz) ** 2 / (8.0 * EC_J)
    return EJ_J, EC_J, EJ_J / EC_J

def csigma_from_EC_over_h_GHz(EC_over_h_GHz: float) -> float:
    EC_J = GHz_to_J(EC_over_h_GHz)
    return e * e / (2.0 * EC_J)

# -- Resonator/Readout line -- #
def f_quarterwave(Leff_m: float, eps_eff: float) -> float:
    return c0 / (4.0 * Leff_m * math.sqrt(eps_eff))

def Q_loaded_from_f0_bw(f0_Hz: float, bw_3dB_Hz: float) -> float:
    return f0_Hz / bw_3dB_Hz

def Qi_from_Q_and_Qc(Q_loaded: float, Qc: float) -> float:
    invQ = 1.0 / Q_loaded - 1.0 / Qc
    return 1.0 / invQ if invQ > 0 else float('nan')

# -- CQED Coupling / zero-point voltage -- #
def n01_approx(EJ_J: float, EC_J: float) -> float:
    return (EJ_J / (32.0 * EC_J)) ** 0.25

def Vzpf(Zr_ohm: float, fr_Hz: float) -> float:
    return math.sqrt(hbar * w(fr_Hz) * Zr_ohm / 2.0)

def g_Hz(EJ_J: float, EC_J: float, Cc_F: float, Csigma_F: float, Zr_ohm: float, fr_Hz: float) -> float:
    beta = Cc_F / Csigma_F
    n01  = n01_approx(EJ_J, EC_J)
    v0   = Vzpf(Zr_ohm, fr_Hz)
    # (2e/hbar) angular frequency coefficient; return linear frequency Hz → divide by 2π
    return (2.0 * e / hbar) * beta * n01 * v0 / (2.0 * math.pi)

# -- Purcell limit -- #
def T1_Purcell(g_Hz_val: float, fr_Hz: float, fq_Hz: float, Qr: float) -> float:
    wr = w(fr_Hz)
    wq = w(fq_Hz)
    Delta = abs(wq - wr)
    kappa = wr / Qr
    invT1 = ((2.0 * math.pi * g_Hz_val) ** 2 / (Delta ** 2)) * kappa
    return 1.0 / invT1

# Command line function wrappers===========================================
def cmd_transmon_from_ic_c(args):
    ic = args.ic
    csigma = args.csigma
    EJ = EJ_from_ic(ic)
    EC = EC_from_csigma(csigma)
    print("--Transmon Parameters--")
    print(f"ic = {ic*1e9:.3F} nA, csigma = {csigma*1e15:.3F} fF")
    print(f"EJ/h = {J_to_GHz(EJ):.3F} GHz")
    print(f"EC/h = {J_to_GHz(EC):.3F} GHz")
    print(f"EJ/EC = {EJ_EC_ratio(EJ, EC):.3F}")
    print(f"f01 = {f01_GHz_from_EJ_EC(EJ, EC):.3F} GHz")
    print(f"alpha = {alpha_GHz_from_EC(EC):.3F} MHz")
    
def cmd_transmon_from_f01_alpha(args):
    f01 = args.f01
    alpha = args.alpha
    EJ, EC, ratio = invert_transmon_from_f01_alpha(f01, alpha)
    Csig = csigma_from_EC_over_h_GHz(J_to_GHz(EC))  
    print("-- Transmon from target f01 & α --")
    print(f"f01 = {f01:.3f} GHz,  α = {alpha:.3f} GHz")
    print(f"EJ/h = {J_to_GHz(EJ):.3f} GHz")
    print(f"EC/h = {J_to_GHz(EC):.3f} GHz")
    print(f"EJ/EC= {ratio:.2f}")
    print(f"CΣ ≈ {Csig*1e15:.3f} fF")

def cmd_resonator(args):
    if args.mode == "f0":
        f0 = f_quarterwave(args.leff, args.eps_eff)
        print("-- λ/4 Resonator f0 --")
        print(f"Leff = {args.leff*1e3:.3f} mm,  εeff = {args.eps_eff:.3f}")
        print(f"f0 ≈ {f0/GHz:.3f} GHz")
    elif args.mode == "q":
        Ql = Q_loaded_from_f0_bw(args.f0*GHz, args.bw*1.0)  # bw given in Hz
        print("-- Loaded Q from f0 & BW --")
        print(f"f0 = {args.f0:.3f} GHz,  BW3dB = {args.bw:.3f} Hz")
        print(f"Q_loaded ≈ {Ql:.1f}")
        if args.qc:
            Qi = Qi_from_Q_and_Qc(Ql, args.qc)
            print(f"Qi (given Qc={args.qc:.0f}) ≈ {Qi:.1f}")

def cmd_coupling(args):
    EJ = GHz_to_J(args.ej_over_h)
    EC = GHz_to_J(args.ec_over_h)
    Cc = args.cc_fF * 1e-15
    Csig = args.csigma_fF * 1e-15
    g = g_Hz(EJ, EC, Cc, Csig, args.zr, args.fr*GHz)
    print("-- cQED Coupling g --")
    print(f"EJ/h={args.ej_over_h:.3f} GHz, EC/h={args.ec_over_h:.3f} GHz, Cc={args.cc_fF:.3f} fF, CΣ={args.csigma_fF:.3f} fF, Zr={args.zr:.1f} Ω, fr={args.fr:.3f} GHz")
    print(f"g/2π ≈ {g/GHz:.3f} GHz")

def cmd_purcell(args):
    g = args.g_GHz * GHz
    T1 = T1_Purcell(g, args.fr_GHz*GHz, args.fq_GHz*GHz, args.Qr)
    print("-- Purcell T1 --")
    print(f"g/2π={args.g_GHz:.3f} GHz, fr={args.fr_GHz:.3f} GHz, fq={args.fq_GHz:.3f} GHz, Qr={args.Qr:.0f}")
    print(f"T1_Purcell ≈ {T1*1e6:.1f} μs")

# Command Line Interface==============================================
def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Superconducting Qubit & Resonator")
    sub = p.add_subparsers(dest="cmd", required=True)

    # 1) transmon-from-ic-c
    p1 = sub.add_parser("transmon-from-ic-c", help="Calculate Transmon parameters from ic and csigma")
    p1.add_argument("--ic", type=float, required=True, help="Critical current ic (A), e.g., 3e-8 means 30 nA")
    p1.add_argument("--csigma", type=float, required=True, help="Total capacitance csigma (F), e.g., 7e-14 means 70 fF")
    p1.set_defaults(func=cmd_transmon_from_ic_c)

    # 2) transmon-from-f01-alpha
    p2 = sub.add_parser("transmon-from-f01-alpha", help="Back-calculate EJ/EC and CΣ from f01 and α")
    p2.add_argument("--f01", type=float, required=True, help="f01 (GHz)")
    p2.add_argument("--alpha", type=float, required=True, help="α (GHz, negative)")
    p2.set_defaults(func=cmd_transmon_from_f01_alpha)

    # 3) resonator
    p3 = sub.add_parser("resonator", help="Resonator calculation: f0 or Q")
    p3.add_argument("--mode", choices=["f0", "q"], required=True, help="f0: calculate λ/4 frequency; q: calculate Q from f0 and BW")
    p3.add_argument("--leff", type=float, help="Effective electrical length Leff (m), used for mode=f0")
    p3.add_argument("--eps-eff", type=float, dest="eps_eff", help="Effective dielectric constant εeff, used for mode=f0")
    p3.add_argument("--f0", type=float, help="Resonance frequency (GHz), used for mode=q")
    p3.add_argument("--bw", type=float, help="3 dB bandwidth (Hz), used for mode=q")
    p3.add_argument("--qc", type=float, help="Coupling Q (optional), if given calculate Qi")
    p3.set_defaults(func=cmd_resonator)

    # 4) coupling
    p4 = sub.add_parser("coupling", help="cQED coupling rate g (engineering approximation)")
    p4.add_argument("--ej-over-h", type=float, required=True, dest="ej_over_h", help="EJ/h (GHz)")
    p4.add_argument("--ec-over-h", type=float, required=True, dest="ec_over_h", help="EC/h (GHz)")
    p4.add_argument("--cc-fF", type=float, required=True, dest="cc_fF", help="Coupling capacitor Cc (fF)")
    p4.add_argument("--csigma-fF", type=float, required=True, dest="csigma_fF", help="Total capacitance CΣ (fF)")
    p4.add_argument("--zr", type=float, required=True, help="Resonator impedance Zr (Ohm)")
    p4.add_argument("--fr", type=float, required=True, help="Resonator frequency fr (GHz)")
    p4.set_defaults(func=cmd_coupling)

    # 5) purcell
    p5 = sub.add_parser("purcell", help="Purcell limited T1 estimation")
    p5.add_argument("--g-GHz", type=float, required=True, dest="g_GHz", help="Coupling rate g/2π (GHz)")
    p5.add_argument("--fr-GHz", type=float, required=True, dest="fr_GHz", help="Resonator frequency fr (GHz)")
    p5.add_argument("--fq-GHz", type=float, required=True, dest="fq_GHz", help="Qubit frequency fq (GHz)")
    p5.add_argument("--Qr", type=float, required=True, help="Loaded Q of the resonator")
    p5.set_defaults(func=cmd_purcell)

    return p

def main():
    parser = build_parser()
    args = parser.parse_args()
    args.func(args)

if __name__ == "__main__":
    main()

