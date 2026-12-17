import ctypes
from ctypes import wintypes
import threading
import time
import os
import sys
import psutil
from PIL import Image, ImageDraw, ImageFont, ImageFilter
import pystray
from pystray import MenuItem as item
import winreg

# Change working directory to the directory of the executable/script to avoid startup path issues
if getattr(sys, 'frozen', False):
    os.chdir(os.path.dirname(os.path.abspath(sys.executable)))
else:
    os.chdir(os.path.dirname(os.path.abspath(__file__)))

# --- WIN32 API CONSTANTS AND STRUCTURES ---
ENUM_CURRENT_SETTINGS = -1
CDS_UPDATEREGISTRY = 0x01
DISP_CHANGE_SUCCESSFUL = 0
DM_DISPLAYFREQUENCY = 0x400000

class POINTL(ctypes.Structure):
    _fields_ = [
        ("x", wintypes.LONG),
        ("y", wintypes.LONG),
    ]

class DEVMODEW(ctypes.Structure):
    _fields_ = [
        ("dmDeviceName", wintypes.WCHAR * 32),
        ("dmSpecVersion", wintypes.WORD),
        ("dmDriverVersion", wintypes.WORD),
        ("dmSize", wintypes.WORD),
        ("dmDriverExtra", wintypes.WORD),
        ("dmFields", wintypes.DWORD),
        # Display settings union fields
        ("dmPosition", POINTL),
        ("dmDisplayOrientation", wintypes.DWORD),
        ("dmDisplayFixedOutput", wintypes.DWORD),
        ("dmColor", wintypes.SHORT),
        ("dmDuplex", wintypes.SHORT),
        ("dmYResolution", wintypes.SHORT),
        ("dmTTOption", wintypes.SHORT),
        ("dmCollate", wintypes.SHORT),
        ("dmFormName", wintypes.WCHAR * 32),
        ("dmLogPixels", wintypes.WORD),
        ("dmBitsPerPel", wintypes.DWORD),
        ("dmPelsWidth", wintypes.DWORD),
        ("dmPelsHeight", wintypes.DWORD),
        ("dmDisplayFlags", wintypes.DWORD),
        ("dmDisplayFrequency", wintypes.DWORD),
        ("dmICMMethod", wintypes.DWORD),
        ("dmICMIntent", wintypes.DWORD),
        ("dmMediaType", wintypes.DWORD),
        ("dmDitherType", wintypes.DWORD),
        ("dmReserved1", wintypes.DWORD),
        ("dmReserved2", wintypes.DWORD),
        ("dmPanningWidth", wintypes.DWORD),
        ("dmPanningHeight", wintypes.DWORD),
    ]

# --- WIN32 DISPLAY FUNCTIONS ---
def get_current_settings():
    devmode = DEVMODEW()
    devmode.dmSize = ctypes.sizeof(DEVMODEW)
    user32 = ctypes.windll.user32
    if user32.EnumDisplaySettingsW(None, ENUM_CURRENT_SETTINGS, ctypes.byref(devmode)):
        return devmode
    return None

def get_supported_rates():
    rates = set()
    current = get_current_settings()
    if not current:
        return {60, 144} # fallback safety
        
    devmode = DEVMODEW()
    devmode.dmSize = ctypes.sizeof(DEVMODEW)
    user32 = ctypes.windll.user32
    mode_idx = 0
    
    while user32.EnumDisplaySettingsW(None, mode_idx, ctypes.byref(devmode)):
        if (devmode.dmPelsWidth == current.dmPelsWidth and 
            devmode.dmPelsHeight == current.dmPelsHeight and 
            devmode.dmBitsPerPel == current.dmBitsPerPel):
            rates.add(devmode.dmDisplayFrequency)
        mode_idx += 1
        
    # Ensure there is always a fallback of supported rates
    if not rates:
        rates.add(current.dmDisplayFrequency)
        if current.dmDisplayFrequency != 60:
            rates.add(60)
        else:
            rates.add(144)
            
    return rates

