import csv
import random
from pathlib import Path

PHRASES = {
    "Electrical": [
        ("Power outage", "Critical", ["total power failure on the whole floor", "complete blackout, no electricity anywhere", "the entire building lost power"]),
        ("Electrical hazard", "Critical", ["sparks coming out of the switchboard", "exposed live wire hanging", "someone got an electric shock from the socket", "burning smell from the electrical panel"]),
        ("Power outage", "High", ["no power at our desks", "half the sockets are dead and people cannot work", "the breaker keeps tripping", "mcb trips every few minutes"]),
        ("Socket or switch fault", "Medium", ["power socket is not working", "switch is broken", "plug point is dead", "charging point stopped working", "switch plate is loose"]),
        ("Lighting fault", "Medium", ["several lights are not working", "tube lights keep flickering", "ceiling lights went off"]),
        ("Lighting fault", "Low", ["one bulb is fused", "a single light is out", "desk lamp is dim", "one tube light needs replacement"]),
    ],
    "Plumbing": [
        ("Flooding or burst pipe", "Critical", ["pipe burst and water is flooding the floor", "water gushing everywhere from a broken pipe", "the area is flooded and water is reaching the electrical boxes"]),
        ("Water leak", "High", ["water is leaking heavily from the ceiling", "major leak under the sink spreading across the floor", "sewage is backing up"]),
        ("No water supply", "High", ["there is no water in the washrooms", "water supply has stopped completely"]),
        ("Blocked drain or toilet", "High", ["toilet is overflowing", "the only toilet is blocked and overflowing"]),
        ("Blocked drain or toilet", "Medium", ["sink is clogged", "drain is blocked", "toilet flush is not working", "urinal is choked"]),
        ("Water leak", "Medium", ["tap is leaking", "small leak from the pipe", "water cooler is leaking"]),
        ("Fixture fault", "Low", ["tap is dripping slowly", "toilet seat is loose", "soap dispenser nozzle near the basin is broken", "low water pressure in one tap"]),
    ],
    "HVAC": [
        ("AC failure", "Critical", ["server room AC has failed and temperature is rising fast", "cooling is down in the server room and servers are overheating"]),
        ("AC failure", "High", ["air conditioning is completely off and it is unbearably hot", "AC is not working for the whole floor", "no cooling at all and people feel unwell", "heater is dead and it is freezing"]),
        ("Poor cooling or heating", "Medium", ["AC is not cooling properly", "room is too warm", "it is very cold in here", "thermostat does not respond", "air feels stuffy and ventilation is weak"]),
        ("AC water leak", "Medium", ["water dripping from the AC unit", "indoor AC unit is leaking"]),
        ("Noise or odour", "Low", ["AC is making a rattling noise", "slight musty smell from the air vent", "AC remote is missing", "AC louvre is broken"]),
    ],
    "Elevator": [
        ("Person trapped", "Critical", ["people are trapped in the lift", "someone is stuck inside the elevator", "lift stopped between floors with a person inside", "the elevator dropped suddenly with passengers"]),
        ("Lift out of service", "High", ["elevator is not working", "lift is out of order", "both lifts are down", "lift doors will not open on any floor"]),
        ("Door or control fault", "High", ["elevator doors close on people", "lift stops with a jerk and is not level with the floor"]),
        ("Door or control fault", "Medium", ["lift call button is not responding", "elevator door is slow to close", "floor button inside the lift is stuck"]),
        ("Cabin fault", "Low", ["light inside the lift is dim", "floor display in the elevator shows the wrong number", "lift mirror is scratched", "elevator fan is noisy"]),
    ],
    "Fire & Safety": [
        ("Fire or smoke", "Critical", ["there is a fire", "smoke is coming out", "something caught fire", "I can see flames", "strong smell of gas", "gas leak suspected"]),
        ("Injury or hazard", "Critical", ["a person is injured and unconscious", "a large chemical spill is giving off fumes"]),
        ("Alarm or sprinkler fault", "High", ["fire alarm is not working", "sprinkler system is damaged", "fire alarm panel shows a fault", "emergency exit is blocked and locked"]),
        ("Safety equipment", "Medium", ["fire extinguisher has expired", "smoke detector is beeping for low battery", "first aid box is empty", "fire extinguisher is missing"]),
        ("Signage", "Low", ["exit sign light is off", "evacuation map is torn", "safety signage has fallen down"]),
    ],
    "Security": [
        ("Intrusion or theft", "Critical", ["an intruder has entered the premises", "someone is breaking in", "there is a person with a weapon", "theft happening right now"]),
        ("Intrusion or theft", "High", ["my laptop has been stolen", "items are missing and the drawer was forced open", "unknown person is roaming without a badge"]),
        ("Access control fault", "High", ["main entrance door will not lock", "access control is down and nobody can get in"]),
        ("Access control fault", "Medium", ["my access card is not working", "biometric reader does not scan", "door card reader is faulty"]),
        ("Camera fault", "Medium", ["CCTV camera is not recording", "security camera is offline"]),
        ("Keys and locks", "Low", ["I lost my locker key", "need a duplicate key for the cabinet", "visitor badge printer is out of labels"]),
    ],
    "IT & Network": [
        ("Network outage", "Critical", ["the whole office has no internet and work has stopped", "entire network is down for everyone", "main server is down"]),
        ("Network outage", "High", ["wifi is down on our floor", "internet is not working for our team", "LAN is disconnected for many users"]),
        ("Slow network", "Medium", ["wifi is very slow", "internet keeps dropping", "weak network signal"]),
        ("AV or device fault", "Medium", ["projector is not turning on", "printer is not printing", "video conference screen has no display", "desk phone has no dial tone"]),
        ("Peripheral request", "Low", ["need a new HDMI cable", "mouse is not working", "printer is out of toner", "remote for the display needs batteries"]),
    ],
    "Cleaning & Pest": [
        ("Spill", "High", ["oil spilled on the stairs and people are slipping", "broken glass all over the walkway"]),
        ("Pest", "High", ["snake spotted", "there is a beehive near the entrance", "rat seen in the food area"]),
        ("Pest", "Medium", ["cockroaches in the drawers", "mosquitoes everywhere", "ants all over the table", "there are rodents near the storage"]),
        ("Washroom hygiene", "Medium", ["washroom is very dirty and smells bad", "toilets have not been cleaned today"]),
        ("Housekeeping", "Low", ["dustbin is full", "floor needs mopping", "coffee stain on the carpet", "tissue paper has run out", "tables were not wiped", "garbage has not been collected"]),
    ],
    "Structural & Carpentry": [
        ("Structural damage", "Critical", ["part of the ceiling has collapsed", "a wall is caving in", "large piece of concrete fell down"]),
        ("Structural damage", "High", ["big crack in the wall that is growing", "false ceiling tile is about to fall", "glass window is shattered"]),
        ("Door or window", "Medium", ["door does not close", "window latch is broken", "door handle came off", "glass door hinge is loose"]),
        ("Furniture", "Medium", ["chair is broken and wobbly", "desk leg has snapped"]),
        ("Cosmetic", "Low", ["paint is peeling off", "small crack in a floor tile", "drawer is hard to open", "whiteboard is coming loose", "window blind is stuck"]),
    ],
}

