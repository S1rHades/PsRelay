"""Wi-Fi performance mode: fewer lag spikes on Wi-Fi while streaming.

Windows scans for nearby networks in the background every so often. During a
scan the adapter leaves your network's channel for a moment, and a stream
sees that as a burst of late or lost packets: a regular hitch, often about
once a minute. While a stream runs, PSRelay asks Windows (WLAN API, through
`WlanSetInterface`) to:

  - turn background scanning off, and
  - put the adapter in media-streaming mode (lower latency, steadier delivery).

Both are tied to PSRelay's WLAN handle: Windows undoes them by itself when the
handle is closed (stream end, or if PSRelay exits or crashes), so nothing is
left changed. No admin rights needed.

It also reads the channel of the current connection, so the stream summary
can say when the PC is on 2.4 GHz (slower and far more crowded than 5 GHz).
"""

from __future__ import annotations

import sys

# WLAN_INTF_OPCODE (wlanapi.h)
OPCODE_BACKGROUND_SCAN_ENABLED = 2
OPCODE_MEDIA_STREAMING_MODE = 3
OPCODE_CHANNEL_NUMBER = 8
INTERFACE_CONNECTED = 1  # wlan_interface_state_connected


def band_for_channel(channel: int | None) -> str | None:
    """Wi-Fi channel -> "2.4 GHz" / "5 GHz" / "6 GHz" (None if unknown).

    Channel numbers alone overlap between 5 and 6 GHz (6 GHz reuses 1-233), so
    anything above 14 that isn't a 5 GHz channel is reported as 5/6 GHz."""
    if not channel or channel <= 0:
        return None
    if channel <= 14:
        return "2.4 GHz"
    if 32 <= channel <= 177:
        return "5 GHz"
    return "5/6 GHz"


class WifiPerformanceMode:
    """Holds the settings for as long as it's active. Safe to use anywhere:
    off Windows, without Wi-Fi, or if Windows refuses, it does nothing."""

    def __init__(self):
        self._handle = None
        self._api = None
        self.adapters = 0  # Wi-Fi adapters the settings were applied to
        self.channel: int | None = None
        self.error = ""

    @property
    def band(self) -> str | None:
        return band_for_channel(self.channel)

    def start(self) -> "WifiPerformanceMode":
        if sys.platform != "win32" or self._handle is not None:
            return self
        try:
            self._start()
        except Exception as e:  # no WLAN service (wired-only PC), old Windows, ...
            self.error = str(e)
            self.stop()
        return self

    def _start(self) -> None:
        import ctypes
        from ctypes import wintypes

        class GUID(ctypes.Structure):
            _fields_ = [("Data1", wintypes.DWORD), ("Data2", wintypes.WORD), ("Data3", wintypes.WORD), ("Data4", ctypes.c_ubyte * 8)]

        class WLAN_INTERFACE_INFO(ctypes.Structure):
            _fields_ = [("InterfaceGuid", GUID), ("strInterfaceDescription", ctypes.c_wchar * 256), ("isState", ctypes.c_int)]

        class WLAN_INTERFACE_INFO_LIST(ctypes.Structure):
            _fields_ = [("dwNumberOfItems", wintypes.DWORD), ("dwIndex", wintypes.DWORD), ("InterfaceInfo", WLAN_INTERFACE_INFO * 1)]

        api = ctypes.WinDLL("wlanapi.dll")
        self._api = api
        handle = wintypes.HANDLE()
        version = wintypes.DWORD()
        r = api.WlanOpenHandle(2, None, ctypes.byref(version), ctypes.byref(handle))
        if r != 0:
            raise OSError(f"WlanOpenHandle failed ({r})")
        self._handle = handle
        plist = ctypes.POINTER(WLAN_INTERFACE_INFO_LIST)()
        r = api.WlanEnumInterfaces(handle, None, ctypes.byref(plist))
        if r != 0:
            raise OSError(f"WlanEnumInterfaces failed ({r})")
        try:
            n = plist.contents.dwNumberOfItems
            infos = ctypes.cast(ctypes.byref(plist.contents.InterfaceInfo), ctypes.POINTER(WLAN_INTERFACE_INFO * n)).contents
            for info in infos:
                guid = GUID()
                ctypes.memmove(ctypes.byref(guid), ctypes.byref(info.InterfaceGuid), ctypes.sizeof(GUID))
                off, on = wintypes.BOOL(False), wintypes.BOOL(True)
                ok = api.WlanSetInterface(handle, ctypes.byref(guid), OPCODE_BACKGROUND_SCAN_ENABLED,
                                          ctypes.sizeof(off), ctypes.byref(off), None) == 0
                ok = api.WlanSetInterface(handle, ctypes.byref(guid), OPCODE_MEDIA_STREAMING_MODE,
                                          ctypes.sizeof(on), ctypes.byref(on), None) == 0 or ok
                if ok:
                    self.adapters += 1
                if info.isState == INTERFACE_CONNECTED and self.channel is None:
                    size = wintypes.DWORD()
                    data = ctypes.c_void_p()
                    if api.WlanQueryInterface(handle, ctypes.byref(guid), OPCODE_CHANNEL_NUMBER, None,
                                              ctypes.byref(size), ctypes.byref(data), None) == 0 and data.value:
                        self.channel = ctypes.cast(data, ctypes.POINTER(wintypes.ULONG)).contents.value
                        api.WlanFreeMemory(data)
        finally:
            api.WlanFreeMemory(plist)

    def stop(self) -> None:
        """Windows restores scanning and normal mode when the handle closes."""
        h, self._handle = self._handle, None
        if h is not None and self._api is not None:
            try:
                self._api.WlanCloseHandle(h, None)
            except Exception:
                pass

    def describe(self) -> str:
        if self.adapters:
            return f"Wi-Fi performance mode on ({self.band or 'band unknown'})"
        return f"Wi-Fi performance mode not applied{': ' + self.error if self.error else ''}"