def change_refresh_rate(hz):
    devmode = get_current_settings()
    if not devmode:
        print("[Error] Failed to retrieve current display settings.")
        return False
        
    devmode.dmDisplayFrequency = hz
    devmode.dmFields = DM_DISPLAYFREQUENCY
    
    user32 = ctypes.windll.user32
    result = user32.ChangeDisplaySettingsW(ctypes.byref(devmode), CDS_UPDATEREGISTRY)
    if result == DISP_CHANGE_SUCCESSFUL:
        print(f"[Success] Refresh rate changed to {hz} Hz")
        return True
    else:
        print(f"[Error] Failed to change refresh rate to {hz} Hz. Win32 code: {result}")
        return False

# --- STARTUP REGISTRY HELPERS ---
REG_PATH = r"Software\Microsoft\Windows\CurrentVersion\Run"
APP_NAME = "AutoRefreshRate"

def get_app_path():
    if getattr(sys, 'frozen', False):
        return os.path.abspath(sys.executable)
    else:
        return os.path.abspath(sys.argv[0])

def get_app_command():
    app_path = get_app_path()
    if getattr(sys, 'frozen', False):
        return f'"{app_path}"'
    else:
        return f'"{sys.executable}" "{app_path}"'

def is_run_on_startup_enabled():
    try:
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, REG_PATH, 0, winreg.KEY_READ)
        try:
            val, _ = winreg.QueryValueEx(key, APP_NAME)
            winreg.CloseKey(key)
            return True
        except FileNotFoundError:
            winreg.CloseKey(key)
            return False
    except Exception as e:
        print(f"[Error] Failed to read registry: {e}")
        return False

def set_run_on_startup(enabled):
    try:
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, REG_PATH, 0, winreg.KEY_SET_VALUE)
        if enabled:
            cmd = get_app_command()
            winreg.SetValueEx(key, APP_NAME, 0, winreg.REG_SZ, cmd)
            print(f"[Startup] Enabled run on startup: {cmd}")
        else:
            try:
                winreg.DeleteValue(key, APP_NAME)
                print("[Startup] Disabled run on startup")
            except FileNotFoundError:
                pass
        winreg.CloseKey(key)
        return True
    except Exception as e:
        print(f"[Error] Failed to update registry: {e}")
        return False


# --- STATE VARIABLES ---
auto_mode = True

# Detect initial refresh rate from OS
current_settings = get_current_settings()
current_rate = current_settings.dmDisplayFrequency if current_settings else 144

enable_notifications = True
stop_event = threading.Event()
icon = None

# --- DYNAMIC ICON GENERATION ---
def get_ui_font(size):
    # Try using system fonts for premium look, fall back to default if not found
    font_names = ["segoeui.ttf", "arial.ttf", "calibri.ttf"]
    for font_name in font_names:
        try:
            return ImageFont.truetype(font_name, size)
        except IOError:
            continue
    return ImageFont.load_default()

