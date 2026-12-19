"""Draw hardware/wiring_retrofit.svg and hardware/wiring_sign.svg from the pins in firmware/.

Run: python hardware/wiring_svg.py. Pins are typed in by hand from firmware/*/src/main.cpp; keep them in step.
"""
import sys
from html import escape
from pathlib import Path

OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent
C = {"pwr": "#D70015", "gnd": "#1D1D1F", "sig": "#0071E3", "i2c": "#248A3D", "spi": "#8E44AD", "v12": "#C25E00"}
PITCH = 34


class Svg:
    def __init__(self, w, h, title, sub):
        self.w, self.h, self.el = w, h, []
        self.el.append(f'<rect width="{w}" height="{h}" fill="#FFFFFF"/>')
        self.text(40, 52, title, 26, 700)
        self.text(40, 80, sub, 14, 400, "#6E6E73")
        bw = 300
        self.el.append(f'<rect x="{w-40-bw}" y="30" width="{bw}" height="34" rx="17" fill="#FFF4E5"/>')
        self.text(w - 40 - bw / 2, 52, "DESIGN, NOT YET BUILT", 14, 700, "#B25000", "middle")

    def text(self, x, y, s, size=13, weight=400, fill="#1D1D1F", anchor="start", mono=False):
        fam = "'SF Mono', Menlo, Consolas, monospace" if mono else "Inter, -apple-system, 'Helvetica Neue', Arial, sans-serif"
        self.el.append(f'<text x="{x}" y="{y}" font-family="{fam}" font-size="{size}" font-weight="{weight}" '
                       f'fill="{fill}" text-anchor="{anchor}">{escape(s)}</text>')

    def box(self, x, y, w, h, title, note="", dashed=False, fill="#F5F5F7"):
        dash = ' stroke-dasharray="6 5"' if dashed else ""
        self.el.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="14" fill="{fill}" stroke="#AEAEB2" stroke-width="1.2"{dash}/>')
        self.text(x + 16, y + 26, title, 15, 700)
        if note:
            for i, line in enumerate(note.split("\n")):
                self.text(x + 16, y + 45 + 16 * i, line, 12, 400, "#6E6E73")

    def pin(self, x, y, label, side):  # side: which edge of its box the pin sits on
        self.el.append(f'<circle cx="{x}" cy="{y}" r="4.5" fill="#FFFFFF" stroke="#1D1D1F" stroke-width="1.5"/>')
        dx, anchor = (10, "start") if side == "left" else (-10, "end")
        self.text(x + dx, y + 4.5, label, 12.5, 600, "#1D1D1F", anchor, mono=True)

    def wire(self, pts, kind, dashed=False):
        d = "M " + " L ".join(f"{x} {y}" for x, y in pts)
        dash = ' stroke-dasharray="7 5"' if dashed else ""
        self.el.append(f'<path d="{d}" fill="none" stroke="{C[kind]}" stroke-width="2.4" stroke-linejoin="round"{dash}/>')

    def dot(self, x, y, kind):
        self.el.append(f'<circle cx="{x}" cy="{y}" r="4" fill="{C[kind]}"/>')

    def ground(self, x, y):
        self.el.append(f'<path d="M {x-10} {y} H {x+10} M {x-6} {y+5} H {x+6} M {x-2} {y+10} H {x+2}" stroke="#1D1D1F" stroke-width="2"/>')

    def legend(self, x, y, notes):
        items = [("pwr", "3.3 V / 5 V"), ("v12", "12 V"), ("gnd", "Ground"), ("sig", "Signal / UART / GPIO"),
                 ("i2c", "I2C"), ("spi", "SPI")]
        for i, (k, label) in enumerate(items):
            xx = x + i * 190
            self.el.append(f'<line x1="{xx}" y1="{y}" x2="{xx+26}" y2="{y}" stroke="{C[k]}" stroke-width="3"/>')
            self.text(xx + 34, y + 4.5, label, 12.5, 500, "#6E6E73")
        for i, n in enumerate(notes):
            self.text(x, y + 30 + 18 * i, n, 12.5, 400, "#6E6E73")

    def save(self, path, desc):
        body = "\n".join(self.el)
        path.write_text(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {self.w} {self.h}" width="{self.w}" '
                        f'height="{self.h}" role="img"><title>{escape(desc)}</title>\n{body}\n</svg>\n', encoding="utf-8")


