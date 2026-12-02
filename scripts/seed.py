"""Seed LabTrack with ~2 years of realistic, reproducible sample data.

    python scripts/seed.py            refuse if data already exists
    python scripts/seed.py --force    wipe all rows (MySQL + MongoDB) and reseed

Events are replayed in chronological order through the real triggers, so
statuses and the audit trail come out exactly as the live app would make them.
All names, e-mails and phone numbers are fictitious (.test domains).
"""
from __future__ import annotations

import argparse
import os
import random
import sys
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path

import bcrypt
import pymysql
from dotenv import load_dotenv
from pymongo import MongoClient
from pymongo.errors import PyMongoError

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
load_dotenv(os.getenv("LABTRACK_ENV_FILE") or ROOT / ".env", override=True)   # LABTRACK_ENV_FILE=.env.deploy targets the cloud DBs

from app import nlp  # noqa: E402
from setup_db import app_url  # noqa: E402

RNG = random.Random(2026)
TODAY = date.today()
START = TODAY - timedelta(days=730)
DEMO_PASSWORD = "LabTrack@2026"
DOMAIN = "labtrack.test"

FIRST = ["Aarav", "Diya", "Rohan", "Ananya", "Karthik", "Meera", "Vikram", "Sneha", "Arjun", "Kavya", "Rahul",
         "Pooja", "Nikhil", "Shreya", "Siddharth", "Divya", "Aditya", "Nandini", "Varun", "Ishita", "Manoj",
         "Lakshmi", "Pranav", "Harini", "Suresh", "Bhavana", "Gautam", "Rekha", "Tejas", "Swati", "Kiran",
         "Anjali", "Deepak", "Sahana", "Naveen", "Priya", "Abhishek", "Chaitra", "Ramesh", "Vidya", "Akash",
         "Sowmya", "Yash", "Keerthi", "Mohan", "Neha", "Hemant", "Ritu"]
LAST = ["Rao", "Sharma", "Iyer", "Kulkarni", "Reddy", "Nair", "Patil", "Hegde", "Menon", "Joshi", "Gowda",
        "Shetty", "Bhat", "Desai", "Pillai", "Naik", "Kamath", "Verma", "Prasad", "Murthy", "Krishnan", "Acharya"]

LABS = [  # name, department, building, room
    ("Computer Networks Lab", "Information Science", "ISE Block", "301"),
    ("Database Systems Lab", "Information Science", "ISE Block", "302"),
    ("Programming Lab", "Computer Science", "CSE Block", "105"),
    ("Digital Electronics Lab", "Electronics & Communication", "ECE Block", "210"),
    ("Analog & Communication Lab", "Electronics & Communication", "ECE Block", "211"),
    ("Microcontroller & Embedded Lab", "Electrical & Electronics", "EEE Block", "118"),
    ("Power Electronics Lab", "Electrical & Electronics", "EEE Block", "120"),
    ("Metrology & Measurements Lab", "Mechanical", "Mechanical Block", "014"),
]

# category -> list of (equipment name, manufacturer, model)
MODELS = {
    "Desktop Computer": [("Desktop PC", "Dell", "OptiPlex 7010"), ("Desktop PC", "HP", "ProDesk 400 G9"),
                         ("Desktop PC", "Lenovo", "ThinkCentre M70q")],
    "Oscilloscope": [("Digital Storage Oscilloscope", "Tektronix", "TBS1102C"),
                     ("Digital Storage Oscilloscope", "Keysight", "DSOX1202G"),
                     ("Digital Storage Oscilloscope", "Rigol", "DS1054Z")],
    "Function Generator": [("Arbitrary Function Generator", "Rigol", "DG1022Z"),
                           ("Function Generator", "Scientific", "SM5078")],
    "DC Power Supply": [("Dual DC Power Supply", "Aplab", "LD3205"), ("Triple Output Power Supply", "Keithley", "2231A-30-3")],
    "Digital Multimeter": [("Digital Multimeter", "Fluke", "87V"), ("Handheld Multimeter", "Keysight", "U1242C")],
    "Network Switch": [("24-port Managed Switch", "Cisco", "C2960X-24TS"), ("24-port Gigabit Switch", "TP-Link", "TL-SG1024")],
    "Router": [("Integrated Services Router", "Cisco", "ISR4331")],
    "Projector": [("LCD Projector", "Epson", "EB-X51")],
    "UPS": [("Online UPS 1.5 kVA", "APC", "SMT1500I")],
    "Printer": [("Laser Printer", "HP", "LaserJet M404dn")],
    "Microcontroller Kit": [("8051 Trainer Kit", "ESA", "MCB51"), ("MSP430 LaunchPad Kit", "Texas Instruments", "MSP-EXP430G2")],
    "Spectrum Analyzer": [("Spectrum Analyzer", "Rigol", "DSA815")],
    "Power Analyzer": [("Power Quality Analyzer", "Fluke", "435-II")],
    "Metrology Instrument": [("Profile Projector", "Mitutoyo", "PJ-A3000"), ("Surface Roughness Tester", "Mitutoyo", "SJ-210"),
                             ("Height Gauge", "Mitutoyo", "570-302")],
}

LAB_INVENTORY = {
    0: {"Desktop Computer": 14, "Network Switch": 3, "Router": 2, "Projector": 1, "UPS": 1, "Printer": 1},
    1: {"Desktop Computer": 16, "Network Switch": 1, "Projector": 1, "UPS": 1, "Printer": 1},
    2: {"Desktop Computer": 18, "Network Switch": 1, "Projector": 1, "UPS": 1},
    3: {"Oscilloscope": 6, "Function Generator": 4, "DC Power Supply": 6, "Digital Multimeter": 4, "Projector": 1},
    4: {"Oscilloscope": 6, "Function Generator": 4, "Spectrum Analyzer": 2, "DC Power Supply": 5, "Projector": 1},
    5: {"Microcontroller Kit": 10, "Desktop Computer": 6, "DC Power Supply": 4, "Oscilloscope": 2},
    6: {"Power Analyzer": 4, "DC Power Supply": 5, "Oscilloscope": 4, "Digital Multimeter": 4, "UPS": 1},
    7: {"Metrology Instrument": 7, "Desktop Computer": 1},
}

