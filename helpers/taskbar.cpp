// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 Cmacle and contributors
// cwt-taskbar.exe - a Windows 11-style taskbar for cwt's Wine desktop.
//  - hides Wine's own Shell_TrayWnd and reserves the bottom 48 px as the work area, so
//    maximized windows stop above the taskbar as they do on Windows 11
//  - draws centred start / search / running-app buttons and a clock (GDI+, antialiased)
//  - clicking an app button activates it, or minimizes it if it is already active
//  - applies a few Windows defaults at startup: flat menus, hidden keyboard cues
// Build: x86_64-w64-mingw32-g++ -O2 -static -municode -mwindows taskbar.cpp -o cwt-taskbar.exe -lgdiplus -lgdi32
#include <windows.h>
#include <gdiplus.h>
#include <string>
#include <vector>

using namespace Gdiplus;

static const int LH = 48;          // logical (96-dpi) bar height
static const int SLOT = 44;
static float K = 1.0f;             // DPI scale
static int H = 48;                 // physical bar height
static HWND g_bar;
static std::vector<HWND> g_apps;
static HWND g_active;
static int g_hot = -1;
static RECT g_slots[64];
static int g_nslots;
static int g_appFirst;     // index of first app slot in g_slots
static wchar_t g_clock[64];
static wchar_t g_export[MAX_PATH];   // where to write the rendered bar for cwt's compositor

static bool is_app_window(HWND h) {
    if (h == g_bar || !IsWindowVisible(h)) return false;
    if (GetWindow(h, GW_OWNER)) return false;
    LONG ex = GetWindowLongW(h, GWL_EXSTYLE);
    if (ex & WS_EX_TOOLWINDOW) return false;
    wchar_t cls[64]; GetClassNameW(h, cls, 64);
    if (!lstrcmpW(cls, L"Shell_TrayWnd") || !lstrcmpW(cls, L"Progman")) return false;
    if (ex & WS_EX_APPWINDOW) return true;
    return GetWindowTextLengthW(h) > 0 && (GetWindowLongW(h, GWL_STYLE) & WS_CAPTION) == WS_CAPTION;
}

static BOOL CALLBACK collect(HWND h, LPARAM) {
    if (is_app_window(h)) g_apps.push_back(h);
    return TRUE;
}

static HICON big_icon(HWND h) {
    DWORD_PTR r = 0;
    if (SendMessageTimeoutW(h, WM_GETICON, ICON_BIG, 0, SMTO_ABORTIFHUNG, 100, &r) && r) return (HICON)r;
    HICON ic = (HICON)GetClassLongPtrW(h, GCLP_HICON);
    if (ic) return ic;
    if (SendMessageTimeoutW(h, WM_GETICON, ICON_SMALL2, 0, SMTO_ABORTIFHUNG, 100, &r) && r) return (HICON)r;
    ic = (HICON)GetClassLongPtrW(h, GCLP_HICONSM);
    return ic ? ic : LoadIconW(nullptr, (LPCWSTR)IDI_APPLICATION);
}

static void apply_shell_state() {
    HWND tray = FindWindowW(L"Shell_TrayWnd", nullptr);
    if (tray && IsWindowVisible(tray)) ShowWindow(tray, SW_HIDE);
    int sw = GetSystemMetrics(SM_CXSCREEN), sh = GetSystemMetrics(SM_CYSCREEN);
    RECT want = {0, 0, sw, sh - H}, cur;
    SystemParametersInfoW(SPI_GETWORKAREA, 0, &cur, 0);
    if (!EqualRect(&want, &cur)) SystemParametersInfoW(SPI_SETWORKAREA, 0, &want, SPIF_SENDCHANGE);
    SetWindowPos(g_bar, HWND_TOPMOST, 0, sh - H, sw, H, SWP_NOACTIVATE);
}

// Wine sizes maximized windows from the full screen and its own 6 px frame. Windows 11
// uses the work area inflated by the window's frame (8 px), so fix the geometry up.
static BOOL CALLBACK fix_max(HWND h, LPARAM) {
    if (!IsWindowVisible(h) || !IsZoomed(h) || h == g_bar) return TRUE;
    LONG st = GetWindowLongW(h, GWL_STYLE);
    if ((st & WS_CAPTION) != WS_CAPTION || (st & WS_CHILD)) return TRUE;
    RECT wa; SystemParametersInfoW(SPI_GETWORKAREA, 0, &wa, 0);
    RECT f = {0, 0, 0, 0};
    AdjustWindowRectEx(&f, (st & ~WS_CAPTION) | WS_BORDER | WS_DLGFRAME, FALSE, GetWindowLongW(h, GWL_EXSTYLE));
    int fx = -f.left;            /* 8 with cwt's metrics */
    RECT want = {wa.left - fx, wa.top - fx, wa.right + fx, wa.bottom + fx}, cur;
    GetWindowRect(h, &cur);
    if (!EqualRect(&want, &cur))
        SetWindowPos(h, nullptr, want.left, want.top, want.right - want.left, want.bottom - want.top,
                     SWP_NOZORDER | SWP_NOACTIVATE | SWP_NOOWNERZORDER);
    return TRUE;
}

