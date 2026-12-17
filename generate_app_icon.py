from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageChops
import math
import os


# --- DESIGN SYSTEM TOKENS ---
BRAND_PRIMARY = (255, 59, 92)        # #ff3b5c Crimson / Rose Red
BRAND_HOVER = (255, 92, 119)         # #ff5c77 Lighter Coral Red
BRAND_SECONDARY = (255, 138, 0)      # #ff8a00 Gaming Ember Orange
GRADIENT_END = (255, 122, 24)        # #ff7a18 Gradient End

BG_HERO_TOP = (16, 16, 21)           # #101015
BG_PAGE = (9, 9, 11)                 # #09090b Obsidian Black
BG_SURFACE = (18, 18, 22)            # #121216 Card / Panel Surface
BG_HUD_STAT = (24, 24, 31)           # #18181f HUD Stat Surface

TEXT_PRIMARY = (250, 250, 250, 255)  # #fafafa
BORDER_SUBTLE = (255, 255, 255, 22)  # rgba(255, 255, 255, 0.08)
BORDER_STRONG = (255, 59, 92, 110)   # rgba(255, 59, 92, 0.43)


def get_ui_font(size):
    font_names = ["segoeuib.ttf", "segoeui.ttf", "arialbd.ttf", "arial.ttf"]
    for font_name in font_names:
        try:
            return ImageFont.truetype(font_name, size)
        except IOError:
            continue
    return ImageFont.load_default()


def _lerp_color(c1, c2, t):
    t = max(0.0, min(1.0, t))
    return tuple(int(c1[i] + (c2[i] - c1[i]) * t) for i in range(len(c1)))


def _create_linear_gradient(size, c_start, c_end, angle_135=False):
    grad = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    px = grad.load()
    denom = float((size - 1) * 2 if angle_135 else (size - 1))
    for y in range(size):
        for x in range(size):
            t = (x + y) / denom if angle_135 else y / denom
            r, g, b = _lerp_color(c_start, c_end, t)
            px[x, y] = (r, g, b, 255)
    return grad


def _create_radial_glow(size, center, radius, rgb, max_alpha):
    layer = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    cx, cy = center
    ImageDraw.Draw(layer).ellipse(
        (cx - radius, cy - radius, cx + radius, cy + radius),
        fill=(*rgb, max_alpha),
    )
    return layer.filter(ImageFilter.GaussianBlur(radius * 0.45))