RATE = {  # expected failures per unit per year
    "Desktop Computer": 1.1, "Oscilloscope": 0.5, "Function Generator": 0.4, "DC Power Supply": 0.7,
    "Digital Multimeter": 0.5, "Network Switch": 0.6, "Router": 0.35, "Projector": 1.0, "UPS": 0.8,
    "Printer": 1.6, "Microcontroller Kit": 1.3, "Spectrum Analyzer": 0.3, "Power Analyzer": 0.4,
    "Metrology Instrument": 0.45,
}

# category -> (failure_type, severity weights low/med/high/critical, description variants, candidate part numbers)
TEMPLATES = {
    "Desktop Computer": [
        ("power_supply", (1, 3, 4, 2), ["System does not turn on, no power LED at all. SMPS seems dead.",
                                        "PC restarts randomly and sometimes won't start; power supply fan is noisy.",
                                        "No power after a voltage fluctuation in the lab, power cord is fine."], ["LT-PSU-450", "LT-PWR-CORD"]),
        ("display", (2, 5, 2, 0), ["Monitor flickering and goes to black screen intermittently during sessions.",
                                   "No display on monitor though CPU is running; tried another VGA cable.",
                                   "Lines on screen and discoloured display on the monitor."], ["LT-HDMI-CBL", "LT-MON-24"]),
        ("software", (3, 5, 2, 0), ["Windows crashes with blue screen while compiling programs, system restarts.",
                                    "System very slow and hangs at boot; hard disk making clicking noise.",
                                    "Operating system not booting, stuck in boot loop after update.",
                                    "Required drivers missing and software license error on login."], ["LT-SSD-256", "LT-HDD-1T", "LT-RAM-8G"]),
        ("overheating", (1, 4, 3, 1), ["CPU fan making grinding noise and system overheating, shuts down after 20 minutes.",
                                       "Cabinet very hot to touch and PC freezes; fan not spinning."], ["LT-FAN-CPU", "LT-THERM-PST"]),
        ("mechanical", (5, 3, 0, 0), ["Keyboard keys stuck and several keys not working.",
                                      "Mouse not responding, scroll wheel broken."], ["LT-KBD-USB", "LT-MSE-USB"]),
        ("network", (2, 4, 2, 0), ["Ethernet port not detected, no network connectivity even after changing the patch cable.",
                                   "Network card disconnects every few minutes, packet loss to the lab server."], ["LT-NIC-1G", "LT-CAT6-PC"]),
    ],
    "Oscilloscope": [
        ("calibration", (1, 4, 3, 0), ["Readings drifting on channel 2, inaccurate amplitude compared with reference signal.",
                                       "Zero error and offset on CH1 even after auto calibration."], ["LT-OSC-PRB"]),
        ("mechanical", (3, 3, 1, 0), ["Vertical scale knob loose and not responding to rotation.",
                                      "Trigger level knob stuck, rotary encoder damaged."], ["LT-ENC-ROT"]),
        ("display", (1, 4, 3, 0), ["Display shows distorted trace with lines on screen.",
                                   "LCD backlight flickering, screen blank after warm up."], ["LT-LCD-MOD"]),
        ("electrical", (1, 3, 3, 1), ["Probe connector damaged, intermittent signal on CH1.",
                                      "BNC input loose, signal noisy and fluctuating."], ["LT-OSC-PRB", "LT-BNC-CBL"]),
        ("power_supply", (0, 2, 4, 2), ["Unit does not power on; fuse blown.",
                                        "Scope dead after a spark from the mains socket, burning smell."], ["LT-FUSE-2A", "LT-CAP-KIT"]),
    ],
    "Function Generator": [
        ("electrical", (1, 4, 2, 0), ["Output signal distorted at higher frequencies, amplitude unstable.",
                                      "No output on channel 1, output relay clicking."], ["LT-RLY-12V", "LT-BNC-CBL"]),
        ("mechanical", (3, 3, 0, 0), ["Frequency knob loose and buttons not responding."], ["LT-ENC-ROT"]),
        ("power_supply", (0, 2, 4, 1), ["Does not turn on, fuse blown after power surge."], ["LT-FUSE-2A"]),
    ],
    "DC Power Supply": [
        ("electrical", (1, 3, 4, 1), ["Output voltage fluctuating and current limit not working.",
                                      "Short circuit protection tripping even with no load connected."], ["LT-CAP-KIT", "LT-RLY-12V"]),
        ("power_supply", (0, 3, 4, 2), ["Power supply dead, no output and fan not running.",
                                        "Fuse blown repeatedly, smoke from the transformer area."], ["LT-FUSE-2A", "LT-XFMR-15"]),
        ("calibration", (2, 4, 1, 0), ["Display reading shows 12.4 V but measured output is 11.2 V, wrong reading."], ["LT-POT-10K"]),
        ("mechanical", (3, 2, 0, 0), ["Output terminal broken and voltage knob loose."], ["LT-TERM-BNP"]),
    ],
    "Digital Multimeter": [
        ("calibration", (2, 4, 1, 0), ["Inaccurate readings on the resistance range, drift of several ohms."], ["LT-DMM-LEADS"]),
        ("electrical", (2, 4, 1, 0), ["Current range not working, 10A fuse blown."], ["LT-DMM-FUSE"]),
        ("physical_damage", (3, 3, 0, 0), ["Meter dropped, casing cracked and rotary switch loose."], ["LT-DMM-LEADS"]),
    ],
    "Network Switch": [
        ("network", (0, 3, 4, 2), ["Several ports link down, lab PCs have no network connectivity.",
                                   "Switch dropping packets and ports flapping intermittently."], ["LT-SFP-1G", "LT-CAT6-PC"]),
        ("power_supply", (0, 1, 4, 3), ["Switch not powering on after power cut, power adapter dead."], ["LT-SW-ADPT"]),
        ("overheating", (0, 3, 3, 1), ["Switch fan noisy and unit overheating, reboots on its own."], ["LT-FAN-CPU"]),
    ],
    "Router": [
        ("network", (0, 2, 4, 3), ["Router WAN link down, no internet in the lab.",
                                   "Routing table lost after reboot, cannot connect to the campus network."], ["LT-SFP-1G"]),
        ("software", (1, 3, 3, 1), ["Router firmware corrupted, boot loop with error code on console."], []),
    ],
    "Projector": [
        ("display", (1, 4, 3, 0), ["Projector lamp very dim, image flickering and discoloured.",
                                   "No image on screen, lamp indicator blinking red."], ["LT-PRJ-LAMP"]),
        ("overheating", (1, 3, 3, 0), ["Projector overheating and shutting down, air filter clogged."], ["LT-PRJ-FLTR"]),
        ("electrical", (1, 3, 2, 0), ["HDMI input not detected, VGA works intermittently."], ["LT-HDMI-CBL"]),
    ],
    "UPS": [
        ("power_supply", (0, 2, 4, 3), ["UPS battery backup only 2 minutes, beeping continuously.",
                                        "UPS not switching to battery during power cut, lab PCs shut down."], ["LT-UPS-BAT"]),
        ("electrical", (0, 2, 4, 2), ["Burning smell from UPS and output tripping."], ["LT-CAP-KIT", "LT-RLY-12V"]),
    ],
    "Printer": [
        ("mechanical", (3, 5, 1, 0), ["Paper jam every few pages, pickup roller worn out.",
                                      "Printer making grinding noise, paper stuck inside."], ["LT-PRN-ROLL"]),
        ("other", (4, 3, 0, 0), ["Print quality poor, faded output and streaks on the page."], ["LT-PRN-TONER"]),
        ("electrical", (1, 3, 2, 0), ["Fuser error code shown, printer not printing."], ["LT-PRN-FUSR"]),
    ],
    "Microcontroller Kit": [
        ("electrical", (2, 5, 1, 0), ["8051 kit not responding, microcontroller IC seems damaged after short circuit.",
                                      "LCD on kit shows garbled characters, display not working properly."], ["LT-MCU-8051", "LT-LCD-1602"]),
        ("power_supply", (1, 4, 2, 0), ["Kit does not power on, power adapter not working."], ["LT-KIT-ADPT"]),
        ("software", (2, 4, 1, 0), ["Program not downloading to the board, device not detected over USB."], ["LT-USB-CBL"]),
        ("physical_damage", (3, 3, 0, 0), ["Connector pins bent and header broken on the trainer kit."], ["LT-HDR-PINS"]),
    ],
    "Spectrum Analyzer": [
        ("calibration", (0, 3, 3, 0), ["Amplitude reading offset by 3 dB, calibration drift."], []),
        ("electrical", (0, 2, 3, 1), ["RF input damaged, no signal displayed."], ["LT-BNC-CBL"]),
    ],
    "Power Analyzer": [
        ("calibration", (1, 4, 2, 0), ["Current clamp readings inaccurate and fluctuating."], ["LT-CLAMP-PRB"]),
        ("power_supply", (0, 3, 3, 0), ["Battery not charging, analyzer shuts down on its own."], ["LT-PA-BAT"]),
    ],
    "Metrology Instrument": [
        ("calibration", (1, 4, 2, 0), ["Measurement drift and zero error on the instrument, readings unstable.",
                                       "Stylus readings inaccurate after the probe was knocked."], ["LT-STYLUS"]),
        ("mechanical", (2, 4, 1, 0), ["Stage not moving smoothly, slide stuck and gear grinding.",
                                      "Lamp holder broken and focus knob loose."], ["LT-PRJ-LAMP"]),
    ],
}