static std::vector<HWND> g_prevApps;
static HWND g_prevActive;
static wchar_t g_prevClock[64];

static void refresh() {
    g_apps.clear();
    EnumWindows(collect, 0);
    HWND fg = GetForegroundWindow();
    g_active = nullptr;
    for (HWND h : g_apps) if (h == fg) g_active = h;
    SYSTEMTIME t; GetLocalTime(&t);
    int hr = t.wHour % 12 ? t.wHour % 12 : 12;
    swprintf(g_clock, 64, L"%d:%02d %ls\n%d/%d/%d", hr, t.wMinute, t.wHour < 12 ? L"AM" : L"PM",
             t.wMonth, t.wDay, t.wYear);
    if (g_apps != g_prevApps || g_active != g_prevActive || lstrcmpW(g_clock, g_prevClock)) {
        g_prevApps = g_apps; g_prevActive = g_active; lstrcpyW(g_prevClock, g_clock);
        InvalidateRect(g_bar, nullptr, FALSE);
    }
}

static void rrect(GraphicsPath &p, REAL x, REAL y, REAL w, REAL h, REAL r) {
    p.AddArc(x, y, 2 * r, 2 * r, 180, 90);
    p.AddArc(x + w - 2 * r, y, 2 * r, 2 * r, 270, 90);
    p.AddArc(x + w - 2 * r, y + h - 2 * r, 2 * r, 2 * r, 0, 90);
    p.AddArc(x, y + h - 2 * r, 2 * r, 2 * r, 90, 90);
    p.CloseFigure();
}

static void fill_rrect(Graphics &g, const Color &c, REAL x, REAL y, REAL w, REAL h, REAL r) {
    GraphicsPath p; rrect(p, x, y, w, h, r);
    SolidBrush b(c); g.FillPath(&b, &p);
}

