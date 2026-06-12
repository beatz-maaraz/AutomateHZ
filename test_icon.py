from PIL import Image, ImageDraw, ImageFont, ImageFilter
import os

def get_ui_font(size):
    font_names = ["segoeui.ttf", "segoeuib.ttf", "arial.ttf"]
    for font_name in font_names:
        try:
            return ImageFont.truetype(font_name, size)
        except IOError:
            continue
    return ImageFont.load_default()

def create_dynamic_icon(hz, is_plugged_in):
    # Create 64x64 transparent canvas
    # Using 128x128 for high-quality supersampling down to 64x64 (standard for premium icons)
    base_size = 128
    image = Image.new('RGBA', (base_size, base_size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    
    # 1. Background squircle path
    # Draw a rounded rectangle with gradient border
    # Colors:
    # Plugged (Neon Cyan/Blue gradient): (0, 240, 255) to (0, 100, 255)
    # Battery (Emerald Green/Teal): (16, 185, 129) to (4, 120, 87)
    if is_plugged_in:
        border_start = (0, 240, 255, 255)
        border_end = (0, 100, 255, 255)
        indicator_color = (0, 255, 150, 255) # glowing charging green dot
    else:
        border_start = (16, 185, 129, 255)
        border_end = (4, 120, 87, 255)
        indicator_color = (245, 158, 11, 255) # orange low power warning dot
        
    bg_color = (15, 23, 42, 240) # Deep dark slate, slightly transparent
    
    # Draw shadow / outer glow
    glow_image = Image.new('RGBA', (base_size, base_size), (0, 0, 0, 0))
    glow_draw = ImageDraw.Draw(glow_image)
    glow_draw.rounded_rectangle(
        (10, 10, base_size - 10, base_size - 10),
        radius=28,
        fill=None,
        outline=border_start,
        width=8
    )
    glow_image = glow_image.filter(ImageFilter.GaussianBlur(4))
    image.alpha_composite(glow_image)
    
    # Draw main background
    draw.rounded_rectangle(
        (12, 12, base_size - 12, base_size - 12),
        radius=26,
        fill=bg_color,
        outline=None
    )
    
    # Draw gradient border manually
    # Draw 4 arcs/lines with the gradient colors
    border_width = 5
    for i in range(border_width):
        draw.rounded_rectangle(
            (12 + i, 12 + i, base_size - 12 - i, base_size - 12 - i),
            radius=26 - i,
            fill=None,
            outline=border_start if i < border_width/2 else border_end,
            width=1
        )
        
    # 2. Draw Text (Hz value)
    text_str = str(hz)
    font_size = 46 if len(text_str) > 2 else 56
    font = get_ui_font(font_size)
    
    # Get text bounding box for perfect centering
    left, top, right, bottom = draw.textbbox((0, 0), text_str, font=font)
    w = right - left
    h = bottom - top
    
    # Position text perfectly centered (with slight adjustment for readability)
    x = (base_size - w) / 2 - left
    y = (base_size - h) / 2 - top - 4
    
    # Draw text with subtle shadow
    draw.text((x + 2, y + 2), text_str, fill=(0, 0, 0, 120), font=font)
    draw.text((x, y), text_str, fill=(255, 255, 255, 255), font=font)
    
    # 3. Draw a tiny power indicator dot at the bottom center
    dot_radius = 5
    dot_x = base_size / 2
    dot_y = base_size - 24
    draw.ellipse(
        (dot_x - dot_radius, dot_y - dot_radius, dot_x + dot_radius, dot_y + dot_radius),
        fill=indicator_color
    )
    
    # Resize down to 64x64 with high-quality resampling (antialiasing)
    return image.resize((64, 64), Image.Resampling.LANCZOS)

# Generate and save test images
img_plugged = create_dynamic_icon(144, True)
img_battery = create_dynamic_icon(60, False)

img_plugged.save("f:/Work/Mini Project/icon_plugged.png")
img_battery.save("f:/Work/Mini Project/icon_battery.png")
print("Icons generated successfully!")
