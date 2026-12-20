#!/usr/bin/python3
# Unmaps the given X windows if they are still mapped. Called by the Toolbag comdlg32 proxy
# with the X windows of Toolbag's hidden windows (see wmfix.c).
import ctypes, sys

class XWindowAttributes(ctypes.Structure):
    _fields_ = [('x', ctypes.c_int), ('y', ctypes.c_int), ('width', ctypes.c_int), ('height', ctypes.c_int),
                ('border_width', ctypes.c_int), ('depth', ctypes.c_int), ('visual', ctypes.c_void_p),
                ('root', ctypes.c_ulong), ('c_class', ctypes.c_int), ('bit_gravity', ctypes.c_int),
                ('win_gravity', ctypes.c_int), ('backing_store', ctypes.c_int), ('backing_planes', ctypes.c_ulong),
                ('backing_pixel', ctypes.c_ulong), ('save_under', ctypes.c_int), ('colormap', ctypes.c_ulong),
                ('map_installed', ctypes.c_int), ('map_state', ctypes.c_int), ('all_event_masks', ctypes.c_long),
                ('your_event_mask', ctypes.c_long), ('do_not_propagate_mask', ctypes.c_long),
                ('override_redirect', ctypes.c_int), ('screen', ctypes.c_void_p)]

IsViewable = 2
x = ctypes.CDLL('libX11.so.6')
x.XOpenDisplay.restype = ctypes.c_void_p
x.XOpenDisplay.argtypes = [ctypes.c_char_p]
x.XDefaultScreen.argtypes = [ctypes.c_void_p]
x.XGetWindowAttributes.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.POINTER(XWindowAttributes)]
x.XWithdrawWindow.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.c_int]
x.XSync.argtypes = [ctypes.c_void_p, ctypes.c_int]
x.XSetErrorHandler.argtypes = [ctypes.c_void_p]
handler = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p)(lambda d, e: 0)  # window gone: ignore
x.XSetErrorHandler(ctypes.cast(handler, ctypes.c_void_p))

dpy = x.XOpenDisplay(None)
if not dpy:
    sys.exit(0)
screen = x.XDefaultScreen(dpy)
for arg in sys.argv[1:]:
    try:
        xid = int(arg, 16)
    except ValueError:
        continue
    attr = XWindowAttributes()
    if x.XGetWindowAttributes(dpy, xid, ctypes.byref(attr)) and attr.map_state == IsViewable \
            and not attr.override_redirect:
        x.XWithdrawWindow(dpy, xid, screen)
x.XSync(dpy, 0)