static void paint(HDC hdc, int pw) {
    int w = pw;
    HDC mem = CreateCompatibleDC(hdc);
    HBITMAP bmp = CreateCompatibleBitmap(hdc, pw, H);
    HGDIOBJ old = SelectObject(mem, bmp);
    {
        Graphics g(mem);
        g.ScaleTransform(K, K);
        w = (int)(w / K + 0.5);
        g.SetSmoothingMode(SmoothingModeAntiAlias);
        g.SetTextRenderingHint(TextRenderingHintAntiAliasGridFit);
        SolidBrush bg(Color(255, 238, 242, 248));
        g.FillRectangle(&bg, 0, 0, w, LH);
        Pen top(Color(255, 214, 219, 227), 1.0f / K);
        g.DrawLine(&top, 0.0f, 0.5f / K, (REAL)w, 0.5f / K);

        // centred group: start, search box, apps
        const int searchW = 180;
        int n = (int)g_apps.size();
        int total = SLOT + 4 + searchW + 4 + n * SLOT;
        int x = (w - total) / 2;
        g_nslots = 0;
        auto hotbg = [&](int i, RECT r) {
            if (i == g_hot)
                fill_rrect(g, Color(255, 250, 251, 253), (REAL)r.left, (REAL)r.top, (REAL)(r.right - r.left),
                           (REAL)(r.bottom - r.top), 4);
        };
        // start button: a neutral 3x3 "apps" grid (not a trademarked logo)
        RECT sr = {x, 4, x + SLOT, LH - 4};
        g_slots[g_nslots] = sr; hotbg(g_nslots, sr); g_nslots++;
        for (int iy = 0; iy < 3; iy++)
            for (int ix = 0; ix < 3; ix++)
                fill_rrect(g, Color(255, 0, 103, 192), (REAL)(x + 13 + ix * 7), (REAL)(13 + iy * 7), 5, 5, 1.5f);
        x += SLOT + 4;
        // search box
        RECT qr = {x, 8, x + searchW, LH - 8};
        g_slots[g_nslots] = qr; g_nslots++;
        {
            GraphicsPath p; rrect(p, (REAL)qr.left + 0.5f, (REAL)qr.top + 0.5f, (REAL)searchW - 1, (REAL)(qr.bottom - qr.top) - 1, 15.5f);
            SolidBrush b(Color(255, 252, 252, 253)); g.FillPath(&b, &p);
            Pen pb(Color(255, 222, 226, 232)); g.DrawPath(&pb, &p);
            Pen lens(Color(255, 70, 70, 70), 1.4f);
            g.DrawEllipse(&lens, (REAL)qr.left + 13, (REAL)qr.top + 10, 9.0f, 9.0f);
            g.DrawLine(&lens, (REAL)qr.left + 21, (REAL)qr.top + 18, (REAL)qr.left + 25, (REAL)qr.top + 22);
            FontFamily ff(L"Segoe UI");
            Font f(&ff, 12, FontStyleRegular, UnitPixel);
            SolidBrush tb(Color(255, 96, 96, 96));
            g.DrawString(L"Search", -1, &f, PointF((REAL)qr.left + 34, (REAL)qr.top + 7), &tb);
        }
        x += searchW + 4;
        g_appFirst = g_nslots;
        for (int i = 0; i < n && g_nslots < 64; i++) {
            RECT r = {x, 4, x + SLOT, LH - 4};
            g_slots[g_nslots] = r;
            bool act = g_apps[i] == g_active;
            if (act)
                fill_rrect(g, Color(255, 250, 251, 253), (REAL)r.left, (REAL)r.top, SLOT, (REAL)(LH - 8), 4);
            else
                hotbg(g_nslots, r);
            HICON ic = big_icon(g_apps[i]);
            HDC gdc = g.GetHDC();
            int isz = (int)(24 * K + 0.5f);
            DrawIconEx(gdc, (int)((x + (SLOT - 24) / 2) * K + 0.5f), (int)(((LH - 24) / 2 - 1) * K + 0.5f), ic,
                       isz, isz, 0, nullptr, DI_NORMAL);
            g.ReleaseHDC(gdc);
            if (act) fill_rrect(g, Color(255, 0, 103, 192), (REAL)(x + SLOT / 2 - 8), (REAL)(LH - 7), 16, 3, 1.5f);
            else fill_rrect(g, Color(255, 140, 140, 140), (REAL)(x + SLOT / 2 - 3), (REAL)(LH - 7), 6, 3, 1.5f);
            g_nslots++;
            x += SLOT;
        }
        // clock
        FontFamily ff(L"Segoe UI");
        Font f(&ff, 12, FontStyleRegular, UnitPixel);
        SolidBrush tb(Color(255, 26, 26, 26));
        StringFormat sf; sf.SetAlignment(StringAlignmentFar); sf.SetLineAlignment(StringAlignmentCenter);
        RectF cr((REAL)(w - 120), 0, 108, (REAL)LH);
        g.DrawString(g_clock, -1, &f, cr, &sf, &tb);
        // tray chevron
        Pen cp(Color(255, 60, 60, 60), 1.2f);
        REAL cx = (REAL)(w - 150), cy = LH / 2.0f;
        g.DrawLine(&cp, cx - 4, cy + 2, cx, cy - 2);
        g.DrawLine(&cp, cx, cy - 2, cx + 4, cy + 2);
    }
    w = pw;
    BitBlt(hdc, 0, 0, w, H, mem, 0, 0, SRCCOPY);
    if (g_export[0]) {
        // Export the bar as "W H" + 32-bit BGRA rows. Wine's X stacking can let a maximized
        // window's hidden bottom frame overdraw the bar; cwt's compositor (playing DWM) pastes
        // these pixels instead, as Windows would show them.
        std::vector<unsigned char> px((size_t)w * H * 4);
        BITMAPINFO bi = {};
        bi.bmiHeader.biSize = sizeof bi.bmiHeader; bi.bmiHeader.biWidth = w; bi.bmiHeader.biHeight = -H;
        bi.bmiHeader.biPlanes = 1; bi.bmiHeader.biBitCount = 32;
        SelectObject(mem, old);
        GetDIBits(mem, bmp, 0, H, px.data(), &bi, DIB_RGB_COLORS);
        old = SelectObject(mem, bmp);
        wchar_t tmp[MAX_PATH]; swprintf(tmp, MAX_PATH, L"%ls.tmp", g_export);
        HANDLE f = CreateFileW(tmp, GENERIC_WRITE, 0, nullptr, CREATE_ALWAYS, 0, nullptr);
        if (f != INVALID_HANDLE_VALUE) {
            DWORD n; int hdr[2] = {w, H};
            WriteFile(f, hdr, sizeof hdr, &n, nullptr);
            WriteFile(f, px.data(), (DWORD)px.size(), &n, nullptr);
            CloseHandle(f);
            MoveFileExW(tmp, g_export, MOVEFILE_REPLACE_EXISTING);
        }
    }
    SelectObject(mem, old);
    DeleteObject(bmp);
    DeleteDC(mem);
}

