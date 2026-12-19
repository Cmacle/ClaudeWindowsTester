/* winlist.exe - prints every visible top-level window as one tab-separated line:
 *   hwnd pid x y w h client_x client_y client_w client_h foreground class title
 * Coordinates are Win32 screen coordinates, which match the Xvfb screen when
 * Wine's virtual desktop fills the screen at 0,0.
 * Build: x86_64-w64-mingw32-gcc -O2 -municode winlist.c -o winlist.exe
 */
#include <windows.h>
#include <stdio.h>

static void put_utf8(const wchar_t *s) {
    char buf[1024];
    int n = WideCharToMultiByte(CP_UTF8, 0, s, -1, buf, sizeof buf, NULL, NULL);
    if (n <= 0) buf[0] = 0;
    for (char *p = buf; *p; p++) if (*p == '\t' || *p == '\n' || *p == '\r') *p = ' ';
    fputs(buf, stdout);
}

static BOOL CALLBACK cb(HWND h, LPARAM all) {
    if (!all && !IsWindowVisible(h)) return TRUE;
    RECT r; GetWindowRect(h, &r);
    if (!all && (r.right - r.left <= 0 || r.bottom - r.top <= 0)) return TRUE;
    wchar_t title[512] = L"", cls[256] = L"";
    GetWindowTextW(h, title, 512);
    GetClassNameW(h, cls, 256);
    if (!all && (!lstrcmpW(cls, L"Progman") || !lstrcmpW(cls, L"Shell_TrayWnd"))) return TRUE;
    DWORD pid = 0; GetWindowThreadProcessId(h, &pid);
    RECT c; GetClientRect(h, &c);
    POINT o = {0, 0}; ClientToScreen(h, &o);
    printf("%p\t%lu\t%ld\t%ld\t%ld\t%ld\t%ld\t%ld\t%ld\t%ld\t%d\t", (void *)h, pid,
           r.left, r.top, r.right - r.left, r.bottom - r.top,
           o.x, o.y, c.right, c.bottom, GetForegroundWindow() == h);
    put_utf8(cls); putchar('\t'); put_utf8(title); putchar('\n');
    return TRUE;
}

int wmain(int argc, wchar_t **argv) {
    int all = argc > 1 && !lstrcmpW(argv[1], L"--all");
    EnumWindows(cb, all);
    fflush(stdout);
    return 0;
}
