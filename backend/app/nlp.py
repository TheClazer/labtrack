"""Rule-based NLP over failure descriptions and technician notes (spaCy).

Pipeline: spaCy English tokenizer + EntityRuler with COMPONENT and SYMPTOM
patterns (matched case-insensitively). A weighted keyword classifier then
maps the extracted entities and tokens to one of the fault categories used
by Failure_Reports.failure_type. Similar failures are found by comparing
tag sets (Jaccard similarity) across the same equipment or model.
"""
from __future__ import annotations

from datetime import datetime, timezone
from functools import lru_cache

import spacy

COMPONENTS = {
    "power supply": ["power supply", "psu", "smps", "power adapter", "adapter", "charger",
                     "power cord", "power cable", "mains cable", "power brick"],
    "display": ["monitor", "display", "screen", "lcd", "led panel", "display panel", "backlight",
                "projector lamp", "lamp", "vga port", "hdmi port"],
    "motherboard": ["motherboard", "mainboard", "logic board", "board"],
    "processor": ["cpu", "processor"],
    "memory": ["ram", "memory module", "memory", "dimm"],
    "storage": ["hard disk", "hard drive", "hdd", "ssd", "disk"],
    "cooling fan": ["fan", "cooling fan", "cpu fan", "heat sink", "heatsink"],
    "keyboard": ["keyboard", "keys", "key"],
    "mouse": ["mouse", "trackpad"],
    "network port": ["ethernet port", "lan port", "network card", "nic", "rj45", "network port"],
    "switch / router": ["switch", "router", "access point", "wifi", "wi-fi", "antenna"],
    "cable / connector": ["cable", "connector", "lead", "leads", "wire", "wiring", "usb port", "port",
                          "socket", "jack"],
    "probe": ["probe", "probes", "oscilloscope probe", "test lead", "test leads"],
    "fuse": ["fuse", "mcb", "breaker"],
    "transformer": ["transformer"],
    "capacitor": ["capacitor", "capacitors"],
    "relay": ["relay"],
    "motor": ["motor", "spindle"],
    "sensor": ["sensor", "thermocouple", "transducer"],
    "battery": ["battery", "cmos battery", "ups battery", "ups"],
    "knob / button": ["knob", "button", "rotary encoder", "dial"],
    "operating system": ["operating system", "os", "windows", "linux", "bios", "boot loader",
                         "bootloader", "driver", "drivers", "firmware", "software", "license"],
    "microcontroller": ["microcontroller", "arduino", "raspberry pi", "8051", "kit", "trainer kit",
                        "fpga", "development board"],
    "compressor": ["compressor", "pump", "valve", "thermostat", "heater", "heating element"],
    "mechanical part": ["belt", "bearing", "gear", "hinge", "chassis", "casing", "body", "stand"],
}

SYMPTOMS = {
    "no power": ["not turning on", "does not turn on", "doesn't turn on", "won't turn on",
                 "not powering on", "does not power on", "no power", "dead", "not switching on",
                 "won't start", "does not start", "not starting"],
    "overheating": ["overheating", "overheats", "overheated", "getting hot", "very hot", "heating up",
                    "too hot", "hot to touch"],
    "burning smell": ["burning smell", "smell of burning", "smoke", "smoking", "burnt", "burned"],
    "sparking": ["sparks", "sparking", "spark", "short circuit", "shorted", "shock", "electric shock"],
    "flickering": ["flickering", "flickers", "flicker", "blinking"],
    "no display": ["no display", "blank screen", "black screen", "no image", "no picture", "screen blank",
                   "no output on screen"],
    "distorted output": ["distorted", "lines on screen", "dead pixels", "discoloured", "discolored",
                         "noisy signal", "garbled", "wavy"],
    "abnormal noise": ["noise", "noisy", "buzzing", "grinding", "clicking", "rattling", "beeping",
                       "humming", "squealing"],
    "vibration": ["vibration", "vibrating", "wobbling", "shaking"],
    "slow / freezing": ["slow", "freezes", "freezing", "frozen", "hangs", "hanging", "lag", "lagging",
                        "unresponsive", "not responding"],
    "crash / boot failure": ["crash", "crashes", "crashing", "blue screen", "bsod", "boot loop",
                             "not booting", "does not boot", "won't boot", "restarts", "restarting",
                             "reboots", "kernel panic"],
    "not detected": ["not detected", "not recognised", "not recognized", "undetected",
                     "not showing up", "device not found"],
    "no connectivity": ["no internet", "no connectivity", "no network", "cannot connect",
                        "can't connect", "connection drops", "disconnects", "link down", "no signal",
                        "packet loss"],
    "intermittent": ["intermittent", "intermittently", "on and off", "sometimes", "randomly"],
    "inaccurate reading": ["inaccurate", "wrong reading", "wrong readings", "incorrect reading",
                           "drift", "drifting", "offset", "out of calibration", "fluctuating",
                           "unstable reading", "unstable readings", "zero error"],
    "physical damage": ["broken", "cracked", "bent", "damaged", "snapped", "loose", "missing",
                        "dropped", "worn out", "torn"],
    "tripping": ["tripping", "trips", "tripped", "blows fuse", "fuse blown", "blown fuse"],
    "leak": ["leak", "leaking", "leakage"],
    "error code": ["error code", "error message", "error", "fault code", "fault light"],
    "stuck": ["stuck", "jammed", "jam", "not moving"],
}

