#!/usr/bin/env python3
"""Žmogaus kūno padėties demonstracija: pėda pakelta / pėda nuleista.

Programa:
  1. nuskaito žmogaus nuotrauką (arba kadrą iš kameros),
  2. su MoveNet SinglePose Lightning (TensorFlow Lite) randa 17 kūno taškų,
  3. pagal kulkšnių aukščių skirtumą nustato, ar pėda pakelta,
  4. rezultatą siunčia UART sąsaja (pvz. Raspberry Pi GPIO14 -> USB-UART -> PC),
  5. išsaugo nuotrauką su nupieštu skeletu ir užrašu.

Naudojimas:
  python3 pose_uart.py nuotrauka.jpg --port /dev/serial0
  python3 pose_uart.py --camera --port /dev/serial0      # kadras iš kameros
  python3 pose_uart.py nuotrauka.jpg --port loop:// --readback   # testas be laidų
"""

import argparse
import time
from pathlib import Path

import cv2              # nuotraukų skaitymas, piešimas
import numpy as np      # masyvai
import serial           # UART (pyserial)

# TFLite interpretatorius: pirmiausia bandome lengvus paketus (Raspberry Pi),
# jei jų nėra - pilną TensorFlow (kompiuteryje).
try:
    from ai_edge_litert.interpreter import Interpreter
except ImportError:
    try:
        from tflite_runtime.interpreter import Interpreter
    except ImportError:
        import tensorflow as tf
        Interpreter = tf.lite.Interpreter

# Numatytasis modelis guli šalia programos aplanke models/
MODEL_PATH = Path(__file__).parent / "models" / "movenet_lightning_f16.tflite"
INPUT_SIZE = 192        # MoveNet Lightning įėjimas: 192 x 192 x 3, uint8

# MoveNet grąžina 17 taškų šia tvarka (COCO formatas)
KEYPOINTS = ["nosis", "k_akis", "d_akis", "k_ausis", "d_ausis",
             "k_petys", "d_petys", "k_alkune", "d_alkune", "k_riesas",
             "d_riesas", "k_klubas", "d_klubas", "k_kelis", "d_kelis",
             "k_kulksnis", "d_kulksnis"]
L_HIP, R_HIP, L_KNEE, R_KNEE, L_ANKLE, R_ANKLE = 11, 12, 13, 14, 15, 16

# Skeleto linijos piešimui (taškų porų indeksai)
EDGES = [(0, 1), (0, 2), (1, 3), (2, 4), (5, 6), (5, 7), (7, 9), (6, 8),
         (8, 10), (5, 11), (6, 12), (11, 12), (11, 13), (13, 15), (12, 14),
         (14, 16)]

MIN_SCORE = 0.2         # mažesnio pasitikėjimo taškai laikomi nepatikimais
RAISE_RATIO = 0.30      # kulkšnių skirtumas / kojos ilgis, nuo kurio pėda pakelta


def load_model(path):
    """Įkelia TFLite modelį ir grąžina interpretatorių bei tenzorių indeksus."""
    interpreter = Interpreter(model_path=str(path))
    interpreter.allocate_tensors()                      # išskiria atmintį
    inp = interpreter.get_input_details()[0]["index"]
    out = interpreter.get_output_details()[0]["index"]
    return interpreter, inp, out


def detect_pose(interpreter, inp, out, image_bgr):
    """Grąžina 17 taškų masyvą [x, y, pasitikėjimas] originalios nuotraukos pikseliais."""
    h, w = image_bgr.shape[:2]
    # Nuotrauką papildome iki kvadrato (kad nesikeistų proporcijos)
    side = max(h, w)
    square = np.zeros((side, side, 3), dtype=np.uint8)
    square[:h, :w] = image_bgr
    rgb = cv2.cvtColor(square, cv2.COLOR_BGR2RGB)       # modelis tikisi RGB
    small = cv2.resize(rgb, (INPUT_SIZE, INPUT_SIZE))
    tensor = np.expand_dims(small, axis=0).astype(np.uint8)   # [1,192,192,3]

    interpreter.set_tensor(inp, tensor)
    interpreter.invoke()                                # išvedimas (inference)
    kp = interpreter.get_tensor(out)[0, 0]              # [17, 3]: y, x, score

    # Normalizuotas koordinates (0..1 kvadrate) verčiame į pikselius
    points = np.zeros((17, 3), dtype=np.float32)
    points[:, 0] = kp[:, 1] * side                      # x
    points[:, 1] = kp[:, 0] * side                      # y (žemyn didėja)
    points[:, 2] = kp[:, 2]                             # pasitikėjimas
    return points


def classify_foot(points):
    """Nustato pėdos padėtį pagal kulkšnių aukščių skirtumą.

    Grąžina (būsena, paaiškinimas), kur būsena yra
    'PEDA PAKELTA', 'PEDA NULEISTA' arba 'NEZINOMA'.
    """
    needed = [L_HIP, R_HIP, L_ANKLE, R_ANKLE]
    if np.any(points[needed, 2] < MIN_SCORE):           # kojos nematomos
        return "NEZINOMA", "kulksnys ar klubai neaptikti"

    # Kojos ilgis = vidutinis atstumas klubas -> kulkšnis (mastelio vienetas)
    leg_l = np.linalg.norm(points[L_ANKLE, :2] - points[L_HIP, :2])
    leg_r = np.linalg.norm(points[R_ANKLE, :2] - points[R_HIP, :2])
    leg = max((leg_l + leg_r) / 2, 1.0)

    # Teigiamas skirtumas -> kairė kulkšnis aukščiau (mažesnis y)
    diff = points[R_ANKLE, 1] - points[L_ANKLE, 1]
    ratio = abs(diff) / leg
    if ratio > RAISE_RATIO:
        side = "KAIRE" if diff > 0 else "DESINE"
        return "PEDA PAKELTA", f"{side}, skirtumas {ratio:.2f} kojos ilgio"
    return "PEDA NULEISTA", f"skirtumas {ratio:.2f} kojos ilgio"


