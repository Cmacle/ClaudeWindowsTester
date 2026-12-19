// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 Cmacle and contributors
// inputtest.exe - used by `cwt selftest` to verify rendering and input under Wine.
// Paints a red 10x10 square where the last left click landed (client coords),
// shows the last WM_CHAR text, and draws a green box for each of W A S D that
// GetAsyncKeyState reports as held (polled on a 30 ms timer).
// Build: x86_64-w64-mingw32-g++ -O2 -static -mwindows inputtest.cpp -o inputtest.exe
#include <windows.h>
#include <string>

static int clickX = -1, clickY = -1;
static std::string typed;
static bool held[4];
static const char KEYS[4] = {'W', 'A', 'S', 'D'};

static LRESULT CALLBACK Proc(HWND h, UINT m, WPARAM w, LPARAM l) {
    switch (m) {
    case WM_CREATE: SetTimer(h, 1, 30, nullptr); return 0;
    case WM_TIMER: {
        bool changed = false;
        for (int i = 0; i < 4; i++) {
            bool d = (GetAsyncKeyState(KEYS[i]) & 0x8000) != 0;
            if (d != held[i]) { held[i] = d; changed = true; }
        }
        if (changed) InvalidateRect(h, nullptr, FALSE);
        return 0;
    }
    case WM_LBUTTONDOWN:
        clickX = (short)LOWORD(l); clickY = (short)HIWORD(l);
        InvalidateRect(h, nullptr, FALSE); return 0;
    case WM_CHAR:
        if (w >= 32 && w < 127) typed += (char)w;
        else if (w == 8 && !typed.empty()) typed.pop_back();
        InvalidateRect(h, nullptr, FALSE); return 0;
    case WM_PAINT: {
        PAINTSTRUCT ps; HDC dc = BeginPaint(h, &ps);
        RECT r; GetClientRect(h, &r);
        FillRect(dc, &r, (HBRUSH)GetStockObject(WHITE_BRUSH));
        SetBkMode(dc, TRANSPARENT);
        std::string s = "typed: " + typed;
        TextOutA(dc, 10, 10, s.c_str(), (int)s.size());
        for (int i = 0; i < 4; i++) {
            RECT k = {10 + i * 40, 40, 40 + i * 40, 70};
            HBRUSH b = CreateSolidBrush(held[i] ? RGB(0, 200, 0) : RGB(220, 220, 220));
            FillRect(dc, &k, b); DeleteObject(b);
            char c[2] = {KEYS[i], 0};
            TextOutA(dc, 20 + i * 40, 47, c, 1);
        }
        if (clickX >= 0) {
            RECT c = {clickX - 5, clickY - 5, clickX + 5, clickY + 5};
            HBRUSH b = CreateSolidBrush(RGB(255, 0, 0));
            FillRect(dc, &c, b); DeleteObject(b);
        }
        EndPaint(h, &ps); return 0;
    }
    case WM_DESTROY: PostQuitMessage(0); return 0;
    }
    return DefWindowProcA(h, m, w, l);
}

int WINAPI WinMain(HINSTANCE inst, HINSTANCE, LPSTR, int) {
    WNDCLASSA wc = {};
    wc.lpfnWndProc = Proc; wc.hInstance = inst; wc.lpszClassName = "CwtInputTest";
    wc.hCursor = LoadCursor(nullptr, IDC_ARROW);
    RegisterClassA(&wc);
    RECT r = {0, 0, 400, 300};
    AdjustWindowRect(&r, WS_OVERLAPPEDWINDOW, FALSE);
    CreateWindowA("CwtInputTest", "CWT Input Test", WS_OVERLAPPEDWINDOW | WS_VISIBLE,
                  100, 100, r.right - r.left, r.bottom - r.top, nullptr, nullptr, inst, nullptr);
    MSG msg;
    while (GetMessageA(&msg, nullptr, 0, 0)) { TranslateMessage(&msg); DispatchMessageA(&msg); }
    return 0;
}
