import ctypes
from ctypes import wintypes

ENUM_CURRENT_SETTINGS = -1

class POINTL(ctypes.Structure):
    _fields_ = [
        ("x", wintypes.LONG),
        ("y", wintypes.LONG),
    ]

# Precise definition of DEVMODEW structure for display querying.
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

def main():
    print(f"Expected Size of DEVMODEW: {ctypes.sizeof(DEVMODEW)} bytes")
    
    devmode = DEVMODEW()
    devmode.dmSize = ctypes.sizeof(DEVMODEW)
    
    user32 = ctypes.windll.user32
    # Retrieve current display settings for the primary monitor (None)
    success = user32.EnumDisplaySettingsW(None, ENUM_CURRENT_SETTINGS, ctypes.byref(devmode))
    
    if success:
        print("\n--- Display settings queried successfully! ---")
        print(f"Device Name:        {devmode.dmDeviceName}")
        print(f"Resolution:         {devmode.dmPelsWidth} x {devmode.dmPelsHeight}")
        print(f"Color Depth:        {devmode.dmBitsPerPel} bits")
        print(f"Refresh Rate:       {devmode.dmDisplayFrequency} Hz")
        
        # Enumerate all supported refresh rates for the current resolution
        print("\nEnumerating all supported refresh rates for current resolution:")
        rates = set()
        mode_idx = 0
        temp_mode = DEVMODEW()
        temp_mode.dmSize = ctypes.sizeof(DEVMODEW)
        
        while user32.EnumDisplaySettingsW(None, mode_idx, ctypes.byref(temp_mode)):
            if (temp_mode.dmPelsWidth == devmode.dmPelsWidth and 
                temp_mode.dmPelsHeight == devmode.dmPelsHeight and 
                temp_mode.dmBitsPerPel == devmode.dmBitsPerPel):
                rates.add(temp_mode.dmDisplayFrequency)
            mode_idx += 1
            
        print(f"Supported Rates:    {sorted(list(rates))}")
    else:
        print("Failed to query display settings. Error code:", ctypes.GetLastError())

if __name__ == "__main__":
    main()
