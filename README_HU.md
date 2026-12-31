# Wine for Marmoset Toolbag

Javítások ahhoz, hogy a **Marmoset Toolbag** Linuxon, **Bottles**-ben rendesen működjön. Telepítsd a Toolbaget egy bottle-be, futtass le egy szkriptet, és kész.

> [!IMPORTANT]
> **Saját, érvényes Marmoset Toolbag-licenc kell hozzá.** A Toolbag nincs a csomagban, az eredeti telepítőjével te telepíted.
>
> Ez egy nem hivatalos projekt, a Marmoset LLC nem készítette, nem hagyta jóvá és nem támogatja. Csak a Wine oldalát javítja: nincs benne Toolbag- vagy NVIDIA-driverfájl, egyiknek a fájljait sem módosítja, és a licencelést nem kerüli meg. Crackelt példányt nem támogat.
>
> A Marmoset Toolbag a Marmoset LLC védjegye. Az NVIDIA, a CUDA és az OptiX az NVIDIA Corporation védjegyei. A nevek csak azt jelzik, mivel működik a csomag.

> **Ezt a saját gépemre készítettem, és úgy osztom meg, ahogy van. Támogatást nem adok hozzá, kérlek, ne keress meg vele.** Ha nálad nem működik, a `sh install.sh --uninstall` mindent visszaállít. Csak saját felelősségre használd.
>
> Vibe coding, [Claude](https://claude.com/claude-code)-dal (Claude Code) készült.

| # | Probléma | Megoldás |
|---|----------|----------|
| 1 | Ha a Toolbagből megnyitsz egy képet (pl. egy kész renderet), nem történik semmi, vagy a Wine Internet Explorere jön fel | A képek (.png .jpg .gif .tga .exr .psd .tif .hdr) a Linuxos képnézegetődben nyílnak meg |
| 2 | Nincs menüpont, vagy általános ikonja van | Menüpont a Toolbag saját ikonjával. Ha már van menüpontod, az marad, csak az indítón keresztül indul |
| 3 | Ha másodszor is elindítod a Toolbaget, a Bottles lefagy | Egyszerre csak egy Toolbag: a második indítás csak értesítést ad |
| 4 | A Toolbag 5-nek DirectX 12 kell | Ellenőrzi, hogy a DXVK, a VKD3D-Proton és a DXVK-NVAPI be van-e kapcsolva a bottle-ben |
| 5 | NVIDIA-val a Toolbag újraindítás után néha nem indul el (`Failed to create Vulkan device, vr -3`) | Az indító minden indítás előtt ellenőrzi a `/dev/nvidia-uvm` fájlt, és ha hiányzik, létrehozza |
| 6 | A megnyitás, az importálás és a mentés a Wine régi, Windows 95-ös fájlablakát használja | Az asztalod saját fájlválasztója (GNOME, KDE, ...) |
| 7 | Az üzenetablakok („mented kilépés előtt?”) windowsosak; minimalizálás után a Toolbag kicsiként, a sarokba ragadva jön vissza; néha egy üres fekete doboz a képernyőn marad | GNOME-os üzenetablakok a Toolbag közepén; a Toolbag teljes méretben jön vissza; a fekete doboz eltűnik |
| 8 | A menük és felugró ablakok lassúak, feketén villannak és a helyükre ugranak | Csak kirajzolva jelennek meg, a GNOME ablakanimációja nélkül (javított Wine runner) |
| 9 | „GPU denoising is not supported on this machine” (NVIDIA) | Működik a GPU-s zajszűrés: CUDA- és OptiX-híd a javított runnerben |
| 10 | A futó Toolbag a dokkon a Bottles ikonjával látszik, nem a sajátjával | A Toolbag saját ikonja látszik a dokkon |

## Ami kell hozzá

- [Bottles](https://usebottles.com) (Flatpak vagy natív)
- Egy bottle-be telepített Marmoset Toolbag (kipróbálva: Toolbag 5.03), programként felvéve a Bottlesben
- X11 asztal vagy XWayland. Kipróbálva: Rocky Linux 9.8 és 9.9, GNOME, X11.

**Tipp a Toolbag telepítőjéhez:** a Bottles (Flatpak) nem látja a Letöltések mappát. A telepítőt tedd olyan meghajtóra vagy mappába, amit a Bottles lát, vagy másold a bottle `drive_c` mappájába.

A Toolbag telepítője a végén újraindítást kér egy videókártya-időtúllépési (TDR) beállítás miatt. Wine alatt ez a beállítás nem csinál semmit, semmit nem kell újraindítani.

## Telepítés

1. Zárd be a Toolbaget.
2. Futtasd:
   ```sh
   sh install.sh
   ```
   Magától megkeresi azt a bottle-t, amelyikben a `toolbag.exe` van. Ha több ilyen van: `sh install.sh --bottle NÉV`.
3. Indítsd a Toolbaget a menüből vagy a dokkról.

**Bottles-frissítés után** a Bottles néha visszaállítja a bottle-t, és a képek megint nem nyílnak meg. Ilyenkor csak futtasd újra a szkriptet (`sh install.sh --bottle NÉV --yes`). Akárhányszor lefuttathatod.

### Egyszerre csak egy Toolbag

Ha elindítasz egy második Toolbaget, miközben egy már fut, a Bottles lefagy. A Bottles (Flatpak) minden indítást külön dobozban futtat, és a kettő összeakad. Az indító (`~/.local/bin/wine-for-marmoset-toolbag`) ezt megakadályozza: ha a Toolbag már fut vagy éppen indul, csak egy értesítést kapsz.

A szkript megkeresi azokat a menübejegyzéseket (`.desktop` fájlok a `~/.local/share/applications` mappában), amelyek ebből a bottle-ből indítják a Toolbaget, és átirányítja őket az indítóra, így a dokkon lévő ikonod is így működik. Ha nincs ilyen, létrehoz egy „Marmoset Toolbag” menüpontot.

Indítás előtt az indító bezárja ugyanennek a bottle-nek az esetleg bent maradt, halott Bottles dobozát is: amikor a Wine szolgáltatásai (services.exe, winedevice.exe …) még futnak, de a wineserver már nem. Enélkül a következő indítás ablak nélkül beragadhat. Olyan dobozt soha nem zár be, amiben még fut a wineserver, egy program vagy a Bottles ablaka.

Ha a Bottles ablakában a ▶ gombbal indítod a Toolbaget, az nincs védve.

Az értesítés sürgős, így a GNOME a teljes képernyős ablakok fölött is megmutatja. Addig marad kint, amíg be nem zárod.

### Natív fájlablakok és üzenetablakok

A Toolbag a régi windowsos fájlablakot (`GetOpenFileName`) használja, amit a Wine maga rajzol meg. A
`toolbag.exe` mellé tett kis `comdlg32.dll` ezt az újabb fajta fájlablakra irányítja, az pedig az
asztali portálon keresztül (mint bármelyik Flatpak program) az asztalod saját fájlválasztóját nyitja
meg. Ugyanez a DLL a Toolbag üzenetablakait GNOME-os ablakként mutatja, a Toolbag közepén. Ha valamit
nem tud így megjeleníteni, a régi Wine-os ablak jön, így semmi nem akad el.

A fájlválasztóban is csak az látszik a Toolbag számára, amit a Bottles lát (lásd *Ismert korlátok*).

Két ablakhibát is javít:

- **Minimalizálás után** a GNOME átméretezte a Toolbag ablakát, és a Toolbag kicsiként, a bal felső
  sarokba ragadva jött vissza. Most visszakapja a régi méretét és helyét.
- **Egy üres fekete doboz** néha a képernyő közepén maradt (minimalizálás után jelent meg). Ez egy
  rejtett Toolbag-ablak: a GNOME-nak néhány ezredmásodperccel a megjelenítése után kellett volna
  elrejtenie, és ezt lekéste. Most az indulás után és minden visszaállításkor újra elrejtődik.

### Gyors menük fekete villanás nélkül

A Toolbag a menüit és felugró ablakait külön DirectX 12-es ablakként rajzolja. A Wine-ban ezek a
GNOME számára „rendes” ablakok voltak: mindegyik megkapta a GNOME nyitóanimációját, elvette a fókuszt,
először a felső sáv alá került, aztán a helyére ugrott, és feketén látszott, amíg a Toolbag ki nem
rajzolta (0,1-0,6 mp). A menüsoron gyorsan végighúzva az egeret villódzott.

A bottle most a **soda-11.0-10-toolbag** runnert használja. Ez a soda-11.0-10 másolata (hard linkekkel,
nem foglal plusz helyet) egy javított X11-meghajtóval (`winex11.so`):

- a menüket és a felugró ablakokat a Toolbagre bízza, mint Windowson (nincs animáció, fókuszváltás,
  áthelyezés),
- egy felugró ablak láthatatlan marad, amíg a pixelei ki nem rajzolódnak, így soha nem látszik fekete
  dobozként,
- egy rejtett ablakot, amit a GNOME még mutat, újra elrejt.

A patch és a fordítás lépései az `src/winex11` mappában vannak (a Wine LGPL). A telepítő csak akkor
csinálja ezt meg, ha a bottle a változatlan soda-11.0-10 runnert használja (sha256-tal ellenőrzi).

Ami marad: a Toolbagnek magának 0,1-0,4 mp kell (ritkán 1 mp felett) egy új menü kirajzolásához. Ilyenkor
a menü egyszerűen kicsit később jelenik meg.

### GPU-s zajszűrés (NVIDIA)

A Toolbag GPU-s zajszűrője az NVIDIA OptiX. Ehhez az NVIDIA driver két Windows-os DLL-je kell: az
`nvcuda.dll` (CUDA) és az `nvoptix.dll`. A Wine-ban egyik sincs: az `nvcuda.dll`-je egy üres
helyettesítő, alapból kikapcsolva, ezért a Toolbag azt írja: *GPU denoising is not supported on this
machine*.

A 8. javítás runner-másolatában most két híd van a Linux-os driver saját könyvtáraihoz
(`libcuda.so.1`, `libnvoptix.so.1`, ezek minden NVIDIA driverben és a Flatpak NVIDIA runtime-ban is
megvannak):

- **nvcuda**: [SveSop/nvcuda](https://github.com/SveSop/nvcuda) (a Wine Stagingből, LGPL) egy javítással:
  a Toolbag DirectX 12-es képeket és fence-eket ad át a CUDA-nak, és a javítás ezeket a CUDA által
  értett Linux-os leírókká alakítja (a Wine D3DKMT-objektumain keresztül). Kikapcsolja az eredeti
  nvcuda egy automatikus szemafor-takarítását is, ami miatt a Toolbag összeomlott, ha GPU és CPU
  zajszűrés között váltottál.
- **nvoptix**: ehhez a csomaghoz készült. Átadja a Toolbagnek a driver OptiX-ét, és megtalálja az
  OptiX zajszűrő adatfájlját (`nvoptix.bin`) a Bottles sandboxában, ahol nem a szokásos helyen van.

A CUDA csak a `toolbag.exe`-nek van bekapcsolva. NVIDIA driver nélkül ez a lépés nem csinál semmit.

A GPU-t a sugárkövetett nézet terheli: kameramozgatás közben 90-100%-on dolgozik, a zajszűrő kb.
20-50 képkockát kap másodpercenként (RTX 3090, 4K kijelző). Kicsit lassabbnak érződhet, mint
Windowson, ez mozgás közben erősebb elmosódásként látszik. Amikor a kamera megáll, a kép tiszta.

### Az indító visszaállítja a beállításokat

A Bottles néha visszaállít egy bottle-t (például egy frissítés után). Az indító minden indítás előtt
ellenőrzi a 6-9. javítás beállításait, és visszateszi, ami hiányzik. Ez kb. 0,1 mp. Ehhez a telepítő
egy másolatát használja a `~/.local/share/wine-for-marmoset-toolbag` mappában.

### A Toolbag újraindítás után nem indul el (NVIDIA)

Az NVIDIA drivernek a Vulkan eszköz létrehozásához kell a `/dev/nvidia-uvm` eszközfájl. Ez minden újraindításkor eltűnik, és valaminek újra létre kell hoznia. A Bottles (Flatpak) doboza erre nem képes, ezért a fájl nélkül a Toolbag ezzel a hibával áll le: `Failed to create Vulkan device, vr -3`.

Az indító minden indítás előtt ellenőrzi ezt a fájlt, és az `nvidia-modprobe` programmal, az NVIDIA driver saját segédprogramjával létrehozza. Ehhez nem kell sudo, és egyetlen driverbeállítás sem változik. Ha nem tudja létrehozni, értesítést kapsz a futtatandó paranccsal. NVIDIA driver nélkül az indító kihagyja ezt az ellenőrzést.

Ha a Bottles ablakában a ▶ gombbal indítod a Toolbaget, ez az ellenőrzés is kimarad.

## Ezeket magadnak kell beállítani

### Felületméret (HiDPI / 4K)

A Toolbag jól működik a Wine saját méretezésével: a Bottlesben nyisd meg a bottle-t → **Settings → Display → DPI**. A 144 150%, a 192 200%. Utána indítsd újra a Toolbaget.

### Render kimeneti mappa

A Toolbag alapból a bottle saját Asztal mappájába menti a rendereket (`drive_c/users/FELHASZNÁLÓ/Desktop`), ami a bottle-ön belül rejtve van. A render beállításaiban állíts be olyan kimeneti mappát, amit Linuxról is látsz.

### Nézetablak sebessége

Ha a sugárkövetéses nézetablak lassú, a Toolbag beállításaiban emeld meg a ray tracing memóriakeretét.

## Eltávolítás

```sh
sh install.sh --uninstall
```

Visszaállítja a képek régi társításait, a fájlablak- és CUDA-beállításokat, a runnert és a menübejegyzéseidet,
és törli a hozzáadott fájlokat, a runner másolatát, az indítót és az ikont.

## Mit változtat

- A bottle `system.reg` fájljában (mentés: `system.reg.bak-wine-for-marmoset-toolbag`): a Wine képosztályainak (`pngfile`, `jpegfile`, `pjpegfile`, `giffile`) megnyitó parancsa, valamint egy új `hostimage` osztály a `.tga .exr .psd .tif .tiff .hdr` fájloknak a `winebrowser.exe "%1"` parancsot futtatja. A winebrowser átadja a fájlt a Linuxnak (`xdg-open`, Flatpakban az asztali portálon keresztül), így az alapértelmezett programodban nyílik meg.
- `~/.local/bin/wine-for-marmoset-toolbag`: a `bottles-cli`-vel indítja a Toolbaget, kivéve, ha már fut ebben a bottle-ben. NVIDIA driverrel előtte létrehozza a `/dev/nvidia-uvm` fájlt, ha hiányzik (újraindítás után eltűnik).
- Azok a menübejegyzések, amelyek ebből a bottle-ből indítják a Toolbaget, az indítóra mutató `Exec=` sort kapnak (mentés mellettük: `*.bak-wine-for-marmoset-toolbag`). Ha nincs ilyen: `~/.local/share/applications/wine-for-marmoset-toolbag.desktop`.
- Saját ikon a dokkon: a GNOME a Bottles Flatpakból jövő ablakot csak akkor mutatja egy menübejegyzés ikonjával, ha a bejegyzés fájlneve `com.usebottles.bottles.`-szal kezdődik, különben a Bottles ikonja látszik. Ezért a menübejegyzések ezt az előtagot kapják (`com.usebottles.bottles.<régi név>.desktop`; a dokkra rögzített ikon rögzítve marad, az eltávolítás pedig visszaadja a régi neveket), és egy `StartupWMClass=` sort az ablak nevével. A Proton-alapú runnerek (pl. a soda) minden ablakot ugyanazzal a névvel jelölnek (`steam_proton`), ezért a bottle kap egy `SteamAppId=toolbag` környezeti változót (a `bottle.yml`-ben), és a Toolbag ablakainak neve `steam_app_toolbag` lesz.
- A Toolbag ikonja a `toolbag.exe`-ből: `~/.local/share/icons/hicolor/256x256/apps/wine-for-marmoset-toolbag.png`.
- A `toolbag.exe` mellett: `comdlg32.dll`, `tbmsgbox.py`, `tbwmfix.py`. A bottle `system32` mappájában:
  `zbfiledlg.dll`, `zbfiledlg.py`.
- `system.reg` (mentés: `system.reg.bak-wine-for-marmoset-toolbag`): a fájlablak-osztályok
  (a FileOpenDialog/FileSaveDialog `InprocServer32` értéke) a `zbfiledlg.dll`-re mutatnak, és a `comdlg32`
  lekerül a `KnownDLLs` listáról (különben a Wine mindig a sajátját tölti be).
- `user.reg` (mentés: `user.reg.bak-wine-for-marmoset-toolbag`): `comdlg32` = `native,builtin`, csak a
  toolbag.exe-nek (`AppDefaults\toolbag.exe\DllOverrides`).
- A `soda-11.0-10-toolbag` runner a Bottles runners mappájában, és a bottle `bottle.yml` fájljában a
  `Runner:` sor. Ebben van az `nvcuda.dll` és az `nvoptix.dll` (`lib/wine/x86_64-windows`), valamint az
  `nvcuda.dll.so` és az `nvoptix.dll.so` (`lib/wine/x86_64-unix`) is.
- NVIDIA-val: `nvcuda.dll` és `nvoptix.dll` a bottle `system32` mappájában (Wine-helyettesítők, ezek
  töltik be a hidakat), és `user.reg`: `nvcuda` = `builtin`, csak a toolbag.exe-nek.
- `~/.local/share/wine-for-marmoset-toolbag`: a telepítő egy másolata, ezzel állítja vissza az indító a
  beállításokat.
- A régi értékek az eltávolításhoz a bottle mappájában, a `.wine-for-marmoset-toolbag.json` fájlban maradnak meg.

Egy-egy rész kikapcsolásához add hozzá a változót a Bottlesben (bottle → Settings → Environment
Variables): `TBFILEDLG_DISABLE=1` (fájlablakok), `TBMSGBOX_DISABLE=1` (üzenetablakok),
`TBWMFIX_DISABLE=1` (minimalizálás és fekete doboz), `WINE_X11_UNMANAGED_POPUPS=0` és
`WINE_X11_SHOW_AFTER_CONTENT=0` (menük). A sima runnerhez a bottle beállításaiban válaszd a
soda-11.0-10-et (ez a GPU-s zajszűrést is kikapcsolja).

A CUDA- és OptiX-híd forrása az `src/nvcuda` és az `src/nvoptix` mappában van, a fordítás lépései az
`src/README.md`-ben. Hibakereső kimenet: `WINEDEBUG=trace+nvcuda,trace+nvoptix`.

## Tesztgép

**Szoftver**

| | Verzió |
|---|---|
| Marmoset Toolbag | 5.03 |
| Bottles | 67.12 (Flatpak, GNOME Platform 50 runtime) |
| Wine runner | soda-11.0-10 (Wine 11.0), és a belőle készült soda-11.0-10-toolbag |
| Bottle | Application környezet, Windows 10, DXVK 3.1.1, VKD3D-Proton 3.0.1, DXVK-NVAPI 0.9.2, dedikált GPU bekapcsolva, sync: fsync |
| Rendszer | Rocky Linux 9.8 (kernel 5.14.0-687.61.1) és 9.9 (kernel 5.14.0-741.37.1) |
| Asztal | GNOME 40.10, **X11** (Xorg 1.20.11), xdg-desktop-portal-gnome 41.2 |
| Videókártya-meghajtó | NVIDIA 580.178.04 (open kernel module) |

**Hardver**

| | |
|---|---|
| Processzor | AMD Ryzen 9 5900X (12 mag / 24 szál) |
| Memória | 128 GB |
| Videókártya | NVIDIA GeForce RTX 3090 |
| Kijelző | 2 × 4K (3840 × 2160), 60 Hz |

Rendereléskor a Toolbag teljesen kihasználja a videókártyát (100%-os terhelés; egy tesztjelenet a 24 GB videómemóriából kb. 11 GB-ot használt), tehát nem a Wine a szűk keresztmetszet. AMD/Intel videókártyával, Waylanddel (XWayland), KDE-vel és más disztribúciókkal nincs kipróbálva.

## Ismert korlátok

- Egyszerre csak egy Toolbag futhat, és ez csak akkor van védve, ha az indítón keresztül indítod (lásd *Egyszerre csak egy Toolbag*).
- A Toolbag csak azokat a mappákat látja, amelyekhez a Bottlesnek van hozzáférése (továbbiakat a Flatseallel adhatsz hozzá).
- A menüjavításokhoz és a GPU-s zajszűréshez a soda-11.0-10 runner kell. Más runnerrel az 1-7. javítás
  továbbra is működik.
- A GPU-s zajszűrés csak NVIDIA-n működik (OptiX). Más GPU-n használd a CPU-s zajszűrést.
- A Toolbag File menüjében az utolsó sor (Quit) le van vágva, és görgetősáv jelenik meg. Ez a
  javítások előtt is így volt.

## Licenc

A szkriptek és az ehhez a csomaghoz írt kód (`installer.py`, `install.sh`, `files/launch.sh`,
`files/*.py`, `src/comdlg32`, `src/zbfiledlg`, `src/nvoptix` és a belőlük fordított DLL-ek) MIT-licencűek,
lásd [LICENSE](LICENSE).

Két fájl a Wine-ból készül, ezek a **GNU Lesser General Public License 2.1 vagy újabb** alatt vannak,
lásd [COPYING.LGPL](COPYING.LGPL):

- `files/winex11.so`: a Wine X11-drivere a [ValveSoftware/wine](https://github.com/ValveSoftware/wine)
  `0509a0b64a4852741364c95bcdc67ae8f74ef11d` commitjából, a `src/winex11/winex11-toolbag.patch` javítással.
- `files/nvcuda.dll`, `files/nvcuda.dll.so`: [SveSop/nvcuda](https://github.com/SveSop/nvcuda) (a Wine
  Stagingből) `86bd2deff92e5e8f52e70d3e019f80e50db3558c` commit, a `src/nvcuda/nvcuda-d3dkmt.patch`
  javítással, ugyanannak a Valve Wine commitnak a `server_protocol.h` fájljával fordítva.

Ezek teljes forrása a megadott commitok nyilvános forrása és az `src/` mappában levő javítások; a
fordítás lépései az [src/README.md](src/README.md)-ben vannak. Szabadon módosíthatod és újrafordíthatod
őket, és lecserélheted a `files/` mappában levő fájlokat.
