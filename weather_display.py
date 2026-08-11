#!/usr/bin/env python3
"""
Pokédex Weather Station — OLED Display
"Wild WEATHER appeared!" — Pokémon-themed weather display.
"""

import time
import json
import math
import random
import urllib.request
from luma.core.interface.serial import i2c
from luma.oled.device import ssd1306
from luma.core.render import canvas
from PIL import Image, ImageDraw, ImageFont

# --- Config ---
API_URL = "http://192.168.1.49:8096/api/current"
REFRESH_INTERVAL = 30
SCREEN_CYCLE_TIME = 5
I2C_PORT = 1
I2C_ADDRESS = 0x3C
WIDTH = 128
HEIGHT = 64

# --- Display setup ---
serial = i2c(port=I2C_PORT, address=I2C_ADDRESS)
device = ssd1306(serial)

# --- Fonts ---
try:
    font_big = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 22)
    font_med = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 14)
    font_sm = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 11)
    font_xs = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 9)
except OSError:
    font_big = font_med = font_sm = font_xs = ImageFont.load_default()


# ========== PIXEL ART (16x16) ==========

def draw_pokeball(draw, x, y, size=16):
    """Pokéball icon"""
    r = size // 2
    cx, cy = x + r, y + r
    # Outer circle
    draw.ellipse([x, y, x+size-1, y+size-1], outline="white")
    # Center line
    draw.line([(x, cy), (x+size-1, cy)], fill="white")
    # Center button
    draw.ellipse([cx-2, cy-2, cx+2, cy+2], outline="white", fill="white")
    # Top half fill (white = filled on OLED)
    # Just the outline is enough for monochrome


def draw_pokeball_open(draw, x, y, size=16):
    """Open Pokéball — catching animation"""
    r = size // 2
    cx, cy = x + r, y + r
    # Bottom half
    draw.arc([x, y, x+size-1, y+size-1], 10, 170, fill="white")
    # Top half raised
    draw.arc([x, y-3, x+size-1, y+size-4], 190, 350, fill="white")
    # Sparkles
    draw.point((x+2, y+1), fill="white")
    draw.point((x+size-3, y+1), fill="white")
    draw.point((cx, y-2), fill="white")


def draw_pikachu(draw, x, y):
    """16x16 Pikachu silhouette"""
    # Ears
    draw.line([(x+3, y), (x+4, y+3)], fill="white")
    draw.line([(x+4, y), (x+4, y+3)], fill="white")
    draw.line([(x+11, y), (x+10, y+3)], fill="white")
    draw.line([(x+10, y), (x+10, y+3)], fill="white")
    # Head
    draw.ellipse([x+3, y+3, x+11, y+9], outline="white", fill="white")
    # Eyes
    draw.point((x+5, y+5), fill="black")
    draw.point((x+9, y+5), fill="black")
    # Cheeks
    draw.point((x+4, y+7), fill="black")
    draw.point((x+10, y+7), fill="black")
    # Body
    draw.rectangle([x+4, y+9, x+10, y+13], outline="white", fill="white")
    # Tail (lightning bolt)
    draw.line([(x+11, y+7), (x+14, y+5)], fill="white")
    draw.line([(x+14, y+5), (x+12, y+3)], fill="white")
    draw.line([(x+12, y+3), (x+15, y+1)], fill="white")


def draw_castform_sun(draw, x, y):
    """Castform (sunny form) silhouette — the weather Pokémon"""
    # Head/body (cloud-like)
    draw.ellipse([x+4, y+4, x+11, y+11], outline="white", fill="white")
    # Sun rays
    for angle in range(0, 360, 45):
        rad = math.radians(angle)
        rx = int(x + 7 + 7 * math.cos(rad))
        ry = int(y + 7 + 7 * math.sin(rad))
        draw.point((rx, ry), fill="white")
    # Face
    draw.point((x+6, y+6), fill="black")
    draw.point((x+9, y+6), fill="black")
    draw.line([(x+6, y+9), (x+9, y+9)], fill="black")


def draw_castform_rain(draw, x, y):
    """Castform (rainy form)"""
    # Raindrop body
    draw.polygon([(x+7, y+1), (x+3, y+7), (x+4, y+11),
                   (x+7, y+13), (x+10, y+11), (x+11, y+7)], outline="white", fill="white")
    # Face
    draw.point((x+6, y+7), fill="black")
    draw.point((x+9, y+7), fill="black")
    draw.line([(x+6, y+9), (x+8, y+10)], fill="black")