def create_app_icon():
    # Render at 512x512 for crisp supersampling across all ICO sizes
    size = 512
    image = Image.new("RGBA", (size, size), (0, 0, 0, 0))

    card_margin = 40
    card_rect = (card_margin, card_margin, size - card_margin, size - card_margin)
    card_radius = 108

    # 1. Outer ambient glow (Crimson -> Ember Orange)
    glow_mask = Image.new("L", (size, size), 0)
    ImageDraw.Draw(glow_mask).rounded_rectangle(
        (card_margin - 4, card_margin - 4, size - card_margin + 4, size - card_margin + 4),
        radius=card_radius + 4,
        outline=255,
        width=22,
    )
    glow_mask = glow_mask.filter(ImageFilter.GaussianBlur(14))
    glow_grad = _create_linear_gradient(size, BRAND_PRIMARY, BRAND_SECONDARY, angle_135=True)
    glow_grad.putalpha(ImageChops.multiply(glow_grad.getchannel("A"), glow_mask))
    r, g, b, a = glow_grad.split()
    glow_grad = Image.merge("RGBA", (r, g, b, a.point(lambda p: int(p * 0.65))))
    image.alpha_composite(glow_grad)

    # 2. Obsidian Card Surface (#101015 -> #09090b) with ambient radials
    card_mask = Image.new("L", (size, size), 0)
    ImageDraw.Draw(card_mask).rounded_rectangle(card_rect, radius=card_radius, fill=255)

    card_bg = _create_linear_gradient(size, BG_HERO_TOP, BG_PAGE, angle_135=False)
    card_bg = Image.alpha_composite(card_bg, _create_radial_glow(size, (135, 130), 220, BRAND_PRIMARY, 60))
    card_bg = Image.alpha_composite(card_bg, _create_radial_glow(size, (380, 390), 220, BRAND_SECONDARY, 46))
    card_bg.putalpha(card_mask)
    image.alpha_composite(card_bg)

    # 3. 135-deg Gradient Border (#ff3b5c -> #ff7a18)
    border_width = 14
    border_mask = Image.new("L", (size, size), 0)
    ImageDraw.Draw(border_mask).rounded_rectangle(
        card_rect, radius=card_radius, outline=255, width=border_width
    )
    border_grad = _create_linear_gradient(size, BRAND_PRIMARY, GRADIENT_END, angle_135=True)
    border_grad.putalpha(border_mask)
    image.alpha_composite(border_grad)

    # Inner hairline (--border-subtle)
    inner_layer = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    inner_margin = card_margin + border_width
    ImageDraw.Draw(inner_layer).rounded_rectangle(
        (inner_margin, inner_margin, size - inner_margin, size - inner_margin),
        radius=card_radius - border_width,
        outline=BORDER_SUBTLE,
        width=2,
    )
    image.alpha_composite(inner_layer)

    # 4. Precision HUD Refresh Gauge Arc (270-deg sweep)
    cx, cy = size // 2, size // 2 + 4
    arc_r = 146
    arc_box = (cx - arc_r, cy - arc_r, cx + arc_r, cy + arc_r)

    # Background track ring
    track_layer = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    ImageDraw.Draw(track_layer).arc(
        arc_box, start=135, end=45, fill=(255, 255, 255, 24), width=18
    )
    image.alpha_composite(track_layer)

    # Active glowing gradient arc (135 deg -> 20 deg)
    arc_mask = Image.new("L", (size, size), 0)
    ImageDraw.Draw(arc_mask).arc(arc_box, start=135, end=15, fill=255, width=20)

    arc_glow_mask = arc_mask.filter(ImageFilter.GaussianBlur(8))
    arc_glow = _create_linear_gradient(size, BRAND_PRIMARY, BRAND_SECONDARY, angle_135=True)
    arc_glow.putalpha(ImageChops.multiply(arc_glow.getchannel("A"), arc_glow_mask))
    image.alpha_composite(arc_glow)

    arc_fill = _create_linear_gradient(size, BRAND_PRIMARY, GRADIENT_END, angle_135=True)
    arc_fill.putalpha(arc_mask)
    image.alpha_composite(arc_fill)

    # Subtle HUD tick marks along the outer ring
    tick_layer = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    tick_draw = ImageDraw.Draw(tick_layer)
    for deg in range(135, 406, 30):
        rad = math.radians(deg)
        r1, r2 = arc_r + 18, arc_r + 27
        x1, y1 = cx + math.cos(rad) * r1, cy + math.sin(rad) * r1
        x2, y2 = cx + math.cos(rad) * r2, cy + math.sin(rad) * r2
        tick_color = (*BRAND_PRIMARY, 200) if deg <= 315 else (161, 161, 170, 110)
        tick_draw.line((x1, y1, x2, y2), fill=tick_color, width=5)
    image.alpha_composite(tick_layer)

    # 5. Center "Hz" Typography
    text_layer = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    text_draw = ImageDraw.Draw(text_layer)
    font = get_ui_font(150)

    # Measure full "Hz" for centering
    text_str = "Hz"
    l, t, r_box, b_box = text_draw.textbbox((0, 0), text_str, font=font)
    w, h = r_box - l, b_box - t
    x = cx - w / 2 - l
    y = cy - h / 2 - t - 4

    # Shadow + "H" in #fafafa, "z" in #ff3b5c -> #ff8a00 accent
    text_draw.text((x + 4, y + 6), text_str, fill=(6, 6, 8, 220), font=font)
    h_w = text_draw.textlength("H", font=font)
    text_draw.text((x, y), "H", fill=TEXT_PRIMARY, font=font)
    text_draw.text((x + h_w, y), "z", fill=(*BRAND_PRIMARY, 255), font=font)
    image.alpha_composite(text_layer)

    # 6. Bottom Live Pill & Glow (.gaming-live-tag)
    pill_w, pill_h = 68, 12
    px1 = cx - pill_w // 2
    py1 = cy + arc_r - 12

    pill_glow = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    ImageDraw.Draw(pill_glow).rounded_rectangle(
        (px1 - 4, py1 - 4, px1 + pill_w + 4, py1 + pill_h + 4),
        radius=8,
        fill=(*BRAND_PRIMARY, 210),
    )
    image.alpha_composite(pill_glow.filter(ImageFilter.GaussianBlur(8)))

    pill_mask = Image.new("L", (size, size), 0)
    ImageDraw.Draw(pill_mask).rounded_rectangle(
        (px1, py1, px1 + pill_w, py1 + pill_h), radius=6, fill=255
    )
    pill_fill = _create_linear_gradient(size, BRAND_PRIMARY, BRAND_SECONDARY, angle_135=True)
    pill_fill.putalpha(pill_mask)
    image.alpha_composite(pill_fill)

    return image


if __name__ == "__main__":
    base_dir = os.path.dirname(os.path.abspath(__file__))
    icon_img = create_app_icon()

    png_path = os.path.join(base_dir, "icon_design.png")
    ico_path = os.path.join(base_dir, "icon.ico")

    icon_img.resize((256, 256), Image.Resampling.LANCZOS).save(png_path)
    icon_img.save(
        ico_path,
        format="ICO",
        sizes=[(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)],
    )
    print(f"Redesigned icon saved to {png_path} and {ico_path}")