PARTS = [  # number, name, unit cost (INR)
    ("LT-PSU-450", "450W SMPS power supply", 2450), ("LT-PWR-CORD", "Mains power cord 1.5 m", 180),
    ("LT-HDMI-CBL", "HDMI/VGA display cable", 320), ("LT-MON-24", "24-inch LED monitor (replacement)", 8900),
    ("LT-SSD-256", "256 GB SATA SSD", 2100), ("LT-HDD-1T", "1 TB SATA hard disk", 3600),
    ("LT-RAM-8G", "8 GB DDR4 RAM module", 1850), ("LT-FAN-CPU", "CPU / chassis cooling fan", 450),
    ("LT-THERM-PST", "Thermal paste 4 g", 220), ("LT-KBD-USB", "USB keyboard", 550), ("LT-MSE-USB", "USB optical mouse", 300),
    ("LT-NIC-1G", "Gigabit PCIe network card", 900), ("LT-CAT6-PC", "Cat6 patch cable 2 m", 120),
    ("LT-OSC-PRB", "100 MHz oscilloscope probe", 1600), ("LT-ENC-ROT", "Rotary encoder with knob", 380),
    ("LT-LCD-MOD", "Instrument LCD display module", 6200), ("LT-BNC-CBL", "BNC to BNC cable", 260),
    ("LT-FUSE-2A", "Glass fuse 2A (pack of 10)", 90), ("LT-CAP-KIT", "Electrolytic capacitor kit", 650),
    ("LT-RLY-12V", "12V relay", 140), ("LT-XFMR-15", "Step-down transformer 15V", 1450),
    ("LT-POT-10K", "Precision trim potentiometer", 110), ("LT-TERM-BNP", "Binding post terminal set", 240),
    ("LT-DMM-LEADS", "Silicone test leads", 650), ("LT-DMM-FUSE", "DMM 10A ceramic fuse", 420),
    ("LT-SFP-1G", "1G SFP transceiver module", 2900), ("LT-SW-ADPT", "Switch power adapter", 1100),
    ("LT-PRJ-LAMP", "Projector lamp", 7400), ("LT-PRJ-FLTR", "Projector air filter", 650),
    ("LT-UPS-BAT", "12V 9Ah SMF UPS battery", 1950), ("LT-PRN-ROLL", "Printer pickup roller", 850),
    ("LT-PRN-TONER", "Toner cartridge", 4200), ("LT-PRN-FUSR", "Printer fuser unit", 5600),
    ("LT-MCU-8051", "AT89S52 microcontroller IC", 120), ("LT-LCD-1602", "16x2 character LCD", 210),
    ("LT-KIT-ADPT", "Trainer kit power adapter", 480), ("LT-USB-CBL", "USB programming cable", 160),
    ("LT-HDR-PINS", "Header pins and connectors", 60), ("LT-CLAMP-PRB", "Current clamp probe", 5400),
    ("LT-PA-BAT", "Analyzer Li-ion battery pack", 6800), ("LT-STYLUS", "Roughness tester stylus", 9800),
]