def draw_pidgey(draw, x, y):
    """Pidgey silhouette — for wind"""
    # Body
    draw.ellipse([x+4, y+6, x+11, y+12], outline="white", fill="white")
    # Head
    draw.ellipse([x+7, y+3, x+13, y+8], outline="white", fill="white")
    # Beak
    draw.line([(x+13, y+5), (x+15, y+6)], fill="white")
    # Eye
    draw.point((x+10, y+5), fill="black")
    # Wing
    draw.line([(x+4, y+7), (x+1, y+4)], fill="white")
    draw.line([(x+1, y+4), (x+3, y+5)], fill="white")
    # Tail
    draw.line([(x+4, y+10), (x+1, y+9)], fill="white")
    draw.line([(x+4, y+11), (x+1, y+11)], fill="white")


def draw_voltorb(draw, x, y):
    """Voltorb — for pressure (it's round like a barometer)"""
    draw.ellipse([x+1, y+1, x+14, y+14], outline="white")
    draw.line([(x+1, y+7), (x+14, y+7)], fill="white")
    # Top half filled
    draw.arc([x+1, y+1, x+14, y+14], 180, 360, fill="white")
    for row in range(y+2, y+7):
        for col in range(x+2, x+14):
            if (col - x - 7)**2 + (row - y - 7)**2 <= 36:
                draw.point((col, row), fill="white")
    # Eyes
    draw.point((x+5, y+5), fill="black")
    draw.point((x+10, y+5), fill="black")


# ========== HP BAR ==========

def draw_hp_bar(draw, x, y, value, max_val, width=60):
    """Pokémon-style HP bar"""
    draw.text((x, y), "HP", font=font_xs, fill="white")
    bar_x = x + 14
    draw.rectangle([bar_x, y+1, bar_x+width, y+6], outline="white")
    fill_w = int((value / max_val) * (width - 2)) if max_val > 0 else 0
    fill_w = max(0, min(fill_w, width - 2))
    if fill_w > 0:
        draw.rectangle([bar_x+1, y+2, bar_x+1+fill_w, y+5], fill="white")


# ========== POKÉDEX HEADER ==========

def draw_pokedex_header(draw, title, entry_no=None):
    """Pokédex-style header with entry number"""
    # Top bar
    draw.rectangle([0, 0, WIDTH-1, 13], fill="white")
    draw_pokeball(draw, 1, -1, 14)
    draw.text((16, 1), title, font=font_sm, fill="black")
    if entry_no:
        draw.text((100, 1), f"#{entry_no:03d}", font=font_xs, fill="black")


# ========== WEATHER FLAVOR TEXT ==========

def get_temp_pokemon(temp_f):
    """Return a Pokémon-style description based on temp"""
    if temp_f >= 95:
        return "SUPER EFFECTIVE!", "It's blazing!"
    elif temp_f >= 85:
        return "It's hot!", "Fire type weather"
    elif temp_f >= 70:
        return "It's comfy!", "Normal type day"
    elif temp_f >= 50:
        return "It's cool!", "Water type chill"
    elif temp_f >= 32:
        return "It's cold!", "Ice type weather"
    else:
        return "FROZEN SOLID!", "Blizzard warning"


def get_wind_flavor(speed):
    if speed >= 30:
        return "GUST used HURRICANE!"
    elif speed >= 15:
        return "Strong GUST attack!"
    elif speed >= 5:
        return "Light BREEZE used!"
    else:
        return "Wind is resting..."


def get_dew_status(dew_f):
    if dew_f >= 75:
        return "OPPRESSIVE"
    elif dew_f >= 65:
        return "MUGGY"
    elif dew_f >= 55:
        return "COMFORTABLE"
    else:
        return "DRY"


# ========== BOOT ANIMATION ==========