# Everyday synonyms: (category, issue_type, priority, objects, faults) -> every object x fault
COMBOS = [
    ("Plumbing", "Water leak", "Medium", ["geyser", "water heater", "faucet", "tap", "water purifier", "pipe joint", "wash basin", "flush tank", "shower"], ["is leaking", "has a leak", "is losing water"]),
    ("Plumbing", "Blocked drain or toilet", "Medium", ["basin", "sink", "drain", "commode", "toilet", "urinal"], ["won't drain", "is choked", "is jammed", "will not flush"]),
    ("Plumbing", "No water supply", "High", ["taps", "washrooms", "pantry taps", "toilets"], ["have no water", "are running dry", "give no water at all"]),
    ("Plumbing", "Fixture fault", "Low", ["faucet", "tap", "shower head", "flush knob"], ["drips", "keeps dripping", "is a bit loose"]),
    ("Electrical", "Socket or switch fault", "Medium", ["plug", "socket", "switch", "plug point", "extension board", "fan regulator"], ["is dead", "does not work", "is faulty", "gives no power"]),
    ("Electrical", "Power outage", "Critical", ["whole wing", "entire floor", "whole building", "entire block"], ["has gone dark", "has no current", "has no electricity"]),
    ("Electrical", "Lighting fault", "Low", ["bulb", "tubelight", "lamp", "one LED panel"], ["is gone", "has fused", "is out"]),
    ("Electrical", "Lighting fault", "Medium", ["lights", "tubelights", "LED panels", "ceiling fans"], ["keep blinking", "are flickering", "are not turning on"]),
    ("HVAC", "AC failure", "High", ["aircon", "AC", "air conditioner", "cooling", "central AC"], ["has stopped", "is dead", "is not running", "died completely"]),
    ("HVAC", "Poor cooling or heating", "Medium", ["aircon", "AC", "split unit", "air conditioner"], ["barely cools", "is weak", "is hardly cooling"]),
    ("HVAC", "AC failure", "Critical", ["server room cooling unit", "server room aircon", "data centre AC"], ["died", "has stopped", "failed and it is getting hot"]),
    ("Fire & Safety", "Alarm or sprinkler fault", "High", ["fire alarm", "sprinkler", "smoke sensor", "fire hydrant"], ["did not ring", "is broken", "failed the test", "is disconnected"]),
    ("Security", "Intrusion or theft", "High", ["my phone", "my bag", "a monitor", "my wallet", "some equipment"], ["was stolen", "has gone missing from my desk", "was taken without permission"]),
    ("Security", "Access control fault", "Medium", ["my badge", "my ID card", "the fingerprint scanner", "the turnstile"], ["won't open the door", "is rejected", "is not being read"]),
    ("IT & Network", "Network outage", "High", ["our team", "our department", "this floor"], ["lost network connection", "cannot get online", "has no wifi"]),
    ("IT & Network", "AV or device fault", "Medium", ["projector", "monitor", "boardroom screen", "speaker system", "scanner"], ["shows nothing", "will not switch on", "has stopped working"]),
    ("Cleaning & Pest", "Pest", "High", ["a mouse", "a rat", "a snake"], ["is running near the food", "was seen near the lunch area", "is in the canteen"]),
    ("Cleaning & Pest", "Washroom hygiene", "Medium", ["loo", "restroom", "toilet area", "gents washroom", "ladies washroom"], ["is filthy", "is stinking", "is unclean and smelly"]),
    ("Cleaning & Pest", "Housekeeping", "Low", ["trash bins", "dustbins", "waste baskets", "recycling bins"], ["are overflowing", "need emptying", "were not cleared"]),
    ("Structural & Carpentry", "Furniture", "Medium", ["chair armrest", "chair wheel", "table", "cupboard door", "shelf"], ["is broken", "broke off", "has come apart"]),
    ("Structural & Carpentry", "Door or window", "Medium", ["cabin door", "window", "wooden door", "door lock handle"], ["won't shut", "is jammed", "does not latch"]),
    ("Structural & Carpentry", "Structural damage", "High", ["pillar", "wall", "beam", "staircase step"], ["has a huge crack", "is cracking badly", "has a spreading crack"]),
    ("Structural & Carpentry", "Cosmetic", "Low", ["wall paint", "plaster", "wallpaper", "skirting"], ["is flaking", "is chipped", "is coming off"]),
]

