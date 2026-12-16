"""Saf Python 3.12 PID kontrol basamak tepkisi (RK4) ve Radix-2 FFT spektrum motoru."""

from __future__ import annotations

import cmath
import math
import random
from typing import Any


def simulate_pid_step_response(
    kp: float = 2.0,
    ki: float = 1.2,
    kd: float = 0.25,
    setpoint: float = 1.0,
    plant_type: str = "second_order",
    plant_gain: float = 1.0,
    tau_or_wn: float = 2.0,
    damping_zeta: float = 0.4,
    duration_sec: float = 10.0,
    dt_sec: float = 0.01,
    u_limit: float = 25.0,
) -> dict[str, Any]:
    """1. veya 2. derece sistem üzerinde kapalı çevrim PID basamak tepkisini simüle eder."""
    sp = float(setpoint)
    k_p, k_i, k_d = float(kp), float(ki), float(kd)
    gain = float(plant_gain)
    param = max(0.05, float(tau_or_wn))
    zeta = max(0.0, float(damping_zeta))
    dt = max(0.001, min(0.05, float(dt_sec)))
    steps = max(50, min(5000, int(round(float(duration_sec) / dt))))
    plant = plant_type.strip().lower()
    if plant not in ("first_order", "second_order"):
        raise ValueError("plant_type 'first_order' veya 'second_order' olmalıdır.")

    y = 0.0
    ydot = 0.0
    integral = 0.0
    prev_error = sp - y

    series: list[dict[str, float]] = []
    u_max = abs(float(u_limit))

    for idx in range(steps + 1):
        t = idx * dt
        error = sp - y
        deriv = (error - prev_error) / dt if idx > 0 else 0.0
        raw_u = k_p * error + k_i * integral + k_d * deriv
        u = max(-u_max, min(u_max, raw_u))

        # Anti-windup: aktüatör doyuma ulaştığında integratör birikimini durdur
        if raw_u == u or (error * u < 0):
            integral += error * dt

        series.append({
            "t": round(t, 4),
            "setpoint": round(sp, 4),
            "output": round(y, 5),
            "control": round(u, 4),
        })

        if idx == steps:
            break

        # RK4 integrasyonu (u adım aralığında sabit tutulur)
        if plant == "first_order":
            def f1(yy: float) -> float:
                return (gain * u - yy) / param

            k1 = f1(y)
            k2 = f1(y + 0.5 * dt * k1)
            k3 = f1(y + 0.5 * dt * k2)
            k4 = f1(y + dt * k3)
            y += (dt / 6.0) * (k1 + 2.0 * k2 + 2.0 * k3 + k4)
        else:
            wn = param

            def f2(yy: float, vv: float) -> tuple[float, float]:
                acc = (wn ** 2) * (gain * u - yy) - 2.0 * zeta * wn * vv
                return vv, acc

            k1_y, k1_v = f2(y, ydot)
            k2_y, k2_v = f2(y + 0.5 * dt * k1_y, ydot + 0.5 * dt * k1_v)
            k3_y, k3_v = f2(y + 0.5 * dt * k2_y, ydot + 0.5 * dt * k2_v)
            k4_y, k4_v = f2(y + dt * k3_y, ydot + dt * k3_v)
            y += (dt / 6.0) * (k1_y + 2.0 * k2_y + 2.0 * k3_y + k4_y)
            ydot += (dt / 6.0) * (k1_v + 2.0 * k2_v + 2.0 * k3_v + k4_v)

        prev_error = error

    # Performans metrikleri
    y_vals = [pt["output"] for pt in series]
    t_vals = [pt["t"] for pt in series]
    final_y = y_vals[-1]
    steady_error = sp - final_y

    peak_y = max(y_vals) if sp >= 0 else min(y_vals)
    peak_idx = y_vals.index(peak_y)
    peak_time = t_vals[peak_idx]

    overshoot_pct = 0.0
    if abs(sp) > 1e-9:
        ratio = (peak_y - sp) / sp
        if ratio > 0:
            overshoot_pct = ratio * 100.0

    # Yükselme süresi (%10 -> %90)
    t10: float | None = None
    t90: float | None = None
    if abs(sp) > 1e-9:
        sign = 1.0 if sp > 0 else -1.0
        for t_cur, y_cur in zip(t_vals, y_vals):
            frac = (y_cur * sign) / abs(sp)
            if t10 is None and frac >= 0.10:
                t10 = t_cur
            if t90 is None and frac >= 0.90:
                t90 = t_cur
                break
    rise_time = (t90 - t10) if (t10 is not None and t90 is not None) else None

    # ±%2 yerleşme süresi
    settling_time: float | None = None
    if abs(sp) > 1e-9:
        band = 0.02 * abs(sp)
        for i in range(len(y_vals) - 1, -1, -1):
            if abs(y_vals[i] - sp) > band:
                settling_time = t_vals[min(i + 1, len(t_vals) - 1)]
                break
        if settling_time is None:
            settling_time = 0.0

    iae = sum(abs(sp - yy) * dt for yy in y_vals)

    # Tarayıcı çizimi için makul nokta sayısına örnekleme
    stride = max(1, len(series) // 350)
    sampled = series[::stride]
    if sampled[-1] != series[-1]:
        sampled.append(series[-1])

    return {
        "metrics": {
            "final_value": round(final_y, 4),
            "steady_state_error": round(steady_error, 4),
            "overshoot_pct": round(overshoot_pct, 2),
            "peak_time_sec": round(peak_time, 3),
            "rise_time_sec": round(rise_time, 3) if rise_time is not None else None,
            "settling_time_sec": round(settling_time, 3) if settling_time is not None else None,
            "iae": round(iae, 4),
        },
        "series": sampled,
    }


def _fft_radix2(x: list[complex]) -> list[complex]:
    """İteratif Cooley-Tukey Radix-2 FFT (N, 2'nin kuvveti olmalıdır)."""
    n = len(x)
    if n <= 1:
        return list(x)

    # Bit-reversal permütasyonu
    bits = n.bit_length() - 1
    out = [0j] * n
    for i in range(n):
        rev = int(f"{i:0{bits}b}"[::-1], 2)
        out[rev] = complex(x[i])

    size = 2
    while size <= n:
        half = size // 2
        w_step = cmath.exp(-2j * math.pi / size)
        for start in range(0, n, size):
            w = 1 + 0j
            for k in range(half):
                t = w * out[start + k + half]
                u = out[start + k]
                out[start + k] = u + t
                out[start + k + half] = u - t
                w *= w_step
        size *= 2
    return out


def generate_multitone_signal(
    tones: list[dict[str, float]],
    sample_rate_hz: float = 1000.0,
    duration_sec: float = 0.512,
    noise_rms: float = 0.02,
    seed: int | None = 42,
) -> list[float]:
    """Çoklu sinüs bileşenli test sinyali üretir."""
    fs = max(10.0, float(sample_rate_hz))
    n = max(16, min(4096, int(round(fs * float(duration_sec)))))
    rng = random.Random(seed)
    samples: list[float] = []
    for i in range(n):
        t = i / fs
        val = sum(
            float(tone.get("amp", 1.0)) * math.sin(2.0 * math.pi * float(tone["freq_hz"]) * t)
            for tone in tones
        )
        if noise_rms > 0:
            val += rng.gauss(0.0, float(noise_rms))
        samples.append(round(val, 6))
    return samples


def compute_fft_spectrum(
    samples: list[float],
    sample_rate_hz: float = 1000.0,
    window: str = "hann",
) -> dict[str, Any]:
    """Tek taraflı FFT genlik spektrumu, baskın tepe noktaları ve THD (%) hesaplar."""
    if len(samples) < 8:
        raise ValueError("FFT için en az 8 örnek gereklidir.")
    fs = float(sample_rate_hz)
    if fs <= 0:
        raise ValueError("Örnekleme frekansı pozitif olmalıdır.")

    raw = [float(s) for s in samples]
    n_orig = len(raw)
    win_name = window.strip().lower()
    if win_name not in ("hann", "hamming", "rect"):
        raise ValueError("Pencere 'hann', 'hamming' veya 'rect' olmalıdır.")

    if win_name == "hann":
        weights = [0.5 * (1.0 - math.cos(2.0 * math.pi * i / (n_orig - 1))) for i in range(n_orig)]
    elif win_name == "hamming":
        weights = [0.54 - 0.46 * math.cos(2.0 * math.pi * i / (n_orig - 1)) for i in range(n_orig)]
    else:
        weights = [1.0] * n_orig

    coherent_gain = sum(weights) / n_orig
    windowed = [val * w for val, w in zip(raw, weights)]

    # 2'nin kuvvetine zero-padding
    n_fft = 1 << (n_orig - 1).bit_length()
    padded = [complex(v, 0.0) for v in windowed] + [0j] * (n_fft - n_orig)
    spectrum_c = _fft_radix2(padded)

    half = n_fft // 2
    scale = 2.0 / (n_orig * coherent_gain)
    bins: list[dict[str, float]] = []
    for k in range(half):
        freq = (k * fs) / n_fft
        mag = abs(spectrum_c[k]) * (1.0 / (n_orig * coherent_gain) if k == 0 else scale)
        db = 20.0 * math.log10(max(mag, 1e-9))
        bins.append({
            "freq_hz": round(freq, 3),
            "magnitude": round(mag, 5),
            "db": round(db, 2),
        })

    # DC hariç en güçlü frekans ve harmonik THD tahmini
    ac_bins = bins[1:]
    fundamental = max(ac_bins, key=lambda b: b["magnitude"])
    f0 = fundamental["freq_hz"]
    a1 = max(fundamental["magnitude"], 1e-9)

    harmonic_sq = 0.0
    if f0 > 0:
        for h in range(2, 6):
            target_f = h * f0
            if target_f >= fs / 2.0:
                break
            near = min(ac_bins, key=lambda b: abs(b["freq_hz"] - target_f))
            if abs(near["freq_hz"] - target_f) <= (fs / n_fft) * 1.6:
                harmonic_sq += near["magnitude"] ** 2
    thd_pct = (math.sqrt(harmonic_sq) / a1) * 100.0

    top_peaks = sorted(ac_bins, key=lambda b: b["magnitude"], reverse=True)[:5]

    return {
        "n_samples": n_orig,
        "n_fft": n_fft,
        "freq_resolution_hz": round(fs / n_fft, 4),
        "fundamental_hz": f0,
        "fundamental_mag": fundamental["magnitude"],
        "thd_pct": round(thd_pct, 2),
        "top_peaks": top_peaks,
        "bins": bins,
    }