def boot_animation():
    """Pokéball catch animation on startup"""
    # Phase 1: Pokéball falls from top
    for y in range(-20, 22, 3):
        with canvas(device) as draw:
            draw_pokeball(draw, 56, y, 16)
        time.sleep(0.04)

    # Phase 2: Pokéball shakes (3 times like the games)
    for shake in range(3):
        for offset in [3, 0, -3, 0]:
            with canvas(device) as draw:
                draw_pokeball(draw, 56 + offset, 22, 16)
                # Stars/sparkles
                if offset != 0:
                    draw.text((40, 42), "·  ·  ·", font=font_sm, fill="white")
            time.sleep(0.12)
        time.sleep(0.3)

    # Phase 3: Caught!
    with canvas(device) as draw:
        draw_pokeball(draw, 56, 22, 16)
        draw.text((44, 42), "✦ click ✦", font=font_xs, fill="white")
    time.sleep(0.5)

    # Phase 4: "Gotcha!" text
    for i in range(20):
        with canvas(device) as draw:
            draw.text((14, 8), "Gotcha!", font=font_big, fill="white")
            draw.text((10, 36), "WEATHER was caught!", font=font_xs, fill="white")
            draw_pikachu(draw, 6, 46)
            draw.text((26, 50), "Pokédex loading...", font=font_xs, fill="white")
            # Sparkle animation
            if i % 3 == 0:
                sx, sy = random.randint(0, WIDTH-1), random.randint(0, HEIGHT-1)
                draw.point((sx, sy), fill="white")
        time.sleep(0.08)

    time.sleep(0.5)


# ========== SCREEN RENDERERS ==========

def screen_temp(draw, data):
    """Temperature — Pokédex entry #001"""
    temp = data.get("temperature_f", 0)
    feels = data.get("feels_like_f", 0)
    humid = data.get("humidity", 0)
    _, flavor = get_temp_pokemon(temp)

    draw_pokedex_header(draw, "TEMPERATURE", 1)
    draw_castform_sun(draw, 2, 17)
    draw.text((22, 16), f"{temp:.0f}°F", font=font_big, fill="white")

    draw.text((2, 42), f"Feels {feels:.0f}°F", font=font_sm, fill="white")
    # Humidity HP bar
    draw_hp_bar(draw, 2, 55, humid, 100, 50)
    draw.text((70, 55), f"{humid}%", font=font_xs, fill="white")


def screen_dew_wind(draw, data):
    """Dew Point & Wind — Pokédex entry #002"""
    dew = data.get("dewpoint_f", 0)
    wspd = data.get("wind_speed_mph", 0)
    wgust = data.get("wind_gust_mph", 0)
    wdir = data.get("wind_dir", 0)
    wcard = data.get("wind_dir_cardinal", "N/A")
    dew_status = get_dew_status(dew)

    draw_pokedex_header(draw, "DEW PT & WIND", 2)

    # Dew point
    draw_castform_rain(draw, 2, 16)
    draw.text((20, 17), f"Dew {dew:.0f}°F", font=font_med, fill="white")
    draw.text((95, 19), dew_status, font=font_xs, fill="white")

    # Divider
    draw.line([(0, 33), (WIDTH-1, 33)], fill="white")

    # Wind
    draw_pidgey(draw, 2, 36)
    draw.text((20, 36), f"{wspd:.1f} mph {wcard}", font=font_sm, fill="white")
    wind_flavor = get_wind_flavor(wspd)
    draw.text((2, 53), wind_flavor, font=font_xs, fill="white")


def screen_rain(draw, data):
    """Rain & Pressure — Pokédex entry #003"""
    press = data.get("pressure_rel_inhg", 0)
    rain_rate = data.get("rain_rate_inhr", 0)
    rain_day = data.get("daily_rain_in", 0)
    rain_week = data.get("weekly_rain_in", 0)
    rain_month = data.get("monthly_rain_in", 0)

    draw_pokedex_header(draw, "RAIN & PRESSURE", 3)

    # Pressure with Voltorb
    draw_voltorb(draw, 2, 16)
    draw.text((20, 17), f'{press:.2f}" Hg', font=font_med, fill="white")

    # Rain
    draw.line([(0, 33), (WIDTH-1, 33)], fill="white")
    draw_castform_rain(draw, 2, 36)

    if rain_rate > 0:
        draw.text((20, 36), f"RAIN used DRIZZLE!", font=font_xs, fill="white")
    else:
        draw.text((20, 36), "No rain right now", font=font_xs, fill="white")

    draw.text((2, 51), f"Today:{rain_day:.1f}\"", font=font_xs, fill="white")
    draw.text((52, 51), f"Wk:{rain_week:.1f}\"", font=font_xs, fill="white")
    draw.text((92, 51), f"Mo:{rain_month:.0f}\"", font=font_xs, fill="white")