VENDORS = [  # name, email, phone, address, specialisms (categories)
    ("Bengaluru Systems Care", "service@bsyscare.test", "+91 80 5550 1101", "14, 2nd Main, Peenya Industrial Area, Bengaluru",
     {"Desktop Computer", "Printer", "UPS"}),
    ("Precision Instruments Service Centre", "support@pisc.test", "+91 80 5550 1102", "7, KIADB Estate, Whitefield, Bengaluru",
     {"Oscilloscope", "Function Generator", "Spectrum Analyzer", "Power Analyzer", "Digital Multimeter",
      "DC Power Supply", "Metrology Instrument"}),
    ("NetLink Infra Solutions", "noc@netlink-infra.test", "+91 80 5550 1103", "221, 80 Feet Road, Koramangala, Bengaluru",
     {"Network Switch", "Router"}),
    ("PowerSafe UPS Services", "care@powersafe.test", "+91 80 5550 1104", "3, Mysore Road, Kengeri, Bengaluru",
     {"UPS", "DC Power Supply"}),
    ("VisionTech AV Solutions", "help@visiontech-av.test", "+91 80 5550 1105", "56, Jayanagar 4th Block, Bengaluru",
     {"Projector"}),
]

INTERNAL_TECHS = [("Computer hardware", {"Desktop Computer", "Printer", "UPS", "Projector"}),
                  ("Computer hardware", {"Desktop Computer", "Printer", "Microcontroller Kit"}),
                  ("Networking", {"Network Switch", "Router", "Desktop Computer"}),
                  ("Electronic instrumentation", {"Oscilloscope", "Function Generator", "DC Power Supply",
                                                  "Digital Multimeter", "Microcontroller Kit"}),
                  ("Electronic instrumentation", {"Oscilloscope", "Spectrum Analyzer", "Power Analyzer",
                                                  "DC Power Supply", "Metrology Instrument"}),
                  ("Electrical maintenance", {"UPS", "DC Power Supply", "Power Analyzer", "Projector"})]

NOTE_LINES = {
    "repaired": ["Opened the unit and inspected the {c}. Found the fault, fixed it and tested for 30 minutes.",
                 "Diagnosed {s}; traced it to the {c}. Re-seated connections and cleaned contacts, working now."],
    "replaced": ["{c} was beyond repair, replaced with a new part and ran a full functional test.",
                 "Confirmed {s} caused by a failed {c}. Swapped the {c}, unit is stable."],
    "partially_repaired": ["Temporary fix on the {c}; {s} reduced but still present. Needs vendor support."],
    "not_repairable": ["The {c} has failed and spares are no longer available for this model. Recommend replacement."],
}


def person(used: set[str]) -> tuple[str, str]:
    while True:
        first, last = RNG.choice(FIRST), RNG.choice(LAST)
        handle = f"{first}.{last}".lower()
        if handle not in used:
            used.add(handle)
            return f"{first} {last}", handle


def weighted(weights):
    return RNG.choices(["low", "medium", "high", "critical"], weights=weights)[0]


