# Žmogaus kūno padėties nustatymas su UART (pėda pakelta / nuleista)

Techninės įrangos programavimas (ELESB21703), kolokviumas. Benas Varanauskas, DIEf-23.

Pagal žmogaus nuotrauką MoveNet SinglePose Lightning modelis randa 17 kūno taškų.
Programa iš kulkšnių ir klubų padėties nusprendžia, ar pėda pakelta, ir per UART
išsiunčia eilutę, pvz.:

```
POSE:PEDA PAKELTA;KAIRE, skirtumas 1.00 kojos ilgio
POSE:PEDA NULEISTA;skirtumas 0.03 kojos ilgio
```

Taisyklė: |y(dešinė kulkšnis) − y(kairė kulkšnis)| / vidutinis kojos ilgis (klubas → kulkšnis) > 0,30
reiškia „pėda pakelta“. Jei klubų ar kulkšnių pasitikėjimas < 0,2, rezultatas yra „NEZINOMA“.

Ataskaita: [Kolokviumas_pozos_atpazinimas.pdf](Kolokviumas_pozos_atpazinimas.pdf)

## Kas kur vykdyta

| Žingsnis | Kur | Failas |
|---|---|---|
| Pozos nustatymas ir UART siuntimas (19 testinių nuotraukų) | **Raspberry Pi 5** (4 GB, Raspberry Pi OS Trixie, Python 3.13, ai-edge-litert) | `pose_uart.py` |
| UART priėmimas (USB-UART keitiklis PL2303, `/dev/ttyUSB0`) | **PC** (Windows 11 + WSL2, prievadas perduotas su `usbipd`) | `receive_uart.py` |
| COCO nuotraukų atranka ir tikrųjų klasių skaičiavimas iš anotacijų | **PC** | `coco_select.py` |
| COCO nuotraukų atsisiuntimas ir MoveNet vertinimas (1275 nuotraukos) | **Raspberry Pi 5** | `coco_eval.py` |
| Rezultatų analizė, painiavos matricos | **PC** | `coco_analyze.py`, `coco_figures.py` |
| Paveikslai ir ataskaita (docx → PDF per Word) | **PC** | `make_figures.py`, `make_report.py` |
| Pi paruošimas (venv, bibliotekos) | **Raspberry Pi 5** | `setup_pi.sh` |
| Ankstyvas patikrinimas be laidų (`--port loop://`) | **PC** | `pose_uart.py` |

## Duomenys

- **Modelis:** MoveNet SinglePose Lightning, TFLite float16 v4:
  https://www.tensorflow.org/hub/tutorials/movenet
  (`models/movenet_lightning_f16.tflite`)
- **Testinės nuotraukos (19):** Wikimedia Commons (CC BY / CC BY-SA / viešoji nuosavybė), Pexels 4384679 (Yogendra Singh) ir MoveNet pamokos
  `dance_input.gif` kadrai. Kiekvienos nuotraukos autorius, licencija ir nuoroda: `test_images/sources.txt`.
- **COCO 2017 Keypoints:** https://cocodataset.org/#download
  - anotacijos: http://images.cocodataset.org/annotations/annotations_trainval2017.zip
    (naudoti `person_keypoints_val2017.json` ir `person_keypoints_train2017.json`)
  - nuotraukos siunčiamos po vieną iš `coco_url` (pvz. `http://images.cocodataset.org/val2017/...`)
  - atrinkta: 275 val2017 (visos tinkamos) + 1000 train2017 (500 pakelta + 500 nuleista, seed 42)
  - citavimas: Lin T.-Y. ir kt., Microsoft COCO: Common Objects in Context, ECCV 2014, LNCS 8693, p. 740–755, DOI 10.1007/978-3-319-10602-1_48
  - licencija: anotacijos CC BY 4.0, nuotraukos pagal Flickr naudojimo sąlygas
  - COCO nuotraukos ir anotacijos į repozitoriją neįtrauktos (~480 MB), bet jų sąrašas
    (`coco/coco_eval_list.csv`), Pi prognozės (`coco/coco_predictions.csv`) ir suvestinė
    (`coco/coco_summary.json`) yra.

## Rezultatai (trumpai)

- Testinės nuotraukos: **19/19** teisingai ir Pi 5, ir PC. Vienai nuotraukai Pi 5 reikia ~22–26 ms.
- Fizinis UART (Pi GPIO14 → PL2303 → PC): išsiųsta 19 eilučių, gauta 19, visos sutampa
  (`results/pc_uart_received.txt`).
- COCO val2017 (n=275): tikslumas 91 %, kai sprendimas priimtas (75 % su „NEZINOMA“).
  Nuleista pėda atpažinta 83 %, pakelta pėda tik 36 %. Priežastys aprašytos ataskaitos 4 skyriuje (COCO dalis).

## Paleidimas

Raspberry Pi:

```bash
bash setup_pi.sh                               # venv ~/pose-venv + bibliotekos
sudo raspi-config                              # Interface Options -> Serial: login shell NE, hardware JA
~/pose-venv/bin/python pose_uart.py test_images/*.jpg test_images/*.png --port /dev/serial0 --out results
~/pose-venv/bin/python pose_uart.py --camera --port /dev/serial0   # kamera, siunčia tik pasikeitus būsenai
```

Jungimas: Pi 8 kontaktas (GPIO14, TXD) → keitiklio RXD; Pi 6 kontaktas (GND) → GND.
Raudonas keitiklio 5 V laidas nejungiamas.

PC:

```bash
python receive_uart.py --port /dev/ttyUSB0     # Windows: --port COMx
python pose_uart.py test_images/pakelta_01.jpg --port loop:// --readback   # testas be laidų
```

COCO vertinimas:

```bash
python coco_select.py                          # PC: reikia COCO anotacijų coco/annotations/
# Pi: atsisiųsti nuotraukas pagal coco_eval_list.csv url stulpelį į coco_images/, tada:
~/pose-venv/bin/python coco_eval.py
python coco_analyze.py && python coco_figures.py && python make_report.py   # PC
```
