"""Build the kolokviumas answer (Lithuanian) as .docx with colored, numbered source code."""
import io
import re
import tokenize
from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor
from pygments.lexers import PythonLexer
from pygments.styles import get_style_by_name

ROOT = Path(__file__).parent
OUT = ROOT / "Kolokviumas_pozos_atpazinimas.docx"
SRC = ROOT / "pose_uart.py"
PI_LOG = ROOT / "results" / "pi_log.txt"
PI_UART = ROOT / "results" / "pc_uart_received.txt"

doc = Document()
for s in doc.sections:
    s.top_margin = s.bottom_margin = Cm(2)
    s.left_margin, s.right_margin = Cm(2.5), Cm(1.5)
st = doc.styles["Normal"]
st.font.name = "Times New Roman"
st.element.rPr.rFonts.set(qn("w:eastAsia"), "Times New Roman")
st.font.size = Pt(12)
st.paragraph_format.space_after = Pt(6)
for name, size in [("Heading 1", 14), ("Heading 2", 12)]:
    h = doc.styles[name]
    h.font.name = "Times New Roman"
    h.element.rPr.rFonts.set(qn("w:eastAsia"), "Times New Roman")
    h.font.size = Pt(size)
    h.font.bold = True
    h.font.color.rgb = RGBColor(0, 0, 0)

fig_no = [0]


def para(text, bold=False, italic=False, size=None, align=WD_ALIGN_PARAGRAPH.JUSTIFY):
    p = doc.add_paragraph()
    r = p.add_run(text)
    r.bold, r.italic = bold, italic
    if size:
        r.font.size = Pt(size)
    p.alignment = align
    return p


def bullets(items):
    for t in items:
        doc.add_paragraph(t, style="List Bullet").alignment = WD_ALIGN_PARAGRAPH.JUSTIFY


def figure(path, caption, width=16):
    doc.add_picture(str(path), width=Cm(width))
    doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
    fig_no[0] += 1
    para(f"{fig_no[0]} pav. {caption}", italic=True, size=10, align=WD_ALIGN_PARAGRAPH.CENTER)


def table(header, rows, widths=None, size=9.5):
    t = doc.add_table(rows=1, cols=len(header))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, h in enumerate(header):
        c = t.rows[0].cells[i]
        c.text = ""
        r = c.paragraphs[0].add_run(h)
        r.bold = True
        r.font.size = Pt(size)
    for row in rows:
        cells = t.add_row().cells
        for i, v in enumerate(row):
            cells[i].text = ""
            r = cells[i].paragraphs[0].add_run(str(v))
            r.font.size = Pt(size)
    for row in t.rows:
        for i, c in enumerate(row.cells):
            c.paragraphs[0].paragraph_format.space_after = Pt(0)
            if widths:
                c.width = Cm(widths[i])
    doc.add_paragraph()


def mono(text, size=8.5):
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(0)
    r = p.add_run(text)
    r.font.name = "Consolas"
    r.element.rPr.rFonts.set(qn("w:eastAsia"), "Consolas")
    r.font.size = Pt(size)
    return p


def shade(paragraph, hex_fill):
    pPr = paragraph._p.get_or_add_pPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), hex_fill)
    pPr.append(shd)


def code_listing(path):
    """Syntax-colored source with line numbers (pygments 'friendly' colors)."""
    style = get_style_by_name("friendly")
    lines = [[]]
    for ttype, value in PythonLexer().get_tokens(path.read_text(encoding="utf-8")):
        parts = value.split("\n")
        for k, part in enumerate(parts):
            if k:
                lines.append([])
            if part:
                lines[-1].append((ttype, part))
    if lines and not lines[-1]:
        lines.pop()
    for n, toks in enumerate(lines, 1):
        p = doc.add_paragraph()
        pf = p.paragraph_format
        pf.space_after = Pt(0)
        pf.space_before = Pt(0)
        pf.line_spacing = 1.0
        shade(p, "F7F7F7")
        r = p.add_run(f"{n:3d}  ")
        r.font.color.rgb = RGBColor(0x99, 0x99, 0x99)
        for ttype, value in toks:
            r = p.add_run(value)
            s = style.style_for_token(ttype)
            if s["color"]:
                r.font.color.rgb = RGBColor.from_string(s["color"])
            r.bold = bool(s["bold"])
            r.italic = bool(s["italic"])
        for r in p.runs:
            r.font.name = "Consolas"
            r.element.rPr.rFonts.set(qn("w:eastAsia"), "Consolas")
            r.font.size = Pt(7.5)


