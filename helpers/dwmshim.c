// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 Cmacle and contributors
/* dwmapi.dll shim for cwt's Windows 11 look (installed as a Wine "native" override).
 *
 * Wine's dwmapi ignores DwmSetWindowAttribute, so apps that ask Windows 11 for a dark title
 * bar, a caption/border/text colour, square corners or Mica look different under Wine. This
 * shim stores those attributes as window properties ("cwt.dwm.<id>") that cwt's compositor
 * reads when it draws the frame, and answers the queries apps make the way Windows 11 does:
 * composition always enabled, DWMWA_EXTENDED_FRAME_BOUNDS = the visible frame (without the
 * invisible resize border). Everything else behaves like Wine's builtin dwmapi.
 * Build: x86_64-w64-mingw32-gcc -O2 -shared -s dwmshim.c dwmshim.def -o dwmapi.dll -luser32
 */
#include <windows.h>

typedef struct { int l, r, t, b; } MARGINS_;
#define S_OK_ 0
#define E_NOTIMPL_ ((HRESULT)0x80004001L)
#define E_INVALIDARG_ ((HRESULT)0x80070057L)
#define TAG (1ULL << 40)   /* marks a stored value, so 0 can be stored too */

static void prop_name(wchar_t *buf, DWORD attr) { wsprintfW(buf, L"cwt.dwm.%lu", attr); }

static void store(HWND h, DWORD attr, ULONG_PTR v) {
    wchar_t n[32]; prop_name(n, attr);
    SetPropW(h, n, (HANDLE)(TAG | (v & 0xffffffffULL)));
}

static BOOL load(HWND h, DWORD attr, DWORD *v) {
    wchar_t n[32]; prop_name(n, attr);
    ULONG_PTR p = (ULONG_PTR)GetPropW(h, n);
    if (!(p & TAG)) return FALSE;
    *v = (DWORD)(p & 0xffffffffULL);
    return TRUE;
}

HRESULT WINAPI DwmSetWindowAttribute(HWND h, DWORD attr, LPCVOID pv, DWORD cb) {
    if (!IsWindow(h)) return E_INVALIDARG_;
    if (!pv || cb < sizeof(DWORD)) return E_INVALIDARG_;
    DWORD v = *(const DWORD *)pv;
    if (attr == 19) attr = 20;   /* pre-20H1 value of DWMWA_USE_IMMERSIVE_DARK_MODE */
    store(h, attr, v);
    /* make Wine repaint the frame so `cwt shot` picks the change up at once */
    SetWindowPos(h, NULL, 0, 0, 0, 0, SWP_NOMOVE | SWP_NOSIZE | SWP_NOZORDER | SWP_NOACTIVATE | SWP_FRAMECHANGED);
    return S_OK_;
}

HRESULT WINAPI DwmGetWindowAttribute(HWND h, DWORD attr, PVOID pv, DWORD cb) {
    if (!IsWindow(h) || !pv) return E_INVALIDARG_;
    if (attr == 9) { /* DWMWA_EXTENDED_FRAME_BOUNDS */
        if (cb < sizeof(RECT)) return E_INVALIDARG_;
        RECT r, c; POINT o = {0, 0};
        GetWindowRect(h, &r);
        GetClientRect(h, &c);
        ClientToScreen(h, &o);
        LONG st = GetWindowLongW(h, GWL_STYLE);
        if ((st & WS_CAPTION) == WS_CAPTION && o.x - r.left > 1) {
            int inv = o.x - r.left - 1;          /* invisible resize border */
            if (IsZoomed(h)) { r.left = o.x; r.right = o.x + c.right; r.top += inv + 1; r.bottom = o.y + c.bottom; }
            else { r.left += inv; r.right -= inv; r.bottom -= inv; }
        }
        *(RECT *)pv = r;
        return S_OK_;
    }
    if (cb < sizeof(DWORD)) return E_INVALIDARG_;
    DWORD v;
    switch (attr) {
    case 1: *(BOOL *)pv = TRUE; return S_OK_;        /* DWMWA_NCRENDERING_ENABLED */
    case 14: *(DWORD *)pv = 0; return S_OK_;         /* DWMWA_CLOAKED */
    case 19: case 20: *(BOOL *)pv = load(h, 20, &v) ? v : FALSE; return S_OK_;
    case 33: *(DWORD *)pv = load(h, 33, &v) ? v : 0; return S_OK_;
    case 34: case 35: case 36: *(DWORD *)pv = load(h, attr, &v) ? v : 0xFFFFFFFF; return S_OK_;
    case 37: *(UINT *)pv = 1; return S_OK_;          /* DWMWA_VISIBLE_FRAME_BORDER_THICKNESS */
    case 38: *(DWORD *)pv = load(h, 38, &v) ? v : 0; return S_OK_;
    }
    if (load(h, attr, &v)) { *(DWORD *)pv = v; return S_OK_; }
    return E_INVALIDARG_;
}

