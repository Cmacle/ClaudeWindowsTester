// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 Cmacle and contributors
/* winlist.exe - prints top-level windows, topmost first (EnumWindows z-order), one
 * tab-separated line each:
 *   hwnd pid x y w h client_x client_y client_w client_h foreground style exstyle owner
 *   zoomed iconic visible dwm class title
 * dwm lists DwmSetWindowAttribute values recorded by cwt's dwmapi shim as id=hex,... or "-".
 * Coordinates are Win32 screen coordinates, which match the Xvfb screen when Wine's
 * virtual desktop fills the screen at 0,0. style/exstyle/owner are hex.
 *
 *   winlist.exe            visible windows with a non-empty rect (no desktop/tray)
 *   winlist.exe --all      every top-level window
 *   winlist.exe --icons D  also write each listed window's small icon to D\<hwnd>.rgba
 *                          (16x16, 8-bit RGBA, straight alpha)
 * Build: x86_64-w64-mingw32-gcc -O2 -municode winlist.c -o winlist.exe -lgdi32
 */
#include <windows.h>
#include <stdio.h>

static int g_all;
static const wchar_t *g_icondir;

static void put_utf8(const wchar_t *s) {
    char buf[1024];
    int n = WideCharToMultiByte(CP_UTF8, 0, s, -1, buf, sizeof buf, NULL, NULL);
    if (n <= 0) buf[0] = 0;
    for (char *p = buf; *p; p++) if (*p == '\t' || *p == '\n' || *p == '\r') *p = ' ';
    fputs(buf, stdout);
}

static void put_dwm(HWND h) {
    static const DWORD ids[] = {20, 33, 34, 35, 36, 38, 1000};
    int n = 0;
    for (unsigned i = 0; i < sizeof ids / sizeof ids[0]; i++) {
        wchar_t name[32]; wsprintfW(name, L"cwt.dwm.%lu", ids[i]);
        ULONG_PTR p = (ULONG_PTR)GetPropW(h, name);
        if (p & (1ULL << 40)) printf("%s%lu=%lx", n++ ? "," : "", ids[i], (unsigned long)(p & 0xffffffffULL));
    }
    if (!n) putchar('-');
}

static HICON small_icon(HWND h) {
    HICON ic = NULL;
    DWORD_PTR r = 0;
    if (SendMessageTimeoutW(h, WM_GETICON, ICON_SMALL2, 0, SMTO_ABORTIFHUNG, 200, &r) && r) ic = (HICON)r;
    if (!ic && SendMessageTimeoutW(h, WM_GETICON, ICON_SMALL, 0, SMTO_ABORTIFHUNG, 200, &r) && r) ic = (HICON)r;
    if (!ic && SendMessageTimeoutW(h, WM_GETICON, ICON_BIG, 0, SMTO_ABORTIFHUNG, 200, &r) && r) ic = (HICON)r;
    if (!ic) ic = (HICON)GetClassLongPtrW(h, GCLP_HICONSM);
    if (!ic) ic = (HICON)GetClassLongPtrW(h, GCLP_HICON);
    if (!ic) ic = LoadIconW(NULL, (LPCWSTR)IDI_APPLICATION);
    return ic;
}

/* Draw the icon on black and on white and recover straight alpha from the difference,
 * which works for 32-bit alpha icons and old mask icons alike. */