# How strongly each extracted tag points to a fault category.
CATEGORY_WEIGHTS: dict[str, dict[str, float]] = {
    "power_supply": {"power supply": 3, "no power": 2.5, "fuse": 2, "battery": 2, "tripping": 2},
    "electrical": {"sparking": 3, "capacitor": 2, "relay": 2, "transformer": 2.5, "burning smell": 2,
                   "tripping": 1.5, "fuse": 1, "cable / connector": 1, "motherboard": 1},
    "overheating": {"overheating": 3.5, "cooling fan": 2, "burning smell": 1.2, "compressor": 0.5},
    "display": {"display": 3, "no display": 3, "flickering": 2.5, "distorted output": 2},
    "software": {"operating system": 3, "crash / boot failure": 2.5, "slow / freezing": 2,
                 "error code": 1, "storage": 0.8, "memory": 0.8},
    "network": {"network port": 3, "switch / router": 3, "no connectivity": 3},
    "mechanical": {"motor": 2.5, "mechanical part": 2, "abnormal noise": 2, "vibration": 2.5,
                   "stuck": 2.5, "keyboard": 1.5, "mouse": 1.5, "knob / button": 2, "compressor": 1.5,
                   "leak": 1.5},
    "calibration": {"inaccurate reading": 3.5, "sensor": 2, "probe": 1.5},
    "physical_damage": {"physical damage": 3, "cable / connector": 0.5},
}


def _phrase_patterns(label: str, table: dict[str, list[str]]) -> list[dict]:
    return [{"label": label, "pattern": phrase, "id": canonical}
            for canonical, phrases in table.items() for phrase in phrases]


@lru_cache(maxsize=1)
def pipeline():
    nlp = spacy.blank("en")
    ruler = nlp.add_pipe("entity_ruler", config={"phrase_matcher_attr": "LOWER", "overwrite_ents": True})
    ruler.add_patterns(_phrase_patterns("SYMPTOM", SYMPTOMS) + _phrase_patterns("COMPONENT", COMPONENTS))
    return nlp


def analyse(text: str) -> dict:
    """Extract components and symptoms and classify the fault category."""
    doc = pipeline()(text or "")
    components: list[str] = []
    symptoms: list[str] = []
    for ent in doc.ents:
        bucket = components if ent.label_ == "COMPONENT" else symptoms
        if ent.ent_id_ not in bucket:
            bucket.append(ent.ent_id_)

    scores: dict[str, float] = {}
    for category, weights in CATEGORY_WEIGHTS.items():
        score = sum(weights.get(tag, 0) for tag in components + symptoms)
        if score:
            scores[category] = round(score, 2)

    if scores:
        ranked = sorted(scores.items(), key=lambda kv: kv[1], reverse=True)
        category, best = ranked[0]
        total = sum(scores.values())
        confidence = round(best / total, 2) if total else 0.0
    else:
        category, confidence = "other", 0.0

    keywords = sorted({t.lower_ for t in doc if t.is_alpha and len(t) > 3 and not t.is_stop})[:15]
    return {
        "components": components,
        "symptoms": symptoms,
        "fault_category": category,
        "confidence": confidence,
        "category_scores": scores,
        "keywords": keywords,
        "engine": f"spaCy {spacy.__version__} rule-based (EntityRuler)",
        "processed_at": datetime.now(timezone.utc),
    }


def tag_set(nlp_doc: dict) -> set[str]:
    return ({f"c:{c}" for c in nlp_doc.get("components", [])}
            | {f"s:{s}" for s in nlp_doc.get("symptoms", [])}
            | {f"k:{nlp_doc.get('fault_category', 'other')}"})


def similarity(a: dict, b: dict) -> float:
    ta, tb = tag_set(a), tag_set(b)
    if not ta or not tb:
        return 0.0
    return round(len(ta & tb) / len(ta | tb), 2)