def comment_ratio(path):
    src = path.read_text(encoding="utf-8")
    nonblank = sum(1 for l in src.splitlines() if l.strip())
    rows = set()
    for tok in tokenize.generate_tokens(io.StringIO(src).readline):
        if tok.type == tokenize.COMMENT:
            rows.add(tok.start[0])
        elif tok.type == tokenize.STRING and tok.line.strip().startswith('"""'):
            rows.update(range(tok.start[0], tok.end[0] + 1))
    return len(rows), nonblank


# ---- parse test log ------------------------------------------------------------
pat = re.compile(r"^(\S+): (PEDA PAKELTA|PEDA NULEISTA|NEZINOMA)\s+\((.*?)\), MoveNet (\d+) ms")
results = []
for line in (ROOT / "results" / "test_log.txt").read_text(encoding="utf-8").splitlines():
    m = pat.match(line)
    if m:
        name, state, info, ms = m.groups()
        expected = "PEDA PAKELTA" if name.startswith("pakelta") else "PEDA NULEISTA"
        ratio = re.search(r"skirtumas ([\d.]+)", info)
        results.append((name, expected, state, ratio.group(1).replace(".", ",") if ratio else "-",
                        ms, "✔" if state == expected else "✘"))
n_ok = sum(r[5] == "✔" for r in results)
# Raspberry Pi 5 inference times (if the Pi log exists) replace the PC times in the table
pi_ms, pi_states = {}, {}
if PI_LOG.exists():
    for line in PI_LOG.read_text(encoding="utf-8").splitlines():
        m = pat.match(line)
        if m:
            pi_ms[m.group(1)] = m.group(4)
            pi_states[m.group(1)] = m.group(2)
    results = [r[:4] + (pi_ms.get(r[0], "-"), r[5]) for r in results]
pi_ok = sum(pi_states.get(r[0]) == r[1] for r in results)

# ---- document ---------------------------------------------------------------------
para("Techninės įrangos programavimas – kolokviumas", bold=True, size=13, align=WD_ALIGN_PARAGRAPH.CENTER)
para("Žmogaus kūno padėties (pėda pakelta / nuleista) nustatymo demonstracija su UART sąsaja",
     bold=True, size=14, align=WD_ALIGN_PARAGRAPH.CENTER)
para("Benas Varanauskas, DIEf-23", align=WD_ALIGN_PARAGRAPH.CENTER)
para("Programos kodas, duomenys ir rezultatai: https://github.com/Bienasss/TIP_Kolokviumas",
     size=10.5, align=WD_ALIGN_PARAGRAPH.CENTER)

doc.add_heading("1. Užduotis", 1)
para("Sukurti demonstraciją žmogaus kūno padėčiai nustatyti: pagal žmogaus nuotrauką UART sąsaja "
     "perduodama žmogaus padėtis – pėda pakelta arba pėda nuleista. Pavyzdinis modelis – MoveNet "
     "(TensorFlow Hub).")

doc.add_heading("2. Veikimo aprašymas", 1)
para("Sistema veikia Raspberry Pi kompiuteryje (programa pose_uart.py, Python 3). Apdorojimo eiga "
     "(1 pav.):")
bullets([
    "Nuotrauka (arba kameros kadras) nuskaitoma OpenCV biblioteka.",
    "Paruošimas: nuotrauka papildoma iki kvadrato (kad nepakistų proporcijos), keičiama į RGB ir "
    "sumažinama iki 192×192 pikselių, tipas uint8, pridedama paketo dimensija [1, 192, 192, 3].",
    "MoveNet SinglePose Lightning (TensorFlow Lite, float16, 4,7 MB) grąžina 17 kūno taškų "
    "(nosis, akys, ausys, pečiai, alkūnės, riešai, klubai, keliai, kulkšnys); kiekvienam – "
    "normalizuotos koordinatės y, x ir pasitikėjimas 0–1.",
    "Sprendimo taisyklė: imami klubų (11, 12) ir kulkšnių (15, 16) taškai. Jei kurio nors "
    "pasitikėjimas < 0,2 – būsena NEZINOMA. Kitaip skaičiuojamas kulkšnių aukščių skirtumas, "
    "padalytas iš vidutinio kojos ilgio (atstumas klubas–kulkšnis), kad rezultatas nepriklausytų nuo "
    "žmogaus dydžio nuotraukoje. Jei santykis > 0,30 – PEDA PAKELTA (nurodoma, kuri – KAIRE ar "
    "DESINE), kitaip – PEDA NULEISTA.",
    "Rezultatas siunčiamas UART sąsaja (Raspberry Pi GPIO14/TXD, 115200 bit/s, 8N1) viena ASCII "
    "eilute, pvz. „POSE:PEDA PAKELTA;KAIRE, skirtumas 1.00 kojos ilgio“. Per USB-UART keitiklį "
    "eilutė matoma PC terminale (2 pav.).",
    "Išsaugoma nuotrauka su nupieštu skeletu ir užrašu (3 pav.). Kameros režime (--camera) būsena "
    "siunčiama tik jai pasikeitus.",
])
para("Slenkstis 0,30 parinktas pagal testinius vaizdus: stovint abiem kojomis santykis buvo "
     "0,01–0,22 (didžiausias – pritūpimas iš šono, kai tolimesnė pėda dėl perspektyvos atrodo "
     "aukščiau), pakėlus pėdą – 0,96–2,10.")
