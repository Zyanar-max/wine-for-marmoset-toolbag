# Wine for Marmoset Toolbag

Fixes for running **Marmoset Toolbag** on Linux in **Bottles**. Install Toolbag in a bottle, run one script, and you're done.

> [!IMPORTANT]
> **You need your own valid Marmoset Toolbag license.** Toolbag is not included; you install it yourself with its original installer.
>
> This is an unofficial project, not made, endorsed or supported by Marmoset LLC. It only fixes the Wine side: it contains no files of Toolbag or of the NVIDIA driver, doesn't change the files of either, and doesn't bypass licensing. Cracked copies are not supported.
>
> Marmoset Toolbag is a trademark of Marmoset LLC. NVIDIA, CUDA and OptiX are trademarks of NVIDIA Corporation. The names are only used to say what this works with.

> **I made this for my own setup and I'm sharing it as is. There's no support, so please don't contact me about it.** If it doesn't work on your system, `sh install.sh --uninstall` puts everything back. Use it at your own risk.
>
> Vibe-coded with [Claude](https://claude.com/claude-code) (Claude Code).

| # | Problem | Fix |
|---|---------|-----|
| 1 | Opening an image from Toolbag (e.g. a finished render) does nothing, or opens Wine's Internet Explorer | Images (.png .jpg .gif .tga .exr .psd .tif .hdr) open in your Linux image viewer |
| 2 | No menu entry, or a generic icon | Menu entry with Toolbag's own icon. If you already have one, it's kept and only routed through the launcher |
| 3 | Starting Toolbag a second time freezes Bottles | Only one Toolbag at a time: a second start only shows a notification |
| 4 | Toolbag 5 needs DirectX 12 | Checks that DXVK, VKD3D-Proton and DXVK-NVAPI are on in the bottle |
| 5 | With NVIDIA, Toolbag sometimes won't start after a reboot (`Failed to create Vulkan device, vr -3`) | The launcher checks `/dev/nvidia-uvm` before every start and creates it if it's missing |
| 6 | Open, Import and Save use Wine's old Windows 95 style file dialog | Your desktop's own file chooser (GNOME, KDE, ...) |
| 7 | Message boxes ("save before quitting?") look like Windows; after a minimize Toolbag comes back small, stuck in the corner; sometimes an empty black box stays on screen | GNOME message boxes centered on Toolbag; Toolbag comes back full size; the black box is removed |
| 8 | Menus and popups are slow, flash black and jump into place | They appear only once drawn, without GNOME's window animation (patched Wine runner) |
| 9 | "GPU denoising is not supported on this machine" (NVIDIA) | GPU denoising works: CUDA and OptiX bridges in the patched runner |
| 10 | A running Toolbag shows the Bottles icon in the dock, not Toolbag's | Toolbag's own icon in the dock |

## Requirements

- [Bottles](https://usebottles.com) (Flatpak or native)
- Marmoset Toolbag installed in a bottle (tested: Toolbag 5.03), added as a program in Bottles
- An X11 desktop or XWayland. Tested on Rocky Linux 9.8 and 9.9 with GNOME on X11.

**Tip for the Toolbag installer:** Bottles (Flatpak) can't see your Downloads folder. Put the installer on a drive or in a folder Bottles can see, or copy it into the bottle's `drive_c`.

At the end, the Toolbag installer asks you to restart Windows because of a graphics driver timeout (TDR) setting. Under Wine that setting does nothing; you don't need to restart anything.

## Install

1. Close Toolbag.
2. Run:
   ```sh
   sh install.sh
   ```
   The script finds the bottle that has `toolbag.exe` in it. If you have more than one, use `sh install.sh --bottle NAME`.
3. Start Toolbag from the menu or the dock.

**After a Bottles update**, Bottles sometimes resets the bottle, and images stop opening again. Just run the script again (`sh install.sh --bottle NAME --yes`). You can run it as many times as you like.

### Start Toolbag only once

If you start a second Toolbag while one is already running, Bottles freezes. Bottles (Flatpak) runs every launch in its own sandbox, and the two break each other. The launcher (`~/.local/bin/wine-for-marmoset-toolbag`) prevents this: if Toolbag is already running, or still starting, you only get a notification.

The script looks for menu entries (`.desktop` files in `~/.local/share/applications`) that start Toolbag from this bottle and routes them through the launcher, so your dock icon keeps working. If there's none, it creates a "Marmoset Toolbag" menu entry.

Before it starts the program, the launcher also closes a dead Bottles sandbox of the same bottle, if one was left behind: Wine's services (services.exe, winedevice.exe, ...) still running without a wineserver. Otherwise the next start can hang without a window. It never closes a sandbox that still has a wineserver, a program or the Bottles window in it.

Starting Toolbag with the ▶ button in the Bottles window isn't protected.

The notification is urgent, so GNOME shows it on top of a fullscreen window too. It stays until you close it.

### Native file dialogs and message boxes

Toolbag uses the old Windows file dialog (`GetOpenFileName`), which Wine draws itself. A small
`comdlg32.dll` next to `toolbag.exe` turns it into the newer dialog, and that one opens your desktop's
own file chooser through the desktop portal (like any Flatpak app). The same DLL shows Toolbag's
message boxes as GNOME dialogs, centered on Toolbag. If something can't be shown that way, you get
Wine's dialog as before, so nothing gets stuck.

The file chooser only lets Toolbag see what Bottles can see (see *Known limitations*).

It also fixes two window problems:

- **After a minimize**, GNOME resizes Toolbag's window, and Toolbag came back small, stuck in the top
  left corner. Now it gets its old size and place back.
- **An empty black box** sometimes stayed in the middle of the screen (shown after a minimize). It is a
  hidden Toolbag window that GNOME was told to hide a few milliseconds after it was shown, and missed
  that. It's now hidden again shortly after the start and after every restore.

### Fast menus without black flashes

Toolbag draws its menus and popups as separate DirectX 12 windows. In Wine they were "normal" windows
for GNOME: every one got GNOME's opening animation, took the focus, was placed below the top bar
first and then jumped into place, and showed black until Toolbag had drawn it (0.1-0.6 s). Quickly
moving along the menu bar made it flicker.

The bottle now uses **soda-11.0-10-toolbag**, a copy of the soda-11.0-10 runner (hard links, it takes
no extra space) with a patched X11 driver (`winex11.so`):

- menus and popups are left to Toolbag, like on Windows (no animation, focus changes or placement),
- a popup stays invisible until its pixels are drawn, so it never shows as a black box,
- a hidden window that GNOME still shows is hidden again.

The patch and the build steps are in `src/winex11` (Wine is LGPL). The installer only does this if
the bottle uses the unchanged soda-11.0-10 runner (checked by sha256).

What's left: Toolbag itself needs 0.1-0.4 s (rarely over 1 s) to draw a new menu. The menu then simply
appears a little later.

### GPU denoising (NVIDIA)

Toolbag's GPU denoiser is NVIDIA OptiX. It needs two Windows DLLs from the NVIDIA driver, `nvcuda.dll`
(CUDA) and `nvoptix.dll`. Wine has neither: its `nvcuda.dll` is an empty placeholder, switched off by
default, so Toolbag says *GPU denoising is not supported on this machine*.

The runner copy from fix 8 now carries two bridges to the Linux driver's own libraries
(`libcuda.so.1`, `libnvoptix.so.1`, part of every NVIDIA driver and of the Flatpak NVIDIA runtime):

- **nvcuda**: [SveSop/nvcuda](https://github.com/SveSop/nvcuda) (from Wine Staging, LGPL) with a patch:
  Toolbag hands DirectX 12 images and fences to CUDA, and the patch turns them into the Linux handles
  CUDA understands (through Wine's D3DKMT objects). It also drops an automatic semaphore cleanup of
  upstream nvcuda that crashed Toolbag when switching between GPU and CPU denoising.
- **nvoptix**: written for this package. It hands Toolbag the driver's OptiX and finds OptiX's
  denoiser data (`nvoptix.bin`) inside the Bottles sandbox, where it isn't at the usual place.

CUDA is turned on for `toolbag.exe` only. Without an NVIDIA driver this step does nothing.

The GPU is busy with the ray-traced viewport: while you move the camera it runs at 90-100%, and the
denoiser gets about 20-50 frames a second (RTX 3090, 4K screen). It can feel a little slower than on
Windows, which shows up as more smearing while moving; when the camera stops, the image is clean.

### The launcher puts things back

Bottles sometimes resets a bottle (for example after an update). Before every start, the launcher
checks the settings of fixes 6-9 and puts back what's missing. This takes about 0.1 s. It uses a copy
of the installer in `~/.local/share/wine-for-marmoset-toolbag`.

### Toolbag won't start after a reboot (NVIDIA)

The NVIDIA driver needs the device file `/dev/nvidia-uvm` to create a Vulkan device. It disappears on every reboot, and something has to create it again. The Bottles (Flatpak) sandbox can't, so without it Toolbag fails with `Failed to create Vulkan device, vr -3`.

Before every start, the launcher checks for this file and creates it with `nvidia-modprobe`, the NVIDIA driver's own helper. This needs no sudo and changes no driver setting. If it can't create the file, you get a notification with the command to run. Without an NVIDIA driver, the launcher skips this check.

Starting Toolbag with the ▶ button in the Bottles window skips this check too.

## Set these yourself

### UI size (HiDPI / 4K)

Toolbag works fine with Wine's own scaling: in Bottles open the bottle → **Settings → Display → DPI**. 144 is 150%, 192 is 200%. Restart Toolbag afterwards.

### Render output folder

By default Toolbag saves renders to the bottle's own Desktop folder (`drive_c/users/YOU/Desktop`), which is hidden inside the bottle. Set the output path in the render settings to a drive you can see from Linux.

### Viewport speed

If the ray-traced viewport is slow, raise the ray tracing memory budget in Toolbag's preferences.

## Uninstall

```sh
sh install.sh --uninstall
```

This restores the old image file associations, the file dialog and CUDA settings, the runner and your
menu entries, and removes the added files, the runner copy, the launcher and the icon.

## What it changes

- In the bottle's `system.reg` (a backup is saved as `system.reg.bak-wine-for-marmoset-toolbag`): the "open" command of Wine's image classes (`pngfile`, `jpegfile`, `pjpegfile`, `giffile`) and a new class `hostimage` for `.tga .exr .psd .tif .tiff .hdr` run `winebrowser.exe "%1"`. Winebrowser hands the file to Linux (`xdg-open`, through the desktop portal in Flatpak), so it opens in your default app.
- `~/.local/bin/wine-for-marmoset-toolbag`: starts Toolbag with `bottles-cli`, unless it's already running in this bottle. With an NVIDIA driver, it first creates `/dev/nvidia-uvm` if it's missing (the file is gone after a reboot).
- Menu entries that start Toolbag from this bottle get `Exec=` pointing to the launcher (a backup is saved next to them as `*.bak-wine-for-marmoset-toolbag`). If there's none: `~/.local/share/applications/wine-for-marmoset-toolbag.desktop`.
- Own icon in the dock: GNOME shows a window from the Bottles Flatpak with a menu entry's icon only if the entry's file name starts with `com.usebottles.bottles.`; otherwise you see the Bottles icon. So the menu entries get that prefix (`com.usebottles.bottles.<old name>.desktop`; a pinned dock icon stays pinned, and the uninstall gives the old names back) and a `StartupWMClass=` line with the window's class. Proton-based runners like soda give every window the same class, `steam_proton`, so the bottle gets the environment variable `SteamAppId=toolbag` (in `bottle.yml`) and Toolbag's windows become `steam_app_toolbag`.
- Toolbag's icon, taken from `toolbag.exe`: `~/.local/share/icons/hicolor/256x256/apps/wine-for-marmoset-toolbag.png`.
- Next to `toolbag.exe`: `comdlg32.dll`, `tbmsgbox.py`, `tbwmfix.py`. In the bottle's `system32`:
  `zbfiledlg.dll`, `zbfiledlg.py`.
- `system.reg` (backup: `system.reg.bak-wine-for-marmoset-toolbag`): the file dialog classes
  (`InprocServer32` of FileOpenDialog/FileSaveDialog) point to `zbfiledlg.dll`, and `comdlg32` is taken
  off the `KnownDLLs` list (otherwise Wine always loads its own).
- `user.reg` (backup: `user.reg.bak-wine-for-marmoset-toolbag`): `comdlg32` = `native,builtin` for
  toolbag.exe only (`AppDefaults\toolbag.exe\DllOverrides`).
- The runner `soda-11.0-10-toolbag` in Bottles' runners folder, and `Runner:` in the bottle's
  `bottle.yml`. It also holds `nvcuda.dll` and `nvoptix.dll` (`lib/wine/x86_64-windows`) and
  `nvcuda.dll.so`, `nvoptix.dll.so` (`lib/wine/x86_64-unix`).
- With NVIDIA: `nvcuda.dll` and `nvoptix.dll` in the bottle's `system32` (Wine placeholders that load
  the bridges), and `user.reg`: `nvcuda` = `builtin` for toolbag.exe only.
- `~/.local/share/wine-for-marmoset-toolbag`: a copy of the installer that the launcher uses to put
  things back.
- The old values are kept in `.wine-for-marmoset-toolbag.json` in the bottle folder, for the uninstall.

To turn a single part off, add the variable in Bottles (bottle → Settings → Environment Variables):
`TBFILEDLG_DISABLE=1` (file dialogs), `TBMSGBOX_DISABLE=1` (message boxes), `TBWMFIX_DISABLE=1`
(minimize and black box fixes), `WINE_X11_UNMANAGED_POPUPS=0` and `WINE_X11_SHOW_AFTER_CONTENT=0`
(menu fixes). To go back to the normal runner, choose soda-11.0-10 in the bottle's settings (this also
turns GPU denoising off).

The source of the CUDA and OptiX bridges is in `src/nvcuda` and `src/nvoptix`, with the build steps in
`src/README.md`. Debug output: `WINEDEBUG=trace+nvcuda,trace+nvoptix`.

## Tested on

**Software**

| | Version |
|---|---|
| Marmoset Toolbag | 5.03 |
| Bottles | 67.12 (Flatpak, GNOME Platform 50 runtime) |
| Wine runner | soda-11.0-10 (Wine 11.0), and the soda-11.0-10-toolbag copy made from it |
| Bottle | Application environment, Windows 10, DXVK 3.1.1, VKD3D-Proton 3.0.1, DXVK-NVAPI 0.9.2, discrete GPU on, sync: fsync |
| OS | Rocky Linux 9.8 (kernel 5.14.0-687.61.1) and 9.9 (kernel 5.14.0-741.37.1) |
| Desktop | GNOME 40.10 on **X11** (Xorg 1.20.11), xdg-desktop-portal-gnome 41.2 |
| GPU driver | NVIDIA 580.178.04 (open kernel module) |

**Hardware**

| | |
|---|---|
| CPU | AMD Ryzen 9 5900X (12 cores / 24 threads) |
| RAM | 128 GB |
| GPU | NVIDIA GeForce RTX 3090 |
| Display | 2 × 4K (3840 × 2160) 60 Hz |

Renders use the GPU fully (100% load; a test scene used about 11 of the 24 GB VRAM), so Wine isn't the bottleneck. AMD/Intel GPUs, Wayland (XWayland), KDE and other distros haven't been tested.

## Known limitations

- Only one Toolbag at a time, and only if you start it through the launcher (see *Start Toolbag only once*).
- Toolbag only sees folders that Bottles has access to (use Flatseal to add more).
- The menu fixes and GPU denoising need the soda-11.0-10 runner. With another runner, fixes 1-7 still
  work.
- GPU denoising is NVIDIA only (OptiX). On other GPUs, use CPU denoising.
- In Toolbag's File menu the last row (Quit) is cut off and a scroll bar appears. That was so before
  these fixes too.

## License

The scripts and the code written for this package (`installer.py`, `install.sh`, `files/launch.sh`,
`files/*.py`, `src/comdlg32`, `src/zbfiledlg`, `src/nvoptix` and the DLLs built from them) are under the
MIT license, see [LICENSE](LICENSE).

Two files are built from Wine and are under the **GNU Lesser General Public License 2.1 or later**, see
[COPYING.LGPL](COPYING.LGPL):

- `files/winex11.so`: Wine's X11 driver from [ValveSoftware/wine](https://github.com/ValveSoftware/wine)
  commit `0509a0b64a4852741364c95bcdc67ae8f74ef11d` with `src/winex11/winex11-toolbag.patch`.
- `files/nvcuda.dll`, `files/nvcuda.dll.so`: [SveSop/nvcuda](https://github.com/SveSop/nvcuda) (from Wine
  Staging) commit `86bd2deff92e5e8f52e70d3e019f80e50db3558c` with `src/nvcuda/nvcuda-d3dkmt.patch`, built
  with Wine's `server_protocol.h` from the same Valve Wine commit.

The complete source of these is the public upstream source at those commits plus the patches in `src/`;
the build steps are in [src/README.md](src/README.md). You may change and rebuild them and replace the
files in `files/`.