def esp32(s, x, y, w, left, right, title="ESP32 DevKit (38-pin)"):
    """Pins grouped by function (not board order). Returns {key: (x, y)}."""
    n = max(len(left), len(right))
    h = 70 + n * PITCH
    s.el.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="16" fill="#1D1D1F"/>')
    s.text(x + w / 2, y + 30, title, 15, 700, "#FFFFFF", "middle")
    s.text(x + w / 2, y + 48, "pins grouped by function, not board order", 11, 400, "#AEAEB2", "middle")
    pos = {}
    for i, (key, label) in enumerate(left):
        py = y + 78 + i * PITCH
        s.el.append(f'<circle cx="{x}" cy="{py}" r="4.5" fill="#FFFFFF"/>')
        s.text(x + 12, py + 4.5, label, 12.5, 600, "#FFFFFF", "start", mono=True)
        pos[key] = (x, py)
    for i, (key, label) in enumerate(right):
        py = y + 78 + i * PITCH
        s.el.append(f'<circle cx="{x+w}" cy="{py}" r="4.5" fill="#FFFFFF"/>')
        s.text(x + w - 12, py + 4.5, label, 12.5, 600, "#FFFFFF", "end", mono=True)
        pos[key] = (x + w, py)
    return pos, h


def route(s, a, b, kind, mx, dashed=False):
    s.wire([a, (mx, a[1]), (mx, b[1]), b], kind, dashed)


def retrofit():
    s = Svg(1180, 760, "VehiLink retrofit box: wiring", "firmware/retrofit/src/main.cpp · one box per vehicle · ESP-NOW, 2.4 GHz channel 1")
    e, eh = esp32(s, 470, 130, 240,
                  [("3v3", "3V3"), ("gndL", "GND"), ("21", "GPIO21 SDA"), ("22", "GPIO22 SCL"), ("16", "GPIO16 RX2")],
                  [("vin", "5V (VIN)"), ("gndR", "GND"), ("25", "GPIO25"), ("0", "GPIO0 BOOT")])
    # OLED, left top
    s.box(60, 130, 250, 190, "0.96\" SSD1306 OLED", "I2C, address 0x3C\n128 x 64")
    oled = {k: (310, 200 + i * 28) for i, k in enumerate(["VCC", "GND", "SDA", "SCL"])}
    for k, p in oled.items():
        s.pin(*p, k, "right")
    route(s, oled["VCC"], e["3v3"], "pwr", 360)
    route(s, oled["GND"], e["gndL"], "gnd", 380)
    route(s, oled["SDA"], e["21"], "i2c", 400)
    route(s, oled["SCL"], e["22"], "i2c", 420)
    # GNSS, left bottom, optional
    s.box(60, 360, 250, 120, "NEO-6M GNSS (optional)", "Not used by the firmware yet\nBench test uses the button", dashed=True)
    gps_tx = (310, 440)
    s.pin(*gps_tx, "TX", "right")
    route(s, gps_tx, e["16"], "sig", 440, dashed=True)
    # Power, right top
    s.box(870, 120, 270, 110, "Car 12 V socket", "Fused 12 V to 5 V adapter (USB)\nNot priced yet", fill="#FFF8EC")
    p5, pg = (870, 200), (870, 216)
    s.pin(*p5, "5V", "left")
    s.pin(*pg, "GND", "left")
    route(s, p5, e["vin"], "pwr", 790)
    route(s, pg, e["gndR"], "gnd", 770)
    # Buzzer, right middle
    s.box(870, 260, 270, 140, "Active buzzer module", "3.3 to 5 V, own transistor\nSounds on Highest and High")
    bz = {k: (870, 330 + i * 22) for i, k in enumerate(["VCC", "GND", "IN"])}
    for k, p in bz.items():
        s.pin(*p, k, "left")
    route(s, bz["VCC"], e["vin"], "pwr", 830)
    s.dot(830, e["vin"][1], "pwr")
    route(s, bz["GND"], e["gndR"], "gnd", 810)
    s.dot(810, e["gndR"][1], "gnd")
    route(s, bz["IN"], e["25"], "sig", 750)
    # Button, right bottom
    s.box(870, 420, 270, 110, "Push button", "\"Hazard ahead\". Internal pull-up;\nthe on-board BOOT button also works")
    b1, b2 = (870, 490), (870, 512)
    s.pin(*b1, "A", "left")
    s.pin(*b2, "B", "left")
    route(s, b1, e["0"], "sig", 730)
    s.wire([b2, (850, b2[1]), (850, 560)], "gnd")
    s.ground(850, 560)
    s.text(862, 572, "GND (common)", 12, 600, "#1D1D1F")
    s.legend(60, 640, [
        "Pins from the firmware: PIN_BUTTON = 0, PIN_BUZZER = 25, OLED on the default I2C pins (21, 22), address 0x3C.",
        "Compiles with PlatformIO for the ESP32 DevKit; untested on boards. No build photos: nothing has been built.",
        "Parts and prices: hardware/README.md. 5 V and 3.3 V only inside the box; 12 V stays in the fused car adapter."])
    s.save(OUT / "wiring_retrofit.svg", "VehiLink retrofit box wiring diagram, design not yet built")