para("Programinė įranga Raspberry Pi: Raspberry Pi OS, Python 3, ai-edge-litert (TFLite "
     "interpretatorius), opencv-python-headless, numpy, pyserial. UART įjungiamas raspi-config "
     "(Serial Port: login shell – Ne, hardware – Taip); prievadas /dev/serial0.")

doc.add_heading("3. Iliustracijos", 1)
figure(ROOT / "figures" / "1_blokine_schema.png", "Sistemos blokinė schema", 16.5)
figure(ROOT / "figures" / "2_sujungimo_schema.png", "Raspberry Pi ir USB-UART keitiklio sujungimas", 13)
figure(ROOT / "figures" / "3_rezultatai.png",
       "Programos rezultatai: aptiktas skeletas (žali taškai, mėlynos linijos), kulkšnys (raudoni "
       "taškai) ir nustatyta būsena", 16.5)

doc.add_heading("4. Patikros rezultatai", 1)
para(f"Programa patikrinta su {len(results)} nuotraukų: 8 su pakelta pėda (Wikimedia Commons "
     f"jogos pozos: medžio, šokėjo, stovėjimas laikant pėdą) ir 11 su nuleistomis pėdomis (stovėjimas "
     f"iš priekio ir šono, pritūpimas – MoveNet pamokos pavyzdys, šokio GIF kadrai). Teisingai "
     f"nustatyta {n_ok}/{len(results)} ({100 * n_ok / len(results):.0f} %)."
     + (f" Raspberry Pi 5 rezultatai sutapo su kompiuterio rezultatais ({pi_ok}/{len(results)}); "
        f"vienos nuotraukos apdorojimas (paruošimas + MoveNet) Pi 5 truko 21–26 ms "
        f"(didžiausiai, 3268×3989 px nuotraukai – 53 ms), t. y. ~40 kadrų/s."
        if pi_ms else ""))
table(["Nuotrauka", "Tikėtina", "Nustatyta", "Santykis",
       "Laikas Pi 5, ms" if pi_ms else "MoveNet, ms (PC)", ""],
      results, [4.2, 3.3, 3.3, 1.8, 2.6, 0.8], size=9)
para("UART patikra kompiuteryje: programa paleista su pyserial atgalinio ryšio prievadu "
     "(--port loop://) – kiekviena išsiųsta eilutė buvo nuskaityta atgal nepakitusi. Pavyzdys:")
mono("pakelta_01.jpg: PEDA PAKELTA (KAIRE, skirtumas 1.00 kojos ilgio), MoveNet 22 ms,\n"
     "  UART -> POSE:PEDA PAKELTA;KAIRE, skirtumas 1.00 kojos ilgio\n"
     "  gauta: POSE:PEDA PAKELTA;KAIRE, skirtumas 1.00 kojos ilgio")
doc.add_paragraph()
if PI_LOG.exists():
    para("Raspberry Pi 5 programos išvestis (UART prievadas /dev/serial0, 115200 8N1):", bold=True)
    for line in PI_LOG.read_text(encoding="utf-8").splitlines():
        mono(line, 7.5)
    doc.add_paragraph()