static void dump_icon(HWND h) {
    HICON ic = small_icon(h);
    if (!ic) return;
    const int N = 16;
    BITMAPINFO bi = {0};
    bi.bmiHeader.biSize = sizeof bi.bmiHeader;
    bi.bmiHeader.biWidth = N; bi.bmiHeader.biHeight = -N;
    bi.bmiHeader.biPlanes = 1; bi.bmiHeader.biBitCount = 32;
    HDC dc = CreateCompatibleDC(NULL);
    unsigned char *pb, *pw;
    HBITMAP bb = CreateDIBSection(dc, &bi, DIB_RGB_COLORS, (void **)&pb, NULL, 0);
    HBITMAP bw = CreateDIBSection(dc, &bi, DIB_RGB_COLORS, (void **)&pw, NULL, 0);
    RECT r = {0, 0, N, N};
    HGDIOBJ old = SelectObject(dc, bb);
    FillRect(dc, &r, (HBRUSH)GetStockObject(BLACK_BRUSH));
    DrawIconEx(dc, 0, 0, ic, N, N, 0, NULL, DI_NORMAL);
    SelectObject(dc, bw);
    FillRect(dc, &r, (HBRUSH)GetStockObject(WHITE_BRUSH));
    DrawIconEx(dc, 0, 0, ic, N, N, 0, NULL, DI_NORMAL);
    GdiFlush();
    unsigned char out[16 * 16 * 4];
    for (int i = 0; i < N * N; i++) {
        int a = 255 - (pw[i * 4 + 1] - pb[i * 4 + 1]);
        if (a < 0) a = 0;
        if (a > 255) a = 255;
        for (int c = 0; c < 3; c++) {
            int v = a ? pb[i * 4 + 2 - c] * 255 / a : 0;   /* un-premultiply, BGR -> RGB */
            out[i * 4 + c] = (unsigned char)(v > 255 ? 255 : v);
        }
        out[i * 4 + 3] = (unsigned char)a;
    }
    SelectObject(dc, old);
    DeleteObject(bb); DeleteObject(bw); DeleteDC(dc);
    wchar_t path[MAX_PATH];
    swprintf(path, MAX_PATH, L"%ls\\%p.rgba", g_icondir, (void *)h);
    FILE *f = _wfopen(path, L"wb");
    if (f) { fwrite(out, 1, sizeof out, f); fclose(f); }
}

static BOOL CALLBACK cb(HWND h, LPARAM unused) {
    (void)unused;
    BOOL vis = IsWindowVisible(h);
    if (!g_all && !vis) return TRUE;
    RECT r; GetWindowRect(h, &r);
    if (!g_all && (r.right - r.left <= 0 || r.bottom - r.top <= 0)) return TRUE;
    wchar_t title[512] = L"", cls[256] = L"";
    GetWindowTextW(h, title, 512);
    GetClassNameW(h, cls, 256);
    if (!g_all && (!lstrcmpW(cls, L"Progman") || !lstrcmpW(cls, L"Shell_TrayWnd"))) return TRUE;
    DWORD pid = 0; GetWindowThreadProcessId(h, &pid);
    RECT c; GetClientRect(h, &c);
    POINT o = {0, 0}; ClientToScreen(h, &o);
    printf("%p\t%lu\t%ld\t%ld\t%ld\t%ld\t%ld\t%ld\t%ld\t%ld\t%d\t%lx\t%lx\t%p\t%d\t%d\t%d\t",
           (void *)h, pid, r.left, r.top, r.right - r.left, r.bottom - r.top,
           o.x, o.y, c.right, c.bottom, GetForegroundWindow() == h,
           (unsigned long)GetWindowLongW(h, GWL_STYLE), (unsigned long)GetWindowLongW(h, GWL_EXSTYLE),
           (void *)GetWindow(h, GW_OWNER), IsZoomed(h), IsIconic(h), vis);
    put_dwm(h); putchar('\t');
    put_utf8(cls); putchar('\t'); put_utf8(title); putchar('\n');
    if (g_icondir && vis) dump_icon(h);
    return TRUE;
}

int wmain(int argc, wchar_t **argv) {
    for (int i = 1; i < argc; i++) {
        if (!lstrcmpW(argv[i], L"--all")) g_all = 1;
        else if (!lstrcmpW(argv[i], L"--icons") && i + 1 < argc) g_icondir = argv[++i];
    }
    {   /* first line: live metrics used by cwt's compositor */
        HDC dc = GetDC(NULL);
        printf("#metrics\t%d\t%d\t%d\t%d\t%d\t%d\n", GetSystemMetrics(SM_CYCAPTION), GetSystemMetrics(SM_CXSIZE),
               GetSystemMetrics(SM_CYSMCAPTION), GetSystemMetrics(SM_CXSMSIZE), GetSystemMetrics(SM_CXFRAME),
               GetDeviceCaps(dc, LOGPIXELSY));
        ReleaseDC(NULL, dc);
    }
    EnumWindows(cb, 0);
    fflush(stdout);
    return 0;
}
