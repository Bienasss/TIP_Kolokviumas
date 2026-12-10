"""Figures for the answer: block diagram, wiring, results grid."""
from pathlib import Path

import cv2
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

ROOT = Path(__file__).parent
FIG = ROOT / "figures"
FIG.mkdir(exist_ok=True)
BLUE, ORANGE, GREEN, GRAY = "#257de0", "#f47230", "#00b894", "#555555"


def box(ax, x, y, w, h, text, color):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.08",
                                fc=color, ec="none", alpha=0.15))
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.08",
                                fc="none", ec=color, lw=1.6))
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=9, color="#222")


def arrow(ax, x1, y1, x2, y2, label=""):
    ax.annotate("", (x2, y2), (x1, y1), arrowprops=dict(arrowstyle="->", lw=1.5, color=GRAY))
    if label:
        ax.text((x1 + x2) / 2, (y1 + y2) / 2 + 0.12, label, ha="center", fontsize=7.5, color=GRAY)


# 1) Block diagram -------------------------------------------------------------
fig, ax = plt.subplots(figsize=(10, 2.6))
ax.set_xlim(0, 11.0)
ax.set_ylim(0, 2.6)
ax.axis("off")
steps = [
    ("Nuotrauka /\nkameros kadras", ORANGE),
    ("Paruošimas\nkvadratas, 192×192,\nRGB, uint8", BLUE),
    ("MoveNet Lightning\n(TFLite)\n17 kūno taškų", BLUE),
    ("Taisyklė:\nkulkšnių aukščių\nskirtumas > 0,30\nkojos ilgio", BLUE),
    ("UART\n115200 8N1\nGPIO14 (TX)", GREEN),
    ("PC terminalas\nper USB-UART", GREEN),
]
w, gap = 1.55, 0.25
for i, (t, c) in enumerate(steps):
    x = 0.1 + i * (w + gap)
    box(ax, x, 0.7, w, 1.3, t, c)
    if i:
        arrow(ax, x - gap, 1.35, x, 1.35)
ax.text(0.1 + 2.5 * (w + gap), 0.3, "Raspberry Pi (Python, ai-edge-litert, OpenCV, pyserial)",
        ha="center", fontsize=8.5, color=BLUE)
ax.plot([0.1, 0.1 + 5 * (w + gap) - gap], [0.5, 0.5], color=BLUE, lw=1)
fig.tight_layout()
fig.savefig(FIG / "1_blokine_schema.png", dpi=160)
plt.close(fig)

# 2) Wiring ---------------------------------------------------------------------
fig, ax = plt.subplots(figsize=(8, 3))
ax.set_xlim(0, 8)
ax.set_ylim(0, 3)
ax.axis("off")
box(ax, 0.2, 0.3, 2.6, 2.4, "", BLUE)
ax.text(1.5, 2.45, "Raspberry Pi", ha="center", fontsize=10, weight="bold")
box(ax, 5.2, 0.3, 2.6, 2.4, "", GREEN)
ax.text(6.5, 2.45, "USB-UART keitiklis\n(PL2303HX / FT232, 3,3 V)", ha="center", va="top", fontsize=9,
        weight="bold")
pins = [("8 kontaktas – GPIO14 (TXD)", "RXD", 1.8, ORANGE),
        ("10 kontaktas – GPIO15 (RXD)", "TXD", 1.25, GRAY),
        ("6 kontaktas – GND", "GND", 0.7, "#222")]
for left, right, y, c in pins:
    ax.text(0.35, y, left, va="center", fontsize=8.5)
    ax.text(5.35, y, right, va="center", fontsize=9)
    ax.plot([2.8, 5.2], [y, y], color=c, lw=2.2, ls="--" if right == "TXD" else "-")
ax.text(4.0, 1.4, "(nebūtina)", ha="center", fontsize=7.5, color=GRAY)
ax.annotate("", (7.95, 1.5), (7.8, 1.5))
ax.text(4.0, 0.08, "TX → RX sukryžiuota, bendras GND; keitiklis USB jungtimi į PC (/dev/ttyUSB0 / COMx)",
        ha="center", fontsize=8, color=GRAY)
fig.tight_layout()
fig.savefig(FIG / "2_sujungimo_schema.png", dpi=160)
plt.close(fig)

# 3) Results grid -----------------------------------------------------------------
names = ["pakelta_01", "pakelta_03", "pakelta_08", "pakelta_11",
         "nuleista_01", "nuleista_04", "nuleista_07_pexels", "nuleista_dance_021"]
fig, axes = plt.subplots(2, 4, figsize=(12, 7.5))
for ax, n in zip(axes.ravel(), names):
    img = cv2.imread(str(ROOT / "results" / "test" / f"{n}_rezultatas.jpg"))
    ax.imshow(cv2.cvtColor(img, cv2.COLOR_BGR2RGB))
    ax.set_title(n, fontsize=9)
    ax.axis("off")
fig.tight_layout()
fig.savefig(FIG / "3_rezultatai.png", dpi=130)
plt.close(fig)
print("figures written to", FIG)
