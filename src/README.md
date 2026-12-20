# Sources

Everything binary in `files/` is built from the sources here.

## comdlg32/ → files/comdlg32.dll

A small `comdlg32.dll` that sits next to `toolbag.exe` (loaded for toolbag.exe only, through
`AppDefaults\toolbag.exe\DllOverrides`). It

- answers `GetOpenFileNameW` / `GetSaveFileNameW` with `IFileOpenDialog` / `IFileSaveDialog`, which
  `zbfiledlg.dll` turns into the desktop's own file chooser; every other export goes to Wine's comdlg32,
- points toolbag.exe's imports of `MessageBoxW/A` at a libadwaita dialog (`tbmsgbox.py`) (`msgbox.c`),
- puts the main window back to its size after a minimize and starts `tbwmfix.py` to unmap hidden
  windows that were left on screen (`wmfix.c`).

Build (Debian bookworm, `gcc-mingw-w64-x86-64`):

    x86_64-w64-mingw32-gcc -O2 -s -shared -municode -o comdlg32.dll comdlg32.c msgbox.c wmfix.c thunks.S comdlg32.def -lole32 -lshell32 -luuid -luser32 -static-libgcc

Debug log: start Toolbag with `TBFILEDLG_DEBUG=1` → `system32\tbfiledlg.log`.
Turn single parts off with `TBFILEDLG_DISABLE=1`, `TBMSGBOX_DISABLE=1`, `TBWMFIX_DISABLE=1`.

## zbfiledlg/ → files/zbfiledlg.dll

From [wine-for-zbrush](https://github.com/Zyanar-max/wine-for-zbrush): a COM wrapper around Wine's
`IFileOpenDialog` / `IFileSaveDialog` whose `Show()` opens the file chooser of xdg-desktop-portal
(`zbfiledlg.py`). Build:

    x86_64-w64-mingw32-gcc -O2 -s -shared -municode -o zbfiledlg.dll zbfiledlg.c zbfiledlg.def -lole32 -lshell32 -luuid -luser32 -static-libgcc

## winex11/ → files/winex11.so

`winex11-toolbag.patch` applies to Wine's X11 driver (LGPL-2.1-or-later, like Wine) at
[ValveSoftware/wine](https://github.com/ValveSoftware/wine) commit
`0509a0b64a4852741364c95bcdc67ae8f74ef11d`, the source of Bottles' soda-11.0-10 runner. It

1. leaves frameless owned popups (menus, dropdowns, dialogs of apps that draw their own UI) to the
   application, like Windows does: no window manager placement, focus round trips or map/unmap
   acknowledgements (`WINE_X11_UNMANAGED_POPUPS=0` turns this off),
2. keeps such a popup transparent (`_NET_WM_WINDOW_OPACITY` 0) until its pixels are drawn, so it never
   shows as a black box; also while the app drops its swapchain before hiding it, and while the app
   changes its layered opacity (`WINE_X11_SHOW_AFTER_CONTENT=0` turns this off),
3. withdraws a hidden window again when the window manager lost the first withdraw (show + hide
   within a few ms left an empty black box on screen),
4. gives owned popups `_NET_WM_WINDOW_TYPE_UTILITY` instead of `DIALOG`, so GNOME doesn't animate them.

Build (Ubuntu 24.04, gcc 13.3, like soda; only the X11 driver is needed):

    git clone https://github.com/ValveSoftware/wine.git && cd wine
    git checkout 0509a0b64a4852741364c95bcdc67ae8f74ef11d
    git apply ../winex11-toolbag.patch
    tools/make_requests && tools/make_specfiles
    (cd dlls/winevulkan && ./make_vulkan -x vk.xml -X video.xml)
    autoreconf -if
    mkdir ../build64 && cd ../build64
    ../wine/configure --enable-win64 --without-mingw --with-x --with-vulkan --disable-tests
    make dlls/winex11.drv/winex11.so
    strip --strip-unneeded dlls/winex11.drv/winex11.so

Built unchanged this way, winex11.so has the same strings and functions as the one in soda-11.0-10.
The installer only uses it in a copy of an unchanged soda-11.0-10 (checked by sha256).
