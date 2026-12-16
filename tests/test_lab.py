"""Signal & Control Lab birim ve API testleri."""

from __future__ import annotations

import json
import threading
import unittest
import urllib.request

from signal_control_lab.dsp_control import (
    compute_fft_spectrum,
    generate_multitone_signal,
    simulate_pid_step_response,
)
from signal_control_lab.server import create_server


class DspAndControlTests(unittest.TestCase):
    def test_pid_step_response_settles(self) -> None:
        res = simulate_pid_step_response(
            kp=3.0, ki=2.0, kd=0.5, setpoint=1.0,
            plant_type="second_order", tau_or_wn=2.0, damping_zeta=0.5, duration_sec=10.0,
        )
        m = res["metrics"]
        self.assertAlmostEqual(m["final_value"], 1.0, delta=0.03)
        self.assertIsNotNone(m["rise_time_sec"])
        self.assertIsNotNone(m["settling_time_sec"])

    def test_fft_detects_fundamental_and_harmonic_thd(self) -> None:
        fs = 1024.0
        samples = generate_multitone_signal(
            [{"freq_hz": 50.0, "amp": 1.0}, {"freq_hz": 150.0, "amp": 0.25}],
            sample_rate_hz=fs,
            duration_sec=0.5,
            noise_rms=0.0,
        )
        spec = compute_fft_spectrum(samples, sample_rate_hz=fs, window="hann")
        self.assertAlmostEqual(spec["fundamental_hz"], 50.0, delta=2.0)
        self.assertAlmostEqual(spec["thd_pct"], 25.0, delta=2.0)


class LabServerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.server = create_server("127.0.0.1", 0)
        cls.port = cls.server.server_address[1]
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.shutdown()
        cls.server.server_close()

    def test_pid_and_fft_endpoints(self) -> None:
        req = urllib.request.Request(
            f"http://127.0.0.1:{self.port}/api/pid",
            data=json.dumps({"kp": 2.5, "ki": 1.0, "kd": 0.2}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            self.assertTrue(data["ok"])
            self.assertIn("metrics", data["result"])

        req2 = urllib.request.Request(
            f"http://127.0.0.1:{self.port}/api/fft/demo",
            data=json.dumps({"f1": 60, "a1": 1.0, "f2": 180, "a2": 0.2}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req2) as resp2:
            data2 = json.loads(resp2.read().decode("utf-8"))
            self.assertTrue(data2["ok"])
            self.assertAlmostEqual(data2["result"]["fft"]["fundamental_hz"], 60.0, delta=2.5)


if __name__ == "__main__":
    unittest.main()