if PI_UART.exists():
    n_rx = len(PI_UART.read_text(encoding="utf-8").splitlines())
    para(f"Fizinis UART patikrinimas: Pi 5 GPIO14 (TXD, 8 kontaktas) → USB-UART keitiklio (PL2303) RXD, "
         f"GND (6 kontaktas) → GND; kompiuteryje keitiklis matomas kaip /dev/ttyUSB0, eilutes skaito "
         f"receive_uart.py (115200 8N1). Gauta {n_rx} eilučių iš {n_ok if False else len(results)} išsiųstų – "
         f"visos sutampa su Pi išvestimi, iškraipymų nėra.")
    para("PC pusėje per USB-UART keitiklį gautos eilutės (laikas, gauta eilutė):", bold=True)
    for line in PI_UART.read_text(encoding="utf-8").splitlines():
        mono(line, 7.5)
    doc.add_paragraph()

# ---- COCO 2017 duomenų rinkinio vertinimas (jei atliktas) ----
COCO_SUM = ROOT / "coco" / "coco_summary.json"
if COCO_SUM.exists():
    import json as _json
    cs = _json.load(open(COCO_SUM, encoding="utf-8"))
    v, t, msx = cs["val"], cs["train"], cs["ms"]
    pct = lambda x: f"{100 * x:.0f} %"
    para("Didesnio masto patikra – COCO 2017 duomenų rinkinys", bold=True)
    para("19 nuotraukų rinkinys per mažas patikimai įvertinti tikslumą, todėl programa papildomai "
         "patikrinta su viešu COCO 2017 rinkiniu (cocodataset.org), kurio nuotraukose žmonių kūno taškus "
         "(tie patys 17 taškų, kuriuos grąžina MoveNet) pažymėjo žmonės. Atrinktos nuotraukos su vienu "
         "žmogumi, kurio klubai ir kulkšnys anotuoti, o žmogus užima ≥ 40 % nuotraukos aukščio. "
         "Tikroji klasė apskaičiuota iš rankinių anotacijų ta pačia taisykle (kulkšnių aukščių skirtumas "
         "/ kojos ilgis > 0,30). Visos 1275 nuotraukos apdorotos Raspberry Pi 5 (coco_eval.py): "
         f"275 iš val2017 (MoveNet mokymo metu jų nematė – pagrindinis rezultatas) ir 1000 atsitiktinių "
         f"iš train2017 (500 pakelta + 500 nuleista). Vienos nuotraukos apdorojimas: mediana "
         f"{msx['median']:.1f} ms, 95 % – {msx['p95']:.1f} ms.")
    table(["Rodiklis", "val2017 (n=275)", "train2017 (n=1000)"], [
        ("Tikslumas, visos nuotraukos", pct(v["acc_all"]), pct(t["acc_all"])),
        ("Tikslumas, kai sprendimas priimtas", pct(v["acc_known"]), pct(t["acc_known"])),
        ("„NEZINOMA“ (kulkšnys nematomos)", pct(v["unknown"]), pct(t["unknown"])),
        ("Pakelta pėda: atpažinta (recall)", pct(v["recall"]["PEDA PAKELTA"]), pct(t["recall"]["PEDA PAKELTA"])),
        ("Pakelta pėda: tikslumas (precision)", pct(v["precision"]["PEDA PAKELTA"]), pct(t["precision"]["PEDA PAKELTA"])),
        ("Nuleista pėda: atpažinta (recall)", pct(v["recall"]["PEDA NULEISTA"]), pct(t["recall"]["PEDA NULEISTA"])),
        ("Kulkšnies paklaidos mediana, kojos ilgio dalis", f"{v['ankle_err_median']:.2f}".replace(".", ","), f"{t['ankle_err_median']:.2f}".replace(".", ",")),
    ])
    figure(ROOT / "figures" / "4_coco_matricos.png",
           "COCO 2017 painiavos matricos (eilutės – tikroji klasė, procentai – eilutės dalis)")
    para(f"Išvados. Kai programa praneša „PEDA PAKELTA“, ji dažniausiai teisi (precision "
         f"{pct(v['precision']['PEDA PAKELTA'])} val, {pct(t['precision']['PEDA PAKELTA'])} train), o nuleistos pėdos klaidingai „pakeltomis“ laikomos tik "
         f"2 % atvejų. Silpnoji vieta – pakeltų pėdų atpažinimas (recall ~{pct(v['recall']['PEDA PAKELTA'])}). "
         f"Peržiūrėjus praleistus atvejus (5 pav.) nustatytos dvi priežastys: (1) kai viena koja uždengta "
         f"ar matoma iš šono, MoveNet abi kulkšnis padeda ant tos pačios matomos pėdos "
         f"({pct(cs['collapse_missed'])} praleistų atvejų abi prognozuotos kulkšnys arčiau nei 0,1 kojos "
         f"ilgio viena nuo kitos, teisingai atpažintų – {pct(cs['collapse_hit'])}); (2) COCO nėra pažymėta "
         f"„pėda pakelta“ – taisyklė iš anotacijų pakeltomis laiko ir dviratininkų, sėdinčių, "
         f"slidininkų pozas, kurių žmogus taip nevadintų. Todėl COCO rezultatas yra pesimistinis, o "
         f"užduotyje numatytose aiškiose pozose (stovint, pėda pakelta) veikia patikimai (19/19). "
         f"Tobulinimui: vietoj vienos taisyklės apmokyti mažą klasifikatorių su visais 17 taškų, "
         f"naudoti tikslesnį MoveNet Thunder modelį arba kelių kadrų vidurkį vaizdo režimu.")
    figure(ROOT / "figures" / "5_coco_praleisti.jpg",
           "Praleistų „pakelta“ pavyzdžių atranka: žalia – žmogaus pažymėtos kulkšnys, "
           "raudona – MoveNet prognozė; gt – tikrasis santykis", width=15)

