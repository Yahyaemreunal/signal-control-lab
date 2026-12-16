async function postApi(path, payload) {
  const res = await fetch(path, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
  const data = await res.json();
  if (!res.ok || !data.ok) throw new Error(data.error || 'Hesaplama hatası');
  return data.result;
}

function renderMetrics(el, items) {
  el.innerHTML = items.map(([k, v]) => `<div class="metric"><span>${k}</span><strong>${v}</strong></div>`).join('');
}

document.querySelectorAll('.tab-btn').forEach((btn) => {
  btn.addEventListener('click', () => {
    document.querySelectorAll('.tab-btn').forEach((b) => b.classList.remove('active'));
    document.querySelectorAll('.grid').forEach((g) => g.classList.remove('active'));
    btn.classList.add('active');
    document.getElementById(`tab-${btn.dataset.tab}`).classList.add('active');
  });
});

function drawPidPlot(series) {
  const canvas = document.getElementById('pid-canvas');
  const ctx = canvas.getContext('2d');
  const w = canvas.width;
  const h = canvas.height;
  ctx.clearRect(0, 0, w, h);
  const pad = { l: 48, r: 20, t: 22, b: 30 };
  const pw = w - pad.l - pad.r;
  const ph = h - pad.t - pad.b;

  const tmax = series[series.length - 1].t || 1;
  const ys = series.flatMap((p) => [p.setpoint, p.output]);
  let ymin = Math.min(0, ...ys);
  let ymax = Math.max(1.2, ...ys) * 1.1;
  const xOf = (t) => pad.l + (t / tmax) * pw;
  const yOf = (y) => pad.t + ((ymax - y) / (ymax - ymin)) * ph;

  ctx.strokeStyle = '#172338';
  for (let i = 0; i <= 4; i++) {
    const gy = pad.t + (ph * i) / 4;
    ctx.beginPath(); ctx.moveTo(pad.l, gy); ctx.lineTo(w - pad.r, gy); ctx.stroke();
  }

  // Referans
  ctx.strokeStyle = '#f59e0b';
  ctx.setLineDash([5, 4]);
  ctx.beginPath();
  series.forEach((p, idx) => {
    const x = xOf(p.t);
    const y = yOf(p.setpoint);
    idx === 0 ? ctx.moveTo(x, y) : ctx.lineTo(x, y);
  });
  ctx.stroke();
  ctx.setLineDash([]);

  // Sistem çıkışı y(t)
  ctx.strokeStyle = '#38bdf8';
  ctx.lineWidth = 2.5;
  ctx.beginPath();
  series.forEach((p, idx) => {
    const x = xOf(p.t);
    const y = yOf(p.output);
    idx === 0 ? ctx.moveTo(x, y) : ctx.lineTo(x, y);
  });
  ctx.stroke();

  ctx.fillStyle = '#38bdf8';
  ctx.font = '12px monospace';
  ctx.fillText('— Çıkış y(t)', pad.l + 8, pad.t + 14);
  ctx.fillStyle = '#f59e0b';
  ctx.fillText('-- Referans r(t)', pad.l + 115, pad.t + 14);
}

function drawFftPlots(samples, bins) {
  const tc = document.getElementById('fft-time-canvas');
  const tctx = tc.getContext('2d');
  tctx.clearRect(0, 0, tc.width, tc.height);
  const pad = { l: 44, r: 16, t: 16, b: 20 };
  const smin = Math.min(...samples);
  const smax = Math.max(...samples);
  const span = Math.max(0.1, smax - smin);
  tctx.strokeStyle = '#34d399';
  tctx.lineWidth = 1.8;
  tctx.beginPath();
  samples.forEach((v, i) => {
    const x = pad.l + (i / (samples.length - 1)) * (tc.width - pad.l - pad.r);
    const y = pad.t + ((smax - v) / span) * (tc.height - pad.t - pad.b);
    i === 0 ? tctx.moveTo(x, y) : tctx.lineTo(x, y);
  });
  tctx.stroke();
  tctx.fillStyle = '#94a3b8';
  tctx.font = '11px monospace';
  tctx.fillText('Zaman Domeni x(t)', pad.l + 6, pad.t + 12);

  const fc = document.getElementById('fft-freq-canvas');
  const fctx = fc.getContext('2d');
  fctx.clearRect(0, 0, fc.width, fc.height);
  const fmax = bins[bins.length - 1].freq_hz || 1;
  const maxMag = Math.max(0.1, ...bins.map((b) => b.magnitude));
  const fw = fc.width - pad.l - pad.r;
  const fh = fc.height - pad.t - 28;
  fctx.strokeStyle = '#38bdf8';
  fctx.lineWidth = 2;
  fctx.beginPath();
  bins.forEach((b, i) => {
    const x = pad.l + (b.freq_hz / fmax) * fw;
    const y = pad.t + (1 - b.magnitude / maxMag) * fh;
    i === 0 ? fctx.moveTo(x, y) : fctx.lineTo(x, y);
  });
  fctx.stroke();
  fctx.fillStyle = '#94a3b8';
  fctx.font = '11px monospace';
  fctx.fillText(`Frekans Spektrumu (0 - ${fmax.toFixed(0)} Hz)`, pad.l + 6, pad.t + 12);
}

document.getElementById('btn-run-pid').addEventListener('click', async () => {
  const res = await postApi('/api/pid', {
    kp: Number(document.getElementById('pid-kp').value),
    ki: Number(document.getElementById('pid-ki').value),
    kd: Number(document.getElementById('pid-kd').value),
    setpoint: Number(document.getElementById('pid-sp').value),
    plant_type: document.getElementById('pid-plant').value,
    tau_or_wn: Number(document.getElementById('pid-param').value),
    damping_zeta: Number(document.getElementById('pid-zeta').value),
    duration_sec: Number(document.getElementById('pid-dur').value),
  });
  const m = res.metrics;
  renderMetrics(document.getElementById('pid-metrics'), [
    ['Aşım (Mp)', `%${m.overshoot_pct}`],
    ['Yükselme (tr)', m.rise_time_sec !== null ? `${m.rise_time_sec} s` : '—'],
    ['Yerleşme (ts)', m.settling_time_sec !== null ? `${m.settling_time_sec} s` : '—'],
    ['Kalıcı Hata', `${m.steady_state_error}`],
    ['IAE İndeksi', `${m.iae}`],
  ]);
  drawPidPlot(res.series);
});

document.getElementById('btn-run-fft').addEventListener('click', async () => {
  const res = await postApi('/api/fft/demo', {
    sample_rate_hz: Number(document.getElementById('fft-fs').value),
    window: document.getElementById('fft-win').value,
    f1: Number(document.getElementById('fft-f1').value),
    a1: Number(document.getElementById('fft-a1').value),
    f2: Number(document.getElementById('fft-f2').value),
    a2: Number(document.getElementById('fft-a2').value),
    noise_rms: Number(document.getElementById('fft-noise').value),
  });
  const f = res.fft;
  renderMetrics(document.getElementById('fft-metrics'), [
    ['Baskın Frekans', `${f.fundamental_hz} Hz`],
    ['Tepe Genlik', `${f.fundamental_mag}`],
    ['THD', `%${f.thd_pct}`],
    ['FFT Çözünürlük', `${f.freq_resolution_hz} Hz (${f.n_fft} nokta)`],
  ]);
  drawFftPlots(res.samples, f.bins);
});

document.getElementById('btn-run-pid').click();
document.getElementById('btn-run-fft').click();