def at(d: date, hour_lo=9, hour_hi=17) -> datetime:
    return datetime.combine(d, time(RNG.randint(hour_lo, hour_hi), RNG.randint(0, 59)))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args()

    cfg = app_url()
    if args.force and os.getenv("MYSQL_ROOT_PASSWORD"):
        import subprocess
        subprocess.run([sys.executable, str(Path(__file__).parent / "setup_db.py"), "--reset"], check=True)
    conn = pymysql.connect(host=cfg["host"], port=cfg["port"], user=cfg["user"], password=cfg["password"],
                           database=cfg["database"], charset="utf8mb4", autocommit=False,
                           ssl={"ssl": {}} if os.getenv("MYSQL_SSL") == "1" else None)
    cur = conn.cursor()
    cur.execute("SELECT COUNT(*) FROM Users")
    if cur.fetchone()[0] and not args.force:
        print("Data already present; use --force to wipe and reseed.")
        return 0

    try:
        mclient = MongoClient(os.getenv("MONGO_URI", "mongodb://localhost:27017"), serverSelectionTimeoutMS=3000)
        mclient.admin.command("ping")
        mdb = mclient[os.getenv("MONGO_DB", "labtrack")]
    except PyMongoError:
        mdb = None
        print("! MongoDB not reachable: seeding MySQL only.")

    # ---------------------------------------------------------------- wipe
    cur.execute("SET FOREIGN_KEY_CHECKS = 0")
    for t in ("Failure_Audit", "Repair_Parts", "Repairs", "Failure_Reports", "Equipment", "Laboratories",
              "Technicians", "Vendors", "Spare_Parts", "Users"):
        cur.execute(f"DELETE FROM {t}")   # (fresh schema already when root is available)
    cur.execute("SET FOREIGN_KEY_CHECKS = 1")
    conn.commit()
    if mdb is not None:
        for coll in ("failure_nlp", "technician_notes", "diagnostic_logs", "photos.files", "photos.chunks"):
            mdb[coll].delete_many({})

    pw = bcrypt.hashpw(DEMO_PASSWORD.encode(), bcrypt.gensalt(rounds=10)).decode()
    used: set[str] = set()

    def add_user(name, handle, dept, role):
        cur.execute("INSERT INTO Users (name, email, department, role, password_hash) VALUES (%s,%s,%s,%s,%s)",
                    (name, f"{handle}@{DOMAIN}", dept, role, pw))
        return cur.lastrowid

    # ---------------------------------------------------------------- users
    admin_id = add_user("Lab Administrator", "admin", "Administration", "admin")
    used.add("admin")
    depts = sorted({lab[1] for lab in LABS})
    incharges = []
    for lab in LABS:
        name, handle = person(used)
        incharges.append(add_user(name, handle, lab[1], "incharge"))
    lab_users: dict[str, list[int]] = {d: [] for d in depts}
    for d in depts:
        for role, n in (("faculty", 2), ("lab_assistant", 2), ("student", 6)):
            for _ in range(n):
                name, handle = person(used)
                lab_users[d].append(add_user(name, handle, d, role))

    # ---------------------------------------------------------------- labs
    lab_ids = []
    for (name, dept, bld, room), inch in zip(LABS, incharges):
        cur.execute("INSERT INTO Laboratories (lab_name, department, building, room_number, incharge_id) "
                    "VALUES (%s,%s,%s,%s,%s)", (name, dept, bld, room, inch))
        lab_ids.append(cur.lastrowid)

    # ---------------------------------------------------------------- vendors & technicians
    vendor_ids, vendor_cats = [], []
    for name, email, phone, addr, cats in VENDORS:
        cur.execute("INSERT INTO Vendors (vendor_name, contact_email, contact_number, address) VALUES (%s,%s,%s,%s)",
                    (name, email, phone, addr))
        vendor_ids.append(cur.lastrowid)
        vendor_cats.append(cats)

    techs = []  # (technician_id, type, categories, vendor_index)
    for spec, cats in INTERNAL_TECHS:
        name, handle = person(used)
        uid = add_user(name, handle, "Maintenance", "technician")
        cur.execute("INSERT INTO Technicians (name, specialization, contact_number, technician_type, vendor_id, user_id) "
                    "VALUES (%s,%s,%s,'internal',NULL,%s)", (name, spec, f"+91 98450 {RNG.randint(10000, 99999)}", uid))
        techs.append((cur.lastrowid, "internal", cats, None))
    for vi, (vname, *_rest) in enumerate(VENDORS):
        for k in range(2 if vi < 2 else 1):
            name, handle = person(used)
            uid = None
            if k == 0 and vi < 2:  # one login per big vendor
                uid = add_user(name, handle, vname, "technician")
            cur.execute("INSERT INTO Technicians (name, specialization, contact_number, technician_type, vendor_id, user_id) "
                        "VALUES (%s,%s,%s,'external',%s,%s)",
                        (name, f"{vname.split()[0]} field engineer", f"+91 99000 {RNG.randint(10000, 99999)}",
                         vendor_ids[vi], uid))
            techs.append((cur.lastrowid, "external", vendor_cats[vi], vi))

    # ---------------------------------------------------------------- spare parts
    part_ids = {}
    for number, name, cost in PARTS:
        cur.execute("INSERT INTO Spare_Parts (part_name, part_number, unit_cost) VALUES (%s,%s,%s)", (name, number, cost))
        part_ids[number] = cur.lastrowid
    conn.commit()

    # ---------------------------------------------------------------- equipment
    equipment = []  # dicts
    serials = set()
    for li, inventory in LAB_INVENTORY.items():
        for category, count in inventory.items():
            batch_model = RNG.choice(MODELS[category])
            batch_purchase = date(RNG.randint(2018, 2024), RNG.randint(1, 12), RNG.randint(1, 28))
            for i in range(count):
                name, maker, model = batch_model if RNG.random() < 0.8 else RNG.choice(MODELS[category])
                purchase = batch_purchase if RNG.random() < 0.7 else date(RNG.randint(2018, 2025), RNG.randint(1, 12), RNG.randint(1, 28))
                purchase = min(purchase, TODAY - timedelta(days=60))
                years = RNG.choice([1, 2, 3, 3, 5])
                warranty = purchase.replace(year=purchase.year + years)
                while True:
                    serial = f"{maker[:3].upper()}{model.replace(' ', '')[:4].upper()}-{RNG.randint(100000, 999999)}"
                    if serial not in serials:
                        serials.add(serial)
                        break
                equipment.append({"lab": li, "category": category, "name": name, "maker": maker, "model": model,
                                  "serial": serial, "purchase": purchase, "warranty": warranty})
    # guarantee some warranty alerts: a few expiring soon, a few just expired
    for e in RNG.sample(equipment, 9):
        e["warranty"] = TODAY + timedelta(days=RNG.randint(5, 55))
        e["purchase"] = min(e["purchase"], e["warranty"] - timedelta(days=365))
    for e in RNG.sample(equipment, 4):
        e["warranty"] = TODAY - timedelta(days=RNG.randint(10, 60))
        e["purchase"] = min(e["purchase"], e["warranty"] - timedelta(days=365))
        e["force_open"] = True

    for e in equipment:
        cur.execute("""INSERT INTO Equipment (lab_id, equipment_name, category, manufacturer, model_number, serial_number,
                                              purchase_date, warranty_expiry) VALUES (%s,%s,%s,%s,%s,%s,%s,%s)""",
                    (lab_ids[e["lab"]], e["name"], e["category"], e["maker"], e["model"], e["serial"],
                     e["purchase"], e["warranty"]))
        e["id"] = cur.lastrowid
    conn.commit()

    # ---------------------------------------------------------------- simulate failures
    events = []  # (datetime, order, kind, payload)
    order = 0
    lemons = set(RNG.sample(range(len(equipment)), k=max(6, len(equipment) // 12)))
    stats = {"failures": 0, "repairs": 0}

    for idx, e in enumerate(equipment):
        rate = RATE[e["category"]] * (2.8 if idx in lemons else 1.0)
        cursor_day = max(START, e["purchase"] + timedelta(days=30))
        gap_scale = 1.0
        dead = False
        reporter_pool = lab_users[LABS[e["lab"]][1]]
        while not dead:
            mean_gap = 365 / rate * gap_scale
            cursor_day = cursor_day + timedelta(days=max(3, int(RNG.expovariate(1 / mean_gap))))
            if idx in lemons:
                gap_scale = max(0.22, gap_scale * 0.72)   # failures come faster and faster
            e["n_fail"] = e.get("n_fail", 0) + 1
            if cursor_day >= TODAY or e["n_fail"] > (9 if idx in lemons else 6):
                break
            ftype, sev_w, descs, parts = RNG.choice(TEMPLATES[e["category"]])
            desc = RNG.choice(descs)
            severity = weighted(sev_w)
            reported = at(cursor_day)
            age = (TODAY - cursor_day).days
            stats["failures"] += 1
            f = {"equipment": e, "type": ftype, "desc": desc, "severity": severity, "reporter": RNG.choice(reporter_pool),
                 "date": cursor_day, "parts": parts}
            order += 1
            events.append((reported, order, "report", f))

            # how far along is this failure today?
            stage_limit = 5
            if age <= 3:
                stage_limit = RNG.choice([1, 1, 2])
            elif age <= 12:
                stage_limit = RNG.choice([1, 2, 3, 4, 4])
            elif age <= 25:
                stage_limit = RNG.choice([3, 4, 5, 5])
            if e.get("force_open") and age <= 40:
                stage_limit = min(stage_limit, 3)
            if stage_limit == 1:
                break  # still 'reported', nothing after it

            under_warranty = e["warranty"] and e["warranty"] >= cursor_day
            day = cursor_day + timedelta(days=RNG.choice([0, 0, 1, 1, 2, 3]))
            outcome_chain = [RNG.choices(["repaired", "replaced", "partially_repaired", "not_repairable"],
                                         weights=[70, 17, 8, 3 if idx not in lemons else 7])[0]]
            if outcome_chain[0] == "partially_repaired":
                outcome_chain.append(RNG.choice(["repaired", "replaced"]))
            for step, outcome in enumerate(outcome_chain):
                cats = e["category"]
                if under_warranty or step == 1 or RNG.random() < 0.25:
                    pool = [t for t in techs if t[1] == "external" and cats in t[2]] or [t for t in techs if cats in t[2]]
                else:
                    pool = [t for t in techs if t[1] == "internal" and cats in t[2]] or [t for t in techs if cats in t[2]]
                tech = RNG.choice(pool)
                if day >= TODAY:
                    day = TODAY
                incharge = incharges[e["lab"]]
                order += 1
                events.append((at(day, 9, 12) if day != cursor_day else reported + timedelta(minutes=RNG.randint(20, 200)),
                               order, "assign", {"f": f, "tech": tech, "by": incharge, "start": day}))
                stats["repairs"] += 1
                if stage_limit == 2:
                    break
                tech_user = None
                start_work = day + timedelta(days=RNG.choice([0, 0, 1]))
                if start_work > TODAY:
                    break
                order += 1
                events.append((at(start_work, 10, 16), order, "start", {"f": f, "by": tech, "step": step}))
                if stage_limit == 3:
                    break
                base = {"internal": (0, 4), "external": (2, 14)}[tech[1]]
                duration = RNG.randint(*base) + (2 if e["category"] in ("Oscilloscope", "Spectrum Analyzer",
                                                                         "Power Analyzer", "Metrology Instrument") else 0)
                done = min(start_work + timedelta(days=duration), TODAY)
                if done == TODAY and stage_limit < 5 and step == len(outcome_chain) - 1:
                    break
                cost = 0 if (tech[1] == "external" and under_warranty) else (
                    RNG.choice([0, 0, 150, 250, 400]) if tech[1] == "internal" else RNG.randint(8, 60) * 100)
                used_parts = []
                if parts and outcome in ("replaced", "repaired", "partially_repaired") and RNG.random() < (0.95 if outcome == "replaced" else 0.5):
                    for pn in RNG.sample(parts, k=RNG.randint(1, len(parts))):
                        used_parts.append((part_ids[pn], 1 if pn not in ("LT-FUSE-2A", "LT-CAT6-PC", "LT-HDR-PINS") else RNG.randint(1, 3)))
                order += 1
                events.append((at(done, 11, 18), order, "complete",
                               {"f": f, "by": tech, "outcome": outcome, "cost": cost, "parts": used_parts, "done": done,
                                "step": step}))
                day = done + timedelta(days=RNG.randint(0, 2))
                if outcome == "not_repairable":
                    dead = True
            else:
                if stage_limit >= 5 and not dead:
                    close_day = min(day + timedelta(days=RNG.randint(0, 3)), TODAY)
                    order += 1
                    events.append((at(close_day, 15, 18), order, "close", {"f": f, "by": incharges[e["lab"]]}))
                    cursor_day = close_day
                    e["last_day"] = close_day
                    continue
                if dead and stage_limit >= 5:
                    order += 1
                    events.append((at(min(day, TODAY), 15, 18), order, "close", {"f": f, "by": incharges[e["lab"]]}))
            break_out = stage_limit < 5 or dead
            if break_out:
                e["busy"] = True
                break

    # a realistic queue of fresh, still-open work for the last ten days
    fresh = [e for e in equipment if not e.get("busy") and e.get("last_day", START) < TODAY - timedelta(days=12)]
    for e in RNG.sample(fresh, k=min(16, len(fresh))):
        ftype, sev_w, descs, parts = RNG.choice(TEMPLATES[e["category"]])
        day = TODAY - timedelta(days=RNG.randint(0, 9))
        f = {"equipment": e, "type": ftype, "desc": RNG.choice(descs), "severity": weighted(sev_w),
             "reporter": RNG.choice(lab_users[LABS[e["lab"]][1]]), "date": day, "parts": parts}
        order += 1
        events.append((at(day), order, "report", f))
        stage = RNG.choice([1, 1, 1, 2, 2, 3])
        if stage >= 2 and day < TODAY:
            pool = [t for t in techs if e["category"] in t[2]]
            order += 1
            events.append((at(day + timedelta(days=1), 9, 12), order, "assign",
                           {"f": f, "tech": RNG.choice(pool), "by": incharges[e["lab"]], "start": day + timedelta(days=1)}))
            if stage == 3:
                order += 1
                events.append((at(day + timedelta(days=1), 13, 17), order, "start", {"f": f, "by": RNG.choice(pool), "step": 0}))

    # each failure's events must stay in the order they were generated
    last_time: dict[int, datetime] = {}
    fixed = []
    for when, o, kind, p in sorted(events, key=lambda ev: ev[1]):
        key = id(p if kind == "report" else p["f"])
        if key in last_time and when <= last_time[key]:
            when = last_time[key] + timedelta(minutes=RNG.randint(5, 40))
        last_time[key] = when
        fixed.append((when, o, kind, p))
    events = fixed

    # replay chronologically through the triggers
    events.sort(key=lambda ev: (ev[0], ev[1]))
    tech_user = {}
    cur.execute("SELECT technician_id, user_id FROM Technicians")
    for tid, uid in cur.fetchall():
        tech_user[tid] = uid

    nlp_docs, notes, diags = [], [], []
    for when, _o, kind, p in events:
        cur.execute("SET @app_event_time = %s", (when,))
        if kind == "report":
            f = p
            cur.execute("SET @app_user_id = %s", (f["reporter"],))
            cur.execute("""INSERT INTO Failure_Reports (equipment_id, reported_by, reported_date, failure_type,
                                                        description, severity) VALUES (%s,%s,%s,%s,%s,%s)""",
                        (f["equipment"]["id"], f["reporter"], f["date"], f["type"], f["desc"], f["severity"]))
            f["id"] = cur.lastrowid
            analysis = nlp.analyse(f["desc"])
            f["analysis"] = analysis
            nlp_docs.append({**analysis, "failure_id": f["id"], "equipment_id": f["equipment"]["id"],
                             "source": "report_description", "type_chosen_by": "user",
                             "processed_at": when.replace(tzinfo=timezone.utc)})
        elif kind == "assign":
            f = p["f"]
            cur.execute("SET @app_user_id = %s", (p["by"],))
            cur.execute("INSERT INTO Repairs (failure_id, technician_id, start_date) VALUES (%s,%s,%s)",
                        (f["id"], p["tech"][0], p["start"]))
            f.setdefault("repairs", []).append({"id": cur.lastrowid, "tech": p["tech"], "start": p["start"]})
        elif kind == "start":
            f = p["f"]
            cur.execute("SET @app_user_id = %s", (tech_user.get(p["by"][0]) or admin_id,))
            cur.execute("SET @audit_remark = %s", (f"Work started on repair #{f['repairs'][-1]['id']}",))
            cur.execute("UPDATE Failure_Reports SET report_status = 'in_progress' "
                        "WHERE failure_id = %s AND report_status = 'assigned'", (f["id"],))
            cur.execute("SET @audit_remark = NULL")
        elif kind == "complete":
            f = p["f"]
            rep = f["repairs"][-1]
            actor = tech_user.get(p["by"][0]) or admin_id
            cur.execute("SET @app_user_id = %s", (actor,))
            for part_id, qty in p["parts"]:
                cur.execute("INSERT INTO Repair_Parts (repair_id, part_id, quantity_used) VALUES (%s,%s,%s) "
                            "ON DUPLICATE KEY UPDATE quantity_used = quantity_used + VALUES(quantity_used)",
                            (rep["id"], part_id, qty))
            comp = (f["analysis"]["components"] or [f["equipment"]["category"].lower()])[0]
            symp = (f["analysis"]["symptoms"] or ["the reported fault"])[0]
            action = RNG.choice(NOTE_LINES[p["outcome"]]).format(c=comp, s=symp)
            cur.execute("""UPDATE Repairs SET completion_date = %s, repair_outcome = %s, action_taken = %s,
                                              repair_cost = %s WHERE repair_id = %s""",
                        (p["done"], p["outcome"], action, p["cost"], rep["id"]))
            tname = p["by"]
            notes.append({"failure_id": f["id"], "repair_id": rep["id"], "equipment_id": f["equipment"]["id"],
                          "kind": "completion", "author_id": actor, "author_name": None, "author_role": "technician",
                          "text": action, "nlp": nlp.analyse(action),
                          "created_at": when.replace(tzinfo=timezone.utc)})
            if RNG.random() < 0.45:
                diags.append(diagnostic(f, when))
        elif kind == "close":
            f = p["f"]
            cur.execute("SET @app_user_id = %s", (p["by"],))
            cur.execute("SET @audit_remark = %s", ("Verified working and closed",))
            cur.execute("UPDATE Failure_Reports SET report_status = 'closed' WHERE failure_id = %s "
                        "AND report_status IN ('resolved','reported')", (f["id"],))
            cur.execute("SET @audit_remark = NULL")
    cur.execute("SET @app_event_time = NULL, @app_user_id = NULL")

    # retire a few old units that are out of service or very old with no open faults
    cur.execute("SET @app_user_id = %s", (admin_id,))
    cur.execute("""UPDATE Equipment e SET e.equipment_status = 'retired'
                    WHERE e.equipment_status = 'out_of_service'
                      AND NOT EXISTS (SELECT 1 FROM Failure_Reports f WHERE f.equipment_id = e.equipment_id
                                         AND f.report_status IN ('reported','assigned','in_progress','resolved'))
                    ORDER BY e.purchase_date LIMIT 3""")
    conn.commit()

    # author names for notes
    cur.execute("SELECT user_id, name FROM Users")
    names = dict(cur.fetchall())
    for n in notes:
        n["author_name"] = names.get(n["author_id"])

    if mdb is not None:
        if nlp_docs:
            mdb.failure_nlp.insert_many(nlp_docs)
        if notes:
            mdb.technician_notes.insert_many(notes)
        if diags:
            mdb.diagnostic_logs.insert_many(diags)

    cur.execute("SELECT COUNT(*) FROM Failure_Reports"); nf = cur.fetchone()[0]
    cur.execute("SELECT COUNT(*) FROM Repairs"); nr = cur.fetchone()[0]
    cur.execute("SELECT COUNT(*) FROM Failure_Audit"); na = cur.fetchone()[0]
    cur.execute("SELECT report_status, COUNT(*) FROM Failure_Reports GROUP BY report_status")
    by_status = dict(cur.fetchall())
    cur.execute("SELECT equipment_status, COUNT(*) FROM Equipment GROUP BY equipment_status")
    by_eq = dict(cur.fetchall())
    print(f"Seeded {len(equipment)} equipment in {len(LABS)} labs, {nf} failure reports, {nr} repairs, {na} audit rows.")
    print(f"  report status: {by_status}")
    print(f"  equipment status: {by_eq}")
    if mdb is not None:
        print(f"  MongoDB: {len(nlp_docs)} NLP docs, {len(notes)} technician notes, {len(diags)} diagnostic logs")
    print(f"Sign in with any seeded account, e.g. admin@{DOMAIN}, password: {DEMO_PASSWORD}")
    conn.close()
    return 0


def diagnostic(f: dict, when: datetime) -> dict:
    cat = f["equipment"]["category"]
    if cat == "Desktop Computer":
        readings = {"psu_12v_rail_v": round(RNG.uniform(10.6, 12.2), 2), "cpu_temp_c": RNG.randint(45, 98),
                    "post_beep_code": RNG.choice(["none", "1 long 2 short", "3 short", "continuous"]),
                    "smart_status": RNG.choice(["OK", "OK", "Pre-fail: reallocated sectors"])}
        source = "Hardware diagnostics / POST"
    elif cat in ("Oscilloscope", "Function Generator", "Spectrum Analyzer"):
        ref = RNG.choice([1.0, 2.0, 5.0])
        readings = {"reference_v": ref, "measured_v": round(ref * RNG.uniform(0.88, 1.04), 3),
                    "offset_mv": round(RNG.uniform(-25, 25), 1), "self_test": RNG.choice(["PASS", "FAIL ch2", "PASS"])}
        source = "Calibrator comparison"
    elif cat in ("UPS", "DC Power Supply", "Power Analyzer"):
        readings = {"battery_v": round(RNG.uniform(9.8, 13.4), 2), "output_v": round(RNG.uniform(205, 238), 1),
                    "load_pct": RNG.randint(10, 85), "backup_min": RNG.randint(1, 25)}
        source = "Electrical test bench"
    elif cat in ("Network Switch", "Router"):
        readings = {"ports_down": RNG.sample(range(1, 25), k=RNG.randint(1, 6)),
                    "crc_errors": RNG.randint(0, 4000), "uptime_h": RNG.randint(1, 900)}
        source = "show interfaces / syslog"
    else:
        readings = {"visual_check": RNG.choice(["loose connector", "burn mark", "worn part", "no visible damage"]),
                    "supply_v": round(RNG.uniform(4.6, 12.3), 2)}
        source = "Bench inspection"
    return {"failure_id": f["id"], "equipment_id": f["equipment"]["id"], "source": source,
            "summary": f"Diagnosis for failure #{f['id']} ({f['type'].replace('_', ' ')})",
            "readings": readings, "log_text": None, "logged_by": None, "logged_by_name": "seed",
            "logged_at": when.replace(tzinfo=timezone.utc)}


if __name__ == "__main__":
    sys.exit(main())