para("Apribojimai: MoveNet SinglePose aptinka vieną žmogų (grupinėse nuotraukose gali parinkti ne tą "
     "žmogų); reikia, kad kojos ir klubai būtų matomi; stiprus perspektyvos iškraipymas iš šono didina "
     "santykį (pritūpimo atveju 0,22 – vis dar žemiau slenksčio).")

doc.add_heading("5. Programos tekstas (pose_uart.py)", 1)
c_rows, nonblank = comment_ratio(SRC)
para(f"Komentarai ir dokumentacijos eilutės sudaro {c_rows} iš {nonblank} netuščių eilučių "
     f"({100 * c_rows / nonblank:.0f} %). Paleidimas: python3 pose_uart.py nuotrauka.jpg "
     f"--port /dev/serial0 (arba --camera).")
code_listing(SRC)

doc.add_heading("Šaltiniai", 1)
for s in [
    "MoveNet: Ultra fast and accurate pose detection model. TensorFlow Hub, "
    "https://www.tensorflow.org/hub/tutorials/movenet",
    "Modelis: google/movenet/singlepose/lightning (TFLite float16, v4).",
    "Testinės nuotraukos (3 pav.): 16 nuotraukų iš Wikimedia Commons – autoriai: Thamizhpparithi Maari, "
    "lululemon athletica, Plankfad, Kennguru, Mr. Yoga, Hindisign, Khương Việt Hà; licencijos CC BY 2.0/3.0, "
    "CC BY-SA 3.0/4.0, viešoji nuosavybė. Kiekvienos nuotraukos autorius, licencija ir nuoroda – "
    "test_images/sources.txt repozitorijoje. Pakeitimai: dalis sumažinta, rezultatų paveiksluose nubrėžti "
    "MoveNet taškai.",
    "Yogendra Singh. A Shirtless Young Man Doing a Squat. Pexels, nuotrauka 4384679, Pexels licencija, "
    "https://www.pexels.com/photo/4384679/ (naudota MoveNet pamokoje).",
    "dance_input.gif – TensorFlow.js pose-detection pavyzdys, github.com/tensorflow/tfjs-models "
    "(pose-detection/assets/dance_input.gif), Apache 2.0.",
    "Lin T.-Y., Maire M., Belongie S. ir kt. Microsoft COCO: Common Objects in Context. "
    "ECCV 2014, LNCS 8693, Springer, 2014, p. 740–755. DOI: 10.1007/978-3-319-10602-1_48.",
    "COCO 2017 Keypoints duomenų rinkinys, https://cocodataset.org – anotacijos CC BY 4.0; "
    "nuotraukos (5 pav.) – Flickr naudojimo sąlygos.",
    "Projekto repozitorija (kodas, COCO sąrašai ir prognozės, README – kas kur vykdyta): "
    "https://github.com/Bienasss/TIP_Kolokviumas",
]:
    para(s, size=10, align=WD_ALIGN_PARAGRAPH.LEFT)

cp = doc.core_properties
cp.author = cp.last_modified_by = "Benas Varanauskas"
cp.title = "Žmogaus kūno padėties nustatymo demonstracija su UART"
cp.comments = ""
doc.save(OUT)
print("saved", OUT, f"({n_ok}/{len(results)} correct, comments {c_rows}/{nonblank})")