def create_dynamic_icon(hz, is_plugged_in):
    # Create 128x128 high-res canvas for supersampling
    base_size = 128
    image = Image.new('RGBA', (base_size, base_size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    
    text_str = str(hz)
    # Make font size very large for maximum tray readability
    font_size = 76 if len(text_str) > 2 else 90
    font = get_ui_font(font_size)
    
    # Center text
    left, top, right, bottom = draw.textbbox((0, 0), text_str, font=font)
    w = right - left
    h = bottom - top
    
    # Align text to leave room at the bottom for indicator
    x = (base_size - w) / 2 - left
    y = (base_size - h) / 2 - top - 10
    
    # Draw soft drop shadow / outline for readability on light/dark taskbars
    for dx, dy in [(-2,-2), (2,-2), (-2,2), (2,2), (0,-2), (0,2), (-2,0), (2,0)]:
        draw.text((x + dx, y + dy), text_str, fill=(9, 9, 11, 220), font=font)
        
    draw.text((x, y), text_str, fill=(250, 250, 250, 255), font=font)
    
    # Draw a sleek glowing battery/power status pill at the bottom
    # Plugged in: --brand-primary (#ff3b5c) | Battery: --brand-secondary (#ff8a00)
    indicator_color = (255, 59, 92, 255) if is_plugged_in else (255, 138, 0, 255)
    
    # Draw glowing pill
    pill_w = 40
    pill_h = 8
    pill_x1 = (base_size - pill_w) / 2
    pill_y1 = base_size - 22
    
    # Glow effect for the indicator
    glow = Image.new('RGBA', (base_size, base_size), (0, 0, 0, 0))
    glow_draw = ImageDraw.Draw(glow)
    glow_draw.rounded_rectangle(
        (pill_x1 - 2, pill_y1 - 2, pill_x1 + pill_w + 2, pill_y1 + pill_h + 2),
        radius=4,
        fill=indicator_color
    )
    glow = glow.filter(ImageFilter.GaussianBlur(3))
    image.alpha_composite(glow)
    
    # Draw main indicator pill
    draw.rounded_rectangle(
        (pill_x1, pill_y1, pill_x1 + pill_w, pill_y1 + pill_h),
        radius=4,
        fill=indicator_color
    )
    
    # Downsample to 64x64 for high-quality antialiased output
    return image.resize((64, 64), Image.Resampling.LANCZOS)

# --- CORE LOGIC ---
def apply_rate_and_update_ui(target_hz, plugged, is_desktop=False):
    global current_rate, icon
    
    # Get the actual current rate from OS
    devmode = get_current_settings()
    actual_rate = devmode.dmDisplayFrequency if devmode else current_rate
    
    # Determine text label for notifications and menu
    power_label = "Desktop" if is_desktop else ("Plugged In" if plugged else "Battery")
    mode_label = "Auto" if auto_mode else "Manual"
    
    # We only change display frequency if the target is different from the actual current rate
    changed = False
    if target_hz != actual_rate:
        success = change_refresh_rate(target_hz)
        if success:
            current_rate = target_hz
            changed = True
    else:
        current_rate = target_hz
        
    # Update Tray Icon & Tooltip
    if icon:
        icon.icon = create_dynamic_icon(current_rate, plugged)
        icon.title = f"AutoRefresh: {current_rate}Hz ({mode_label})\nPower: {power_label}"
        
        # Trigger desktop toast notification if enabled and the rate actually changed
        if enable_notifications and changed:
            status_text = f"Switched to {current_rate}Hz ({power_label})"
            icon.notify(status_text, "AutoRefresh Rate Monitor")

def check_and_update(plugged_override=None):
    global current_rate
    try:
        supported = get_supported_rates()
            
        try:
            battery = psutil.sensors_battery()
        except Exception as e:
            print(f"[Warning] Failed to query battery status: {e}")
            battery = None
            
        is_desktop = battery is None
        
        if is_desktop:
            plugged = True
        else:
            try:
                plugged = battery.power_plugged if plugged_override is None else plugged_override
            except Exception as e:
                print(f"[Warning] Failed to query battery plugged status: {e}")
                plugged = True
                
        # Determine target rate: Max supported on power, Min supported on battery
        if plugged:
            target = max(supported) if supported else 144
        else:
            target = min(supported) if supported else 60
            
        apply_rate_and_update_ui(target, plugged, is_desktop)
    except Exception as e:
        print(f"[Error] Exception in check_and_update: {e}")

# --- SYSTEM TRAY MENU CALLBACKS ---
def on_auto_mode(icon, item):
    global auto_mode
    auto_mode = True
    print("[Menu] Auto Mode enabled")
    check_and_update()

def on_force_max(icon, item):
    global auto_mode
    auto_mode = False
    supported = get_supported_rates()
    target = max(supported) if supported else 144
    print(f"[Menu] Forcing rate to {target}Hz")
    
    battery = psutil.sensors_battery()
    plugged = True if battery is None else battery.power_plugged
    apply_rate_and_update_ui(target, plugged, is_desktop=(battery is None))

def on_force_min(icon, item):
    global auto_mode
    auto_mode = False
    supported = get_supported_rates()
    target = min(supported) if supported else 60
    print(f"[Menu] Forcing rate to {target}Hz")
    
    battery = psutil.sensors_battery()
    plugged = True if battery is None else battery.power_plugged
    apply_rate_and_update_ui(target, plugged, is_desktop=(battery is None))

def on_toggle_notifications(icon, item):
    global enable_notifications
    enable_notifications = not enable_notifications
    print(f"[Menu] Notifications set to: {enable_notifications}")

def on_exit_app(icon, item):
    global stop_event
    print("[Menu] Exiting Application")
    stop_event.set()
    icon.stop()

def on_toggle_startup(icon, item):
    current_state = is_run_on_startup_enabled()
    set_run_on_startup(not current_state)

def is_startup_checked(item):
    return is_run_on_startup_enabled()

def is_auto_checked(item):
    return auto_mode

def get_max_rate_label(item):
    supported = get_supported_rates()
    max_rate = max(supported) if supported else 144
    return f"Force Max ({max_rate}Hz)"

def get_min_rate_label(item):
    supported = get_supported_rates()
    min_rate = min(supported) if supported else 60
    return f"Force Min ({min_rate}Hz)"

def is_max_checked(item):
    if auto_mode:
        return False
    supported = get_supported_rates()
    max_rate = max(supported) if supported else 144
    return current_rate == max_rate

def is_min_checked(item):
    if auto_mode:
        return False
    supported = get_supported_rates()
    min_rate = min(supported) if supported else 60
    return current_rate == min_rate

def is_notify_checked(item):
    return enable_notifications

def create_menu():
    return pystray.Menu(
        pystray.MenuItem("Auto Mode", on_auto_mode, checked=is_auto_checked),
        pystray.MenuItem(get_max_rate_label, on_force_max, checked=is_max_checked),
        pystray.MenuItem(get_min_rate_label, on_force_min, checked=is_min_checked),
        pystray.Menu.SEPARATOR,
        pystray.MenuItem("Start with Windows", on_toggle_startup, checked=is_startup_checked),
        pystray.MenuItem("Enable Notifications", on_toggle_notifications, checked=is_notify_checked),
        pystray.Menu.SEPARATOR,
        pystray.MenuItem("Exit", on_exit_app)
    )


# --- BACKGROUND MONITOR THREAD ---
def monitor_loop(icon):
    last_plugged_state = None
    
    while not stop_event.is_set():
        try:
            if auto_mode:
                battery = psutil.sensors_battery()
                if battery is not None:
                    plugged = battery.power_plugged
                    if plugged != last_plugged_state:
                        last_plugged_state = plugged
                        print(f"[Monitor] Power status transition detected! Plugged: {plugged}")
                        check_and_update(plugged)
                else:
                    # Desktop safety
                    if last_plugged_state is None:
                        last_plugged_state = True
                        check_and_update(True)
        except Exception as e:
            print(f"[Error] Exception in monitor_loop: {e}")
                    
        # Poll battery status every 3 seconds
        stop_event.wait(3.0)

# --- APPLICATION SETUP & RUN ---
def setup(icon_instance):
    global icon
    icon = icon_instance
    icon.visible = True
    
    # Initialize settings and rate
    print("[Main] Initializing display settings...")
    check_and_update()
    
    # Start monitor thread
    monitor_thread = threading.Thread(target=monitor_loop, args=(icon_instance,), daemon=True)
    monitor_thread.start()
    print("[Main] Background battery monitor thread started.")

def main():
    if "--test" in sys.argv:
        print("[Main] Running in test mode...")
        time.sleep(2)
        sys.exit(0)
        
    try:
        battery = psutil.sensors_battery()
        initial_plugged = battery.power_plugged if battery is not None else True
    except Exception:
        initial_plugged = True
        
    initial_img = create_dynamic_icon(current_rate, initial_plugged)
    
    icon_instance = pystray.Icon(
        name="AutoRefreshRate",
        icon=initial_img,
        title="AutoRefresh Rate Monitor v1.0.1",
        menu=create_menu()
    )
    
    icon_instance.run(setup=setup)

if __name__ == "__main__":
    main()