PREFIXES = ["", "", "", "hi, ", "hello team, ", "please note ", "just reporting that ", "FYI ", "urgent: ", "there is an issue, ", "can someone check, "]
PLACES = ["", "in the pantry", "on the 3rd floor", "in meeting room 2", "near reception", "in Block B", "in the parking area", "at the cafeteria", "in room 204", "on floor 5", "in the lobby", "near the staircase"]
SUFFIXES = ["", "", "", " please fix", " since this morning", " for the past hour", " kindly look into it", " thanks", " again"]


def typo(text, rng):
    """Swap two adjacent letters, as hurried users do."""
    if len(text) < 8:
        return text
    i = rng.randrange(1, len(text) - 2)
    return text[:i] + text[i + 1] + text[i] + text[i + 2:]


def generate(per_phrase=25, seed=42):
    rng = random.Random(seed)
    rows = []

    def add(phrase, category, issue_type, priority, copies):
        for _ in range(copies):
            text = f"{rng.choice(PREFIXES)}{phrase} {rng.choice(PLACES)}".strip() + rng.choice(SUFFIXES)
            if rng.random() < 0.15:
                text = typo(text, rng)
            rows.append({"text": text, "category": category, "issue_type": issue_type, "priority": priority})

    for category, groups in PHRASES.items():
        for issue_type, priority, phrases in groups:
            for phrase in phrases:
                add(phrase, category, issue_type, priority, per_phrase)
    for category, issue_type, priority, objects, faults in COMBOS:
        for obj in objects:
            for fault in faults:
                add(f"{obj} {fault}", category, issue_type, priority, 4)
    rng.shuffle(rows)
    return rows


if __name__ == "__main__":
    out = Path(__file__).resolve().parents[1] / "data" / "incidents_train.csv"
    rows = generate()
    with out.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["text", "category", "issue_type", "priority"])
        writer.writeheader()
        writer.writerows(rows)
    print(f"Wrote {len(rows)} rows to {out}")
