# 🎛️ Signal & Control Lab — PID Kontrol & Radix-2 FFT Laboratuvarı

Harici bilimsel kütüphane (`numpy`/`scipy`) gerektirmeden **saf Python 3.12** ile yazılmış **4. Derece Runge-Kutta (RK4) PID simülatörü** ve **Cooley-Tukey Radix-2 FFT spektrum/THD analizörü**.

## Özellikler
- **PID Basamak Tepkisi Simülatörü:** 1. ve 2. derece sistem modelleri, anti-windup integratör koruması, aşım ($M_p$), yükselme ($t_r$), yerleşme süresi ($t_s$), kalıcı hal hatası ve IAE metrikleri.
- **Radix-2 FFT & THD Analizörü:** Hann / Hamming / Rect pencereleme, zero-padding, tek taraflı genlik spektrumu, baskın frekans ve Toplam Harmonik Bozulma (**THD %**) hesabı.
- **Canlı Görselleştirme:** Python REST API üzerinden beslenen etkileşimli HTML5 Canvas zaman/frekans grafikleri.

## Kurulum & Çalıştırma
```bash
git clone https://github.com/Yahyaemreunal/signal-control-lab.git
cd signal-control-lab
python app.py
```
Windows üzerinde `Baslat.bat` dosyasına çift tıklayabilirsiniz (`http://127.0.0.1:8133`).

## Testler
```bash
python -m unittest discover -s tests -v
```