def draw(image_bgr, points, state, info):
    """Nupiešia skeletą ir rezultatą ant nuotraukos kopijos."""
    img = image_bgr.copy()
    thick = max(2, img.shape[1] // 300)
    for a, b in EDGES:                                   # skeleto linijos
        if points[a, 2] > MIN_SCORE and points[b, 2] > MIN_SCORE:
            pa = tuple(int(v) for v in points[a, :2])
            pb = tuple(int(v) for v in points[b, :2])
            cv2.line(img, pa, pb, (255, 200, 0), thick)
    for i, (x, y, s) in enumerate(points):               # taškai
        if s > MIN_SCORE:
            color = (0, 0, 255) if i in (L_ANKLE, R_ANKLE) else (0, 255, 0)
            cv2.circle(img, (int(x), int(y)), thick * 2, color, -1)
    color = {"PEDA PAKELTA": (0, 0, 255), "PEDA NULEISTA": (0, 160, 0)}.get(state, (0, 140, 255))
    scale = img.shape[1] / 700
    cv2.putText(img, state, (10, int(40 * scale)), cv2.FONT_HERSHEY_SIMPLEX,
                1.2 * scale, color, max(2, int(3 * scale)))
    cv2.putText(img, info, (10, int(75 * scale)), cv2.FONT_HERSHEY_SIMPLEX,
                0.6 * scale, color, max(1, int(2 * scale)))
    return img


def open_uart(port, baud):
    """Atidaro UART prievadą; 'loop://' - pyserial vidinis atgalinis ryšys testui."""
    return serial.serial_for_url(port, baudrate=baud, bytesize=8, parity="N",
                                 stopbits=1, timeout=1)


def send_state(uart, state, info):
    """Siunčia vieną eilutę UART sąsaja, pvz. 'POSE:PEDA PAKELTA;KAIRE...\\n'."""
    line = f"POSE:{state};{info}\n"
    uart.write(line.encode("ascii", errors="replace"))  # UART siunčia baitus
    uart.flush()
    return line


def process(image_bgr, name, model, uart, out_dir, readback=False):
    """Vienos nuotraukos apdorojimas: poza -> klasė -> UART -> paveikslas."""
    t0 = time.perf_counter()
    points = detect_pose(*model, image_bgr)
    t_ms = (time.perf_counter() - t0) * 1000             # išvedimo trukmė
    state, info = classify_foot(points)
    line = send_state(uart, state, info)
    # Atgalinio ryšio testas: TX sujungtas su RX (laidas arba loop://)
    echo = uart.readline().decode(errors="replace").strip() if readback else ""
    print(f"{name}: {state:14s} ({info}), MoveNet {t_ms:.0f} ms, UART -> {line.strip()}"
          + (f" | gauta: {echo}" if echo else ""))
    if out_dir:
        cv2.imwrite(str(Path(out_dir) / f"{Path(name).stem}_rezultatas.jpg"),
                    draw(image_bgr, points, state, info))
    return state


def main():
    ap = argparse.ArgumentParser(description="Pėda pakelta/nuleista -> UART")
    ap.add_argument("images", nargs="*", help="nuotraukų failai")
    ap.add_argument("--camera", action="store_true", help="naudoti kamerą (0)")
    ap.add_argument("--port", default="/dev/serial0", help="UART prievadas")
    ap.add_argument("--baud", type=int, default=115200, help="greitis, bit/s")
    ap.add_argument("--out", default="results", help="aplankas paveikslams")
    ap.add_argument("--model", default=str(MODEL_PATH), help="TFLite modelis")
    ap.add_argument("--readback", action="store_true",
                    help="nuskaityti išsiųstą eilutę atgal (TX sujungtas su RX)")
    args = ap.parse_args()

    Path(args.out).mkdir(parents=True, exist_ok=True)
    model = load_model(args.model)
    uart = open_uart(args.port, args.baud)

    if args.camera:                                      # nepertraukiamas režimas
        cap = cv2.VideoCapture(0)
        last = None
        try:
            while True:
                ok, frame = cap.read()
                if not ok:
                    break
                points = detect_pose(*model, frame)
                state, info = classify_foot(points)
                if state != last:                        # siunčiame tik pasikeitus
                    print(send_state(uart, state, info).strip())
                    last = state
        except KeyboardInterrupt:
            pass
        cap.release()
    for path in args.images:                             # nuotraukų režimas
        img = cv2.imread(path)
        if img is None:
            print(f"{path}: nepavyko atidaryti")
            continue
        process(img, Path(path).name, model, uart, args.out, args.readback)
    uart.close()


if __name__ == "__main__":
    main()