def sign():
    s = Svg(1240, 980, "VehiLink radar sign unit: wiring", "firmware/sign/src/main.cpp · one per site · the recheck unit is the same box without the panel and display")
    e, eh = esp32(s, 500, 130, 240,
                  [("vinL", "5V (VIN)"), ("3v3L", "3V3"), ("gndL", "GND"), ("16", "GPIO16 RX2"), ("17", "GPIO17 TX2"),
                   ("13", "GPIO13"), ("14", "GPIO14")],
                  [("3v3R", "3V3"), ("gndR", "GND"), ("5", "GPIO5 NSS"), ("18", "GPIO18 SCK"), ("23", "GPIO23 MOSI"),
                   ("19", "GPIO19 MISO"), ("33", "GPIO33 DIO1"), ("32", "GPIO32 RESET"), ("27", "GPIO27 BUSY"),
                   ("26", "GPIO26")])
    # Radar, left top
    s.box(50, 130, 260, 170, "HLK-LD2451 radar", "24 GHz, UART 115200\nFirmware reads a stand-in text\nformat; binary parser not written")
    rd = {k: (310, 220 + i * 22) for i, k in enumerate(["5V", "GND", "TX", "RX"])}
    for k, p in rd.items():
        s.pin(*p, k, "right")
    route(s, rd["5V"], e["vinL"], "pwr", 360)
    route(s, rd["GND"], e["gndL"], "gnd", 380)
    route(s, rd["TX"], e["16"], "sig", 400)
    route(s, rd["RX"], e["17"], "sig", 420)
    # TM1637, left middle
    s.box(50, 330, 260, 150, "TM1637 4-digit display", "Shows the driver's speed")
    tm = {k: (310, 390 + i * 22) for i, k in enumerate(["VCC", "GND", "CLK", "DIO"])}
    for k, p in tm.items():
        s.pin(*p, k, "right")
    route(s, tm["VCC"], e["3v3L"], "pwr", 440)
    route(s, tm["GND"], e["gndL"], "gnd", 460)
    s.dot(460, e["gndL"][1], "gnd")
    route(s, tm["CLK"], e["13"], "sig", 470)
    route(s, tm["DIO"], e["14"], "sig", 485)
    # SX1262, right top
    s.box(930, 130, 270, 370, "Core1262-HF (SX1262 LoRa)", "866 MHz, SF7, 125 kHz, 14 dBm\nVSPI bus · RadioLib")
    names = ["VCC", "GND", "NSS", "SCK", "MOSI", "MISO", "DIO1", "RESET", "BUSY"]
    keys = ["3v3R", "gndR", "5", "18", "23", "19", "33", "32", "27"]
    for i, (n, k) in enumerate(zip(names, keys)):
        p = (930, e[k][1])
        s.pin(*p, n, "left")
        kind = "pwr" if n == "VCC" else "gnd" if n == "GND" else "spi" if n in ("NSS", "SCK", "MOSI", "MISO") else "sig"
        s.wire([e[k], p], kind)
    # Panel driver, right bottom
    s.box(930, 530, 270, 190, "\"SLOW DOWN\" LED panel", "12 V panel, switched on the low side\nby a logic-level N-MOSFET\n(gate resistor and pull-down:\nstandard practice, not specified)")
    gate = (930, 650)
    s.pin(*gate, "MOSFET gate", "left")
    s.wire([e["26"], (800, e["26"][1]), (800, gate[1]), gate], "sig")
    s.text(1185, 685, "Panel +  ← 12 V rail", 12, 600, "#C25E00", "end")
    s.text(1185, 703, "Panel −  → MOSFET drain; source → GND", 12, 600, "#1D1D1F", "end")
    # Power chain, bottom
    y = 790
    s.box(50, y, 200, 76, "20 W 12 V solar panel", "revised 19 Dec")
    s.box(300, y, 200, 76, "Charge controller", "not priced yet")
    s.box(550, y, 200, 76, "12 V battery, 10 Ah+", "lead-acid, size TBD")
    s.box(800, y, 200, 76, "12 V to 5 V buck", "not priced yet")
    for x1, x2 in [(250, 300), (500, 550), (750, 800)]:
        s.wire([(x1, y + 38), (x2, y + 38)], "v12")
    s.wire([(650, y), (650, 760), (1215, 760), (1215, 720)], "v12")
    s.text(1000, 754, "12 V rail to the panel", 12, 600, "#C25E00")
    s.wire([(900, y), (900, 745), (330, 745), (330, e["vinL"][1]), (e["vinL"][0], e["vinL"][1])], "pwr")
    s.dot(330, e["vinL"][1], "pwr")
    s.text(340, 739, "5 V to ESP32 VIN and radar", 12, 600, "#D70015")
    s.legend(50, 905, [
        "Pins from the firmware: radar UART2 on 16/17, TM1637 on 13/14, SX1262 new Module(5, 33, 32, 27) on VSPI, panel MOSFET on 26.",
        "Compile-only: no parts in hand, untested on boards, no build photos. Grounds are common. Power: final sizes after a 24-hour load measurement."])
    s.save(OUT / "wiring_sign.svg", "VehiLink radar sign unit wiring diagram, design not yet built")


if __name__ == "__main__":
    retrofit()
    sign()