def screen_solar_indoor(draw, data):
    """Solar & Indoor — Pokédex entry #004"""
    uv = data.get("uv_index", 0)
    solar = data.get("solar_radiation", 0)
    indoor_t = data.get("indoor_temp_f", 0)
    indoor_h = data.get("indoor_humidity", 0)

    draw_pokedex_header(draw, "SOLAR & INDOOR", 4)

    # UV with sun Castform
    draw_castform_sun(draw, 2, 16)
    draw.text((20, 17), f"UV {uv:.0f}", font=font_med, fill="white")
    draw_hp_bar(draw, 60, 20, uv, 11, 40)

    draw.text((20, 31), f"{solar:.0f} W/m²", font=font_xs, fill="white")

    # Indoor with Pikachu
    draw.line([(0, 42), (WIDTH-1, 42)], fill="white")
    draw_pikachu(draw, 2, 45)
    draw.text((20, 45), f"{indoor_t:.0f}°F", font=font_med, fill="white")
    draw.text((70, 47), f"{indoor_h}% RH", font=font_xs, fill="white")


def screen_summary(draw, data):
    """Battle summary screen — Pokédex entry #005"""
    temp = data.get("temperature_f", 0)
    humid = data.get("humidity", 0)
    dew = data.get("dewpoint_f", 0)
    wspd = data.get("wind_speed_mph", 0)
    press = data.get("pressure_rel_inhg", 0)
    rain_day = data.get("daily_rain_in", 0)

    status, _ = get_temp_pokemon(temp)

    draw_pokedex_header(draw, "WILD WEATHER", 5)

    draw_pokeball(draw, 2, 17, 12)
    draw.text((16, 16), f"{temp:.0f}°F", font=font_med, fill="white")
    draw.text((60, 18), status, font=font_xs, fill="white")

    draw.line([(0, 31), (WIDTH-1, 31)], fill="white")

    # Stats grid
    draw.text((2, 33), f"HUM  {humid}%", font=font_xs, fill="white")
    draw.text((65, 33), f"DEW  {dew:.0f}°F", font=font_xs, fill="white")
    draw.text((2, 43), f"WND  {wspd:.1f}mph", font=font_xs, fill="white")
    draw.text((65, 43), f'PRS  {press:.1f}"', font=font_xs, fill="white")
    draw.text((2, 53), f"RAIN {rain_day:.2f}\"", font=font_xs, fill="white")

    # Mini pokeball decorations
    draw.ellipse([115, 54, 121, 60], outline="white")
    draw.line([(115, 57), (121, 57)], fill="white")


# ========== DATA FETCH ==========

def fetch_weather():
    try:
        req = urllib.request.Request(API_URL, headers={"User-Agent": "pi-pokedex"})
        with urllib.request.urlopen(req, timeout=10) as resp:
            return json.loads(resp.read().decode())
    except Exception as e:
        print(f"API error: {e}")
        return None


def screen_error(draw, data):
    draw_pokedex_header(draw, "ERROR", 0)
    draw_pokeball_open(draw, 52, 18, 20)
    draw.text((18, 42), "WEATHER fled!", font=font_sm, fill="white")


# ========== MAIN ==========

def main():
    screens = [screen_temp, screen_dew_wind, screen_rain, screen_solar_indoor, screen_summary]
    screen_idx = 0
    data = None
    last_fetch = 0

    print("Pokédex Weather Station starting...")
    boot_animation()
    print("Boot animation complete — cycling screens")

    while True:
        now = time.time()

        if data is None or (now - last_fetch) >= REFRESH_INTERVAL:
            data = fetch_weather()
            last_fetch = now
            if data:
                status, _ = get_temp_pokemon(data.get("temperature_f", 0))
                print(f"[{time.strftime('%H:%M:%S')}] {data.get('temperature_f', '?')}°F "
                      f"| {data.get('humidity', '?')}% | {status}")

        with canvas(device) as draw:
            if data:
                screens[screen_idx](draw, data)
            else:
                screen_error(draw, {})

        time.sleep(SCREEN_CYCLE_TIME)
        screen_idx = (screen_idx + 1) % len(screens)


if __name__ == "__main__":
    main()
