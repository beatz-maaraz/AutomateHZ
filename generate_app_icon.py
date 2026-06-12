from PIL import Image, ImageDraw, ImageFont, ImageFilter
import os
import sys

def get_ui_font(size):
    font_names = ["segoeui.ttf", "segoeuib.ttf", "arial.ttf"]
    for font_name in font_names:
        try:
            return ImageFont.truetype(font_name, size)
        except IOError:
            continue
    return ImageFont.load_default()

def create_app_icon():
    # We will generate a high-resolution 256x256 base image
    base_size = 256
    image = Image.new('RGBA', (base_size, base_size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    
    # Glow / shadow colors
    border_start = (0, 240, 255, 255) # Neon Cyan
    border_end = (0, 100, 255, 255)   # Neon Blue
    
    bg_color = (15, 23, 42, 245) # Deep slate dark theme
    
    # 1. Outer Glow Shadow
    glow_image = Image.new('RGBA', (base_size, base_size), (0, 0, 0, 0))
    glow_draw = ImageDraw.Draw(glow_image)
    glow_draw.rounded_rectangle(
        (20, 20, base_size - 20, base_size - 20),
        radius=56,
        fill=None,
        outline=border_start,
        width=16
    )
    glow_image = glow_image.filter(ImageFilter.GaussianBlur(8))
    image.alpha_composite(glow_image)
    
    # 2. Main Background Card
    draw.rounded_rectangle(
        (24, 24, base_size - 24, base_size - 24),
        radius=52,
        fill=bg_color,
        outline=None
    )
    
    # 3. Double Gradient Border
    border_width = 10
    for i in range(border_width):
        draw.rounded_rectangle(
            (24 + i, 24 + i, base_size - 24 - i, base_size - 24 - i),
            radius=52 - i,
            fill=None,
            outline=border_start if i < border_width/2 else border_end,
            width=1
        )
        
    # 4. Stylized Monitor Frame (thin, clean, elegant)
    # Let's draw a nice rounded screen outline inside the card
    screen_left = 50
    screen_top = 50
    screen_right = base_size - 50
    screen_bottom = base_size - 75
    
    # Screen outline
    draw.rounded_rectangle(
        (screen_left, screen_top, screen_right, screen_bottom),
        radius=14,
        fill=None,
        outline=(255, 255, 255, 40),
        width=4
    )
    
    # Monitor Stand
    # Neck
    draw.rectangle(
        (base_size // 2 - 12, screen_bottom, base_size // 2 + 12, base_size - 55),
        fill=(255, 255, 255, 40)
    )
    # Base
    draw.rounded_rectangle(
        (base_size // 2 - 35, base_size - 58, base_size // 2 + 35, base_size - 48),
        radius=4,
        fill=(255, 255, 255, 40)
    )
    
    # 5. Text: "Hz" (or "AR") inside the monitor screen
    text_str = "Hz"
    font = get_ui_font(64) # Clean readable size
    
    # Centering text inside the screen area
    left, top, right, bottom = draw.textbbox((0, 0), text_str, font=font)
    w = right - left
    h = bottom - top
    
    screen_w = screen_right - screen_left
    screen_h = screen_bottom - screen_top
    
    x = screen_left + (screen_w - w) / 2 - left
    y = screen_top + (screen_h - h) / 2 - top - 4
    
    # Draw text with subtle shadow and white glowing color
    draw.text((x + 2, y + 2), text_str, fill=(0, 0, 0, 150), font=font)
    draw.text((x, y), text_str, fill=(0, 240, 255, 255), font=font) # Matching neon cyan text
    
    # 6. Small Power Indicator Dot on the monitor bottom bezel
    dot_radius = 4
    draw.ellipse(
        (base_size // 2 - dot_radius, screen_bottom - 12 - dot_radius, 
         base_size // 2 + dot_radius, screen_bottom - 12 + dot_radius),
        fill=(0, 255, 150, 255) # glowing green dot
    )
    
    return image

if __name__ == "__main__":
    icon_img = create_app_icon()
    # Save as png first to inspect if needed
    icon_img.save("f:/Work/Mini Project/icon_design.png")
    
    # Save as ICO with multiple sizes for standard Windows icon compatibility
    icon_img.save("f:/Work/Mini Project/icon.ico", format="ICO", sizes=[
        (16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)
    ])
    print("New icon.ico generated successfully!")
