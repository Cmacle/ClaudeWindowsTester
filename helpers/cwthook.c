// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 Cmacle and contributors
/* cwt-hook.dll - global WH_CALLWNDPROC hook loaded by cwt-taskbar.exe.
 *
 * Wine fills WM_GETMINMAXINFO from the full screen and a 6 px frame, so maximized windows
 * cover the taskbar and stop 4 px short of the right edge. Windows 11 uses the work area
 * inflated by the window's frame (8 px). Wine 9 hands hooks a copy of the message data, so
 * the hook can't edit the struct directly; instead it subclasses each top-level resizable
 * window once (comctl32 SetWindowSubclass, in the window's own thread). The subclass writes
 * the Windows 11 defaults and then calls the app's procedure, which can still override them,
 * exactly as on Windows.
 * Build: x86_64-w64-mingw32-gcc -O2 -shared -s cwthook.c -o cwt-hook.dll -lcomctl32
 */
#include <windows.h>
#include <commctrl.h>

#define CWT_SUBCLASS_ID 0xC3711

static int wants_fix(HWND h) {
    LONG st = GetWindowLongW(h, GWL_STYLE);
    return (st & WS_CAPTION) == WS_CAPTION && !(st & WS_CHILD) && (st & WS_THICKFRAME);
}

/* Wine keeps SPI_SETWORKAREA per process, so give every process the work area the cwt
 * taskbar reserves (screen minus the bar), as Windows does system-wide. */
static void sync_work_area(void) {
    HWND bar = FindWindowW(L"CwtTaskbar", NULL);
    RECT wa = {0, 0, GetSystemMetrics(SM_CXSCREEN), GetSystemMetrics(SM_CYSCREEN)}, cur, br;
    if (bar && IsWindowVisible(bar) && GetWindowRect(bar, &br)) wa.bottom = br.top;
    SystemParametersInfoW(SPI_GETWORKAREA, 0, &cur, 0);
    if (!EqualRect(&wa, &cur)) SystemParametersInfoW(SPI_SETWORKAREA, 0, &wa, 0);
}

static void windows_minmax(HWND h, MINMAXINFO *mmi) {
    LONG st = GetWindowLongW(h, GWL_STYLE);
    RECT wa;
    sync_work_area();
    SystemParametersInfoW(SPI_GETWORKAREA, 0, &wa, 0);
    RECT f = {0, 0, 0, 0};
    AdjustWindowRectEx(&f, (st & ~WS_CAPTION) | WS_BORDER | WS_DLGFRAME, FALSE, GetWindowLongW(h, GWL_EXSTYLE));
    int fx = -f.left;
    mmi->ptMaxPosition.x = wa.left - fx;
    mmi->ptMaxPosition.y = wa.top - fx;
    mmi->ptMaxSize.x = wa.right - wa.left + 2 * fx;
    mmi->ptMaxSize.y = wa.bottom - wa.top + 2 * fx;
    mmi->ptMaxTrackSize.x = GetSystemMetrics(SM_CXVIRTUALSCREEN) + 2 * fx;
    mmi->ptMaxTrackSize.y = GetSystemMetrics(SM_CYVIRTUALSCREEN) + 2 * fx;
}

static LRESULT CALLBACK Sub(HWND h, UINT m, WPARAM wp, LPARAM lp, UINT_PTR id, DWORD_PTR data) {
    (void)id; (void)data;
    if (m == WM_GETMINMAXINFO && lp && wants_fix(h)) windows_minmax(h, (MINMAXINFO *)lp);
    if (m == WM_NCDESTROY) RemoveWindowSubclass(h, Sub, CWT_SUBCLASS_ID);
    return DefSubclassProc(h, m, wp, lp);
}

__declspec(dllexport) LRESULT CALLBACK CwtCallWndProc(int code, WPARAM wp, LPARAM lp) {
    if (code == HC_ACTION) {
        CWPSTRUCT *c = (CWPSTRUCT *)lp;
        HWND h = c->hwnd;
        if (c->message != WM_NCDESTROY && h && GetAncestor(h, GA_ROOT) == h && wants_fix(h)) {
            DWORD_PTR d;
            if (!GetWindowSubclass(h, Sub, CWT_SUBCLASS_ID, &d)) {
                static int once;
                if (!once) {   /* Windows defaults Wine keeps per process */
                    once = 1;
                    SystemParametersInfoW(SPI_SETFLATMENU, 0, (PVOID)TRUE, 0);
                    SystemParametersInfoW(SPI_SETKEYBOARDCUES, 0, (PVOID)FALSE, 0);
                }
                sync_work_area();
                SetWindowSubclass(h, Sub, CWT_SUBCLASS_ID, 0);
            }
        }
    }
    return CallNextHookEx(NULL, code, wp, lp);
}

BOOL WINAPI DllMain(HINSTANCE h, DWORD reason, LPVOID r) {
    (void)h; (void)reason; (void)r;
    return TRUE;
}
