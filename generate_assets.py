"""Generate simple placeholder art for Starfall Frontier v2.
Run with: python generate_assets.py
"""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter

BASE = Path(__file__).resolve().parent / "assets"

COLORS = {
    "blue": (76, 145, 255, 255), "cyan": (75, 210, 255, 255), "red": (255, 76, 70, 255),
    "orange": (255, 145, 54, 255), "yellow": (255, 223, 99, 255), "purple": (176, 104, 255, 255),
    "teal": (84, 255, 214, 255), "gray": (150, 160, 180, 255), "dark": (35, 42, 58, 255)
}

def ensure():
    for sub in ["ships", "enemies", "environment", "projectiles", "ui", "effects"]:
        (BASE / sub).mkdir(parents=True, exist_ok=True)

def glow(img, color):
    alpha = img.split()[-1]
    g = Image.new("RGBA", img.size, color)
    g.putalpha(alpha.filter(ImageFilter.GaussianBlur(5)))
    return Image.alpha_composite(g, img)

def ship(path, primary, secondary=(230,240,255,255), enemy=False, wide=False, boss=False):
    size = 96 if boss else 80
    img = Image.new("RGBA", (size, size), (0,0,0,0))
    d = ImageDraw.Draw(img)
    cx = size//2
    if boss:
        pts = [(cx,5),(size-8,40),(size-16,size-7),(cx,size-24),(16,size-7),(8,40)]
    elif wide:
        pts = [(cx,6),(size-8,46),(cx+14,size-12),(cx,size-24),(cx-14,size-12),(8,46)]
    else:
        pts = [(cx,4),(size-10,size-8),(cx,size-23),(10,size-8)]
    d.polygon(pts, fill=(40,45,58,255), outline=primary)
    d.line([(cx,8),(cx,size-25)], fill=secondary, width=2)
    d.polygon([(cx-12, size-30), (cx+12, size-30), (cx, size-14)], fill=primary)
    d.ellipse((cx-7, size//2-6, cx+7, size//2+8), outline=secondary, width=2)
    if enemy:
        d.line([(14, size-12), (cx-6, size-34)], fill=primary, width=2)
        d.line([(size-14, size-12), (cx+6, size-34)], fill=primary, width=2)
    img = glow(img, primary[:3]+(80,))
    img.save(path)

def asteroid(path, ore=False):
    img = Image.new("RGBA", (96,96), (0,0,0,0))
    d = ImageDraw.Draw(img)
    pts = [(18,20),(42,9),(72,19),(86,47),(70,79),(38,86),(12,64)]
    color = (120,112,105,255) if not ore else (150,105,55,255)
    d.polygon(pts, fill=color, outline=(210,210,210,200))
    d.line([(25,34),(48,25),(73,45),(55,70),(25,62)], fill=(80,75,72,180), width=2)
    if ore:
        for box in [(32,28,43,39),(57,43,70,55),(38,62,49,73)]:
            d.ellipse(box, fill=COLORS["orange"])
    img.save(path)

def station(path):
    img = Image.new("RGBA", (160,160), (0,0,0,0)); d=ImageDraw.Draw(img); c=80
    d.ellipse((42,42,118,118), fill=(38,52,72,255), outline=COLORS["cyan"], width=3)
    d.rectangle((70,8,90,152), fill=(50,65,88,255), outline=COLORS["cyan"])
    d.rectangle((8,70,152,90), fill=(50,65,88,255), outline=COLORS["cyan"])
    d.ellipse((62,62,98,98), fill=(12,18,30,255), outline=(230,240,255,255), width=2)
    for a in [(20,20,42,42),(118,20,140,42),(20,118,42,140),(118,118,140,140)]: d.rectangle(a, fill=(20,30,50,255), outline=COLORS["blue"])
    glow(img, COLORS["cyan"][:3]+(60,)).save(path)

def wreck(path):
    img = Image.new("RGBA", (120,90), (0,0,0,0)); d=ImageDraw.Draw(img)
    d.polygon([(10,50),(55,15),(110,42),(80,75),(35,66)], fill=(84,88,98,255), outline=(170,180,190,255))
    d.line([(20,54),(50,44),(70,22),(88,44),(103,46)], fill=COLORS["orange"], width=2)
    d.rectangle((45,47,82,58), fill=(40,45,58,255), outline=COLORS["red"])
    img.save(path)

def cache(path):
    img = Image.new("RGBA", (80,80), (0,0,0,0)); d=ImageDraw.Draw(img)
    d.rectangle((16,24,64,58), fill=(80,65,35,255), outline=COLORS["yellow"], width=3)
    d.line((16,38,64,38), fill=(255,240,140,255), width=2)
    d.rectangle((35,35,45,47), fill=(20,20,20,255), outline=(255,255,255,180))
    glow(img, COLORS["yellow"][:3]+(70,)).save(path)

def ruin(path):
    img = Image.new("RGBA", (110,110), (0,0,0,0)); d=ImageDraw.Draw(img); c=55
    d.polygon([(c,4),(96,c),(c,106),(14,c)], fill=(25,60,62,255), outline=COLORS["teal"], width=3)
    d.polygon([(c,25),(76,c),(c,85),(34,c)], outline=COLORS["purple"], width=3)
    d.ellipse((44,44,66,66), fill=(8,18,25,255), outline=COLORS["teal"], width=3)
    glow(img, COLORS["teal"][:3]+(70,)).save(path)

def beacon(path):
    img = Image.new("RGBA", (90,90), (0,0,0,0)); d=ImageDraw.Draw(img); c=45
    d.line((c,12,c,78), fill=COLORS["teal"], width=4)
    d.ellipse((28,28,62,62), outline=COLORS["teal"], width=3)
    d.ellipse((38,38,52,52), fill=COLORS["cyan"])
    glow(img, COLORS["teal"][:3]+(70,)).save(path)

def nebula(path):
    img = Image.new("RGBA", (190,150), (0,0,0,0)); d=ImageDraw.Draw(img)
    for i, box in enumerate([(12,32,95,110),(58,18,160,118),(95,45,185,138)]):
        d.ellipse(box, fill=(120,50,190,35+i*25), outline=(176,104,255,60))
    img = img.filter(ImageFilter.GaussianBlur(4))
    img.save(path)

def projectile(path, color):
    img = Image.new("RGBA", (32,32), (0,0,0,0)); d=ImageDraw.Draw(img)
    d.line((4,16,28,16), fill=color, width=4)
    d.ellipse((13,13,19,19), fill=(255,255,255,255))
    glow(img, color[:3]+(100,)).save(path)

def main():
    ensure()
    ships = {
        "rustwing.png": COLORS["blue"], "viper.png": COLORS["cyan"], "mule.png": COLORS["yellow"],
        "bulwark.png": COLORS["orange"], "horizon.png": COLORS["teal"]
    }
    for name, color in ships.items(): ship(BASE/"ships"/name, color, wide=name in ("mule.png", "bulwark.png"))
    enemies = {
        "raider_scout.png": COLORS["red"], "raider_gunship.png": COLORS["orange"], "missile_boat.png": COLORS["red"],
        "mining_drone.png": COLORS["yellow"], "cutter_drone.png": COLORS["yellow"], "drone_controller.png": COLORS["yellow"],
        "cult_interceptor.png": COLORS["purple"], "cult_beamship.png": COLORS["purple"], "cult_minelayer.png": COLORS["purple"],
        "sentinel_probe.png": COLORS["teal"], "sentinel_guardian.png": COLORS["teal"],
    }
    for name, color in enemies.items(): ship(BASE/"enemies"/name, color, enemy=True, wide="gunship" in name or "guardian" in name)
    for name, color in {"grim_voss.png": COLORS["red"], "excavator_prime.png": COLORS["yellow"], "hollow_prophet.png": COLORS["purple"], "warden_axiom.png": COLORS["teal"]}.items():
        ship(BASE/"enemies"/name, color, enemy=True, boss=True)
    asteroid(BASE/"environment"/"asteroid.png"); asteroid(BASE/"environment"/"ore_asteroid.png", True)
    station(BASE/"environment"/"station.png"); wreck(BASE/"environment"/"wreck.png"); cache(BASE/"environment"/"cache.png")
    ruin(BASE/"environment"/"alien_ruin.png"); beacon(BASE/"environment"/"beacon.png"); nebula(BASE/"environment"/"nebula.png")
    for name, color in {"laser.png": COLORS["cyan"], "kinetic.png": COLORS["orange"], "missile.png": COLORS["red"], "plasma.png": COLORS["purple"], "rail.png": COLORS["yellow"], "void.png": COLORS["teal"]}.items(): projectile(BASE/"projectiles"/name, color)
    for name, color in {"hull.png": COLORS["red"], "shield.png": COLORS["cyan"], "energy.png": COLORS["blue"], "cargo.png": COLORS["yellow"], "research.png": COLORS["purple"]}.items():
        img=Image.new("RGBA",(48,48),(0,0,0,0)); d=ImageDraw.Draw(img); d.ellipse((7,7,41,41), fill=(25,35,55,255), outline=color, width=3); d.rectangle((21,13,27,35), fill=color); img.save(BASE/"ui"/name)
    print("Generated Starfall Frontier v2 assets.")

if __name__ == "__main__": main()