static int hit(int x, int y) {
    POINT p = {(LONG)(x / K), (LONG)(y / K)};
    for (int i = 0; i < g_nslots; i++) if (PtInRect(&g_slots[i], p)) return i;
    return -1;
}

static LRESULT CALLBACK Proc(HWND h, UINT m, WPARAM w, LPARAM l) {
    switch (m) {
    case WM_CREATE: SetTimer(h, 1, 100, nullptr); return 0;
    case WM_TIMER: apply_shell_state(); EnumWindows(fix_max, 0); refresh(); return 0;
    case WM_MOUSEACTIVATE: return MA_NOACTIVATE;
    case WM_MOUSEMOVE: {
        int i = hit((short)LOWORD(l), (short)HIWORD(l));
        if (i != g_hot) { g_hot = i; InvalidateRect(h, nullptr, FALSE); }
        TRACKMOUSEEVENT t = {sizeof t, TME_LEAVE, h, 0}; TrackMouseEvent(&t);
        return 0;
    }
    case WM_MOUSELEAVE: g_hot = -1; InvalidateRect(h, nullptr, FALSE); return 0;
    case WM_LBUTTONUP: {
        int i = hit((short)LOWORD(l), (short)HIWORD(l)) - g_appFirst;
        if (i >= 0 && i < (int)g_apps.size()) {
            HWND a = g_apps[i];
            if (a == g_active && !IsIconic(a)) ShowWindow(a, SW_MINIMIZE);
            else {
                if (IsIconic(a)) ShowWindow(a, SW_RESTORE);
                SetForegroundWindow(a);
            }
            refresh();
        }
        return 0;
    }
    case WM_PAINT: {
        PAINTSTRUCT ps; HDC dc = BeginPaint(h, &ps);
        RECT r; GetClientRect(h, &r);
        paint(dc, r.right);
        EndPaint(h, &ps);
        return 0;
    }
    case WM_ERASEBKGND: return 1;
    }
    return DefWindowProcW(h, m, w, l);
}

int WINAPI wWinMain(HINSTANCE inst, HINSTANCE, LPWSTR cmd, int) {
    if (cmd && *cmd) lstrcpynW(g_export, cmd, MAX_PATH);
    if (FindWindowW(L"CwtTaskbar", nullptr)) return 0;   // one per desktop
    SetProcessDPIAware();
    { HDC dc = GetDC(nullptr); K = GetDeviceCaps(dc, LOGPIXELSY) / 96.0f; ReleaseDC(nullptr, dc); }
    H = (int)(LH * K + 0.5f);
    GdiplusStartupInput gsi; ULONG_PTR tok; GdiplusStartup(&tok, &gsi, nullptr);
    // global WM_GETMINMAXINFO fix-up (cwt-hook.dll next to this exe)
    wchar_t path[MAX_PATH];
    GetModuleFileNameW(nullptr, path, MAX_PATH);
    wchar_t *slash = wcsrchr(path, L'\\');
    if (slash) lstrcpyW(slash + 1, L"cwt-hook.dll");
    HMODULE hook = LoadLibraryW(path);
    if (hook) {
        HOOKPROC proc = (HOOKPROC)GetProcAddress(hook, "CwtCallWndProc");
        if (proc) SetWindowsHookExW(WH_CALLWNDPROC, proc, hook, 0);
    }
    SystemParametersInfoW(SPI_SETFLATMENU, 0, (PVOID)TRUE, SPIF_SENDCHANGE);
    SystemParametersInfoW(SPI_SETKEYBOARDCUES, 0, (PVOID)FALSE, SPIF_SENDCHANGE);
    WNDCLASSW wc = {};
    wc.lpfnWndProc = Proc; wc.hInstance = inst; wc.lpszClassName = L"CwtTaskbar";
    wc.hCursor = LoadCursor(nullptr, IDC_ARROW);
    RegisterClassW(&wc);
    int sw = GetSystemMetrics(SM_CXSCREEN), sh = GetSystemMetrics(SM_CYSCREEN);
    g_bar = CreateWindowExW(WS_EX_TOOLWINDOW | WS_EX_TOPMOST | WS_EX_NOACTIVATE, L"CwtTaskbar", L"",
                            WS_POPUP | WS_VISIBLE, 0, sh - H, sw, H, nullptr, nullptr, inst, nullptr);
    apply_shell_state();
    refresh();
    MSG msg;
    while (GetMessageW(&msg, nullptr, 0, 0)) { TranslateMessage(&msg); DispatchMessageW(&msg); }
    GdiplusShutdown(tok);
    return 0;
}