HRESULT WINAPI DwmIsCompositionEnabled(BOOL *e) { if (!e) return E_INVALIDARG_; *e = TRUE; return S_OK_; }
HRESULT WINAPI DwmEnableComposition(UINT u) { (void)u; return S_OK_; }
HRESULT WINAPI DwmGetColorizationColor(DWORD *c, BOOL *opaque) {
    if (!c || !opaque) return E_INVALIDARG_;
    *c = 0xC40078D4; *opaque = TRUE; return S_OK_;
}
HRESULT WINAPI DwmExtendFrameIntoClientArea(HWND h, const MARGINS_ *m) {
    if (!IsWindow(h)) return E_INVALIDARG_;
    if (m) { store(h, 1000, (ULONG_PTR)(m->l | m->r | m->t | m->b) != 0); }
    return S_OK_;
}
BOOL WINAPI DwmDefWindowProc(HWND h, UINT m, WPARAM w, LPARAM l, LRESULT *r) {
    (void)h; (void)m; (void)w; (void)l; (void)r; return FALSE;
}
HRESULT WINAPI DwmFlush(void) { return S_OK_; }
HRESULT WINAPI DwmEnableBlurBehindWindow(HWND h, const void *b) { (void)h; (void)b; return S_OK_; }
HRESULT WINAPI DwmEnableMMCSS(BOOL b) { (void)b; return S_OK_; }
HRESULT WINAPI DwmInvalidateIconicBitmaps(HWND h) { (void)h; return S_OK_; }
HRESULT WINAPI DwmSetIconicThumbnail(HWND h, HBITMAP b, DWORD f) { (void)h; (void)b; (void)f; return S_OK_; }
HRESULT WINAPI DwmSetIconicLivePreviewBitmap(HWND h, HBITMAP b, POINT *p, DWORD f) {
    (void)h; (void)b; (void)p; (void)f; return S_OK_;
}

/* Everything else: not implemented, as in Wine's builtin dwmapi. */
#define STUB(name) HRESULT WINAPI name(void) { return E_NOTIMPL_; }
STUB(DwmAttachMilContent) STUB(DwmDetachMilContent) STUB(DwmGetCompositionTimingInfo)
STUB(DwmGetGraphicsStreamClient) STUB(DwmGetGraphicsStreamTransformHint) STUB(DwmGetTransportAttributes)
STUB(DwmModifyPreviousDxFrameDuration) STUB(DwmQueryThumbnailSourceSize) STUB(DwmRegisterThumbnail)
STUB(DwmSetDxFrameDuration) STUB(DwmSetPresentParameters) STUB(DwmTetherTextContact)
STUB(DwmUnregisterThumbnail) STUB(DwmUpdateThumbnailProperties) STUB(DwmpAllocateSecurityDescriptor)
STUB(DwmpDxBindSwapChain) STUB(DwmpDxGetWindowSharedSurface) STUB(DwmpDxUnbindSwapChain)
STUB(DwmpDxUpdateWindowRedirectionBltSurface) STUB(DwmpDxUpdateWindowSharedSurface)
STUB(DwmpDxgiIsThreadDesktopComposited) STUB(DwmpEnableDDASupport) STUB(DwmpFreeSecurityDescriptor)
STUB(DwmpRenderFlick)

BOOL WINAPI DllMain(HINSTANCE h, DWORD r, LPVOID p) { (void)h; (void)r; (void)p; return TRUE; }
