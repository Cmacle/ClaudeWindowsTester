// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 Cmacle and contributors
// controls.exe - a gallery of standard Win32 controls with visual styles (comctl32 v6),
// used to check how the cwt theme renders them.
// Build: x86_64-w64-mingw32-windres controls.rc -O coff -o /tmp/controls.res
//        x86_64-w64-mingw32-g++ -O2 -static -mwindows controls.cpp /tmp/controls.res \
//            -o /tmp/controls.exe -lcomctl32 -luxtheme -lgdi32
#include <windows.h>
#include <commctrl.h>
#include <initializer_list>

static HFONT g_font;

static HWND mk(HWND p, const char *cls, const char *txt, DWORD style, int x, int y, int w, int h,
               DWORD ex = 0, int id = 0) {
    HWND c = CreateWindowExA(ex, cls, txt, WS_CHILD | WS_VISIBLE | style, x, y, w, h, p,
                             (HMENU)(INT_PTR)id, GetModuleHandle(nullptr), nullptr);
    SendMessageA(c, WM_SETFONT, (WPARAM)g_font, TRUE);
    return c;
}

static LRESULT CALLBACK Proc(HWND h, UINT m, WPARAM w, LPARAM l) {
    switch (m) {
    case WM_CREATE: {
        NONCLIENTMETRICSA ncm = {sizeof ncm};
        SystemParametersInfoA(SPI_GETNONCLIENTMETRICS, sizeof ncm, &ncm, 0);
        g_font = CreateFontIndirectA(&ncm.lfMessageFont);
        mk(h, "BUTTON", "Buttons", BS_GROUPBOX, 12, 8, 250, 150);
        mk(h, "BUTTON", "Default", BS_DEFPUSHBUTTON | WS_TABSTOP, 24, 30, 100, 30, 0, 1);
        mk(h, "BUTTON", "Push", BS_PUSHBUTTON | WS_TABSTOP, 134, 30, 100, 30);
        HWND dis = mk(h, "BUTTON", "Disabled", BS_PUSHBUTTON, 24, 68, 100, 30);
        EnableWindow(dis, FALSE);
        HWND cb = mk(h, "BUTTON", "Checked", BS_AUTOCHECKBOX | WS_TABSTOP, 134, 68, 110, 24);
        SendMessageA(cb, BM_SETCHECK, BST_CHECKED, 0);
        mk(h, "BUTTON", "Unchecked", BS_AUTOCHECKBOX, 134, 94, 110, 24);
        HWND r1 = mk(h, "BUTTON", "Radio on", BS_AUTORADIOBUTTON | WS_GROUP, 24, 104, 100, 24);
        SendMessageA(r1, BM_SETCHECK, BST_CHECKED, 0);
        mk(h, "BUTTON", "Radio off", BS_AUTORADIOBUTTON, 24, 128, 100, 24);

        mk(h, "BUTTON", "Text input", BS_GROUPBOX, 274, 8, 250, 150);
        mk(h, WC_EDITA, "Edit text", ES_AUTOHSCROLL | WS_TABSTOP, 286, 30, 226, 26, WS_EX_CLIENTEDGE);
        HWND combo = mk(h, WC_COMBOBOXA, "", CBS_DROPDOWNLIST | WS_VSCROLL | WS_TABSTOP, 286, 64, 226, 200);
        for (const char *s : {"Combo item one", "Two", "Three"}) SendMessageA(combo, CB_ADDSTRING, 0, (LPARAM)s);
        SendMessageA(combo, CB_SETCURSEL, 0, 0);
        mk(h, WC_EDITA, "Multi-line edit\r\nwith a scroll bar\r\n3\r\n4\r\n5\r\n6",
           ES_MULTILINE | WS_VSCROLL | ES_AUTOVSCROLL, 286, 98, 226, 50, WS_EX_CLIENTEDGE);

        HWND tab = mk(h, WC_TABCONTROLA, "", 0, 536, 8, 250, 150);
        TCITEMA ti = {TCIF_TEXT};
        const char *tabs[] = {"General", "Advanced", "About"};
        for (int i = 0; i < 3; i++) { ti.pszText = (char *)tabs[i]; SendMessageA(tab, TCM_INSERTITEMA, i, (LPARAM)&ti); }
        mk(tab, WC_STATICA, "Tab page content", 0, 16, 40, 200, 20);

        HWND pb = mk(h, PROGRESS_CLASSA, "", 0, 12, 172, 250, 18);
        SendMessageA(pb, PBM_SETPOS, 60, 0);
        HWND tb = mk(h, TRACKBAR_CLASSA, "", TBS_AUTOTICKS, 274, 168, 250, 30);
        SendMessageA(tb, TBM_SETPOS, TRUE, 40);
        mk(h, WC_SCROLLBARA, "", SBS_HORZ, 536, 172, 250, 18);

        HWND lv = mk(h, WC_LISTVIEWA, "", LVS_REPORT | WS_TABSTOP, 12, 210, 512, 150, WS_EX_CLIENTEDGE);
        ListView_SetExtendedListViewStyle(lv, LVS_EX_FULLROWSELECT | LVS_EX_CHECKBOXES);
        LVCOLUMNA col = {LVCF_TEXT | LVCF_WIDTH};
        const char *cols[] = {"Name", "Type", "Size"};
        int widths[] = {220, 140, 100};
        for (int i = 0; i < 3; i++) { col.pszText = (char *)cols[i]; col.cx = widths[i]; SendMessageA(lv, LVM_INSERTCOLUMNA, i, (LPARAM)&col); }
        for (int i = 0; i < 8; i++) {
            char name[32]; wsprintfA(name, "Item %d", i + 1);
            LVITEMA it = {LVIF_TEXT}; it.iItem = i; it.pszText = name;
            SendMessageA(lv, LVM_INSERTITEMA, 0, (LPARAM)&it);
            ListView_SetItemText(lv, i, 1, (char *)"Document");
            ListView_SetItemText(lv, i, 2, (char *)"12 KB");
        }
        ListView_SetItemState(lv, 1, LVIS_SELECTED, LVIS_SELECTED);

        HWND tv = mk(h, WC_TREEVIEWA, "", TVS_HASBUTTONS | TVS_HASLINES | TVS_LINESATROOT, 536, 210, 250, 150, WS_EX_CLIENTEDGE);
        TVINSERTSTRUCTA ins = {}; ins.hInsertAfter = TVI_LAST; ins.item.mask = TVIF_TEXT;
        ins.item.pszText = (char *)"Root"; HTREEITEM root = (HTREEITEM)SendMessageA(tv, TVM_INSERTITEMA, 0, (LPARAM)&ins);
        ins.hParent = root;
        for (const char *s : {"Child A", "Child B", "Child C"}) { ins.item.pszText = (char *)s; SendMessageA(tv, TVM_INSERTITEMA, 0, (LPARAM)&ins); }
        SendMessageA(tv, TVM_EXPAND, TVE_EXPAND, (LPARAM)root);
        mk(h, STATUSCLASSNAMEA, "Status bar text", SBARS_SIZEGRIP, 0, 0, 0, 0);
        return 0;
    }
    case WM_SIZE: SendMessageA(GetDlgItem(h, 0), WM_SIZE, 0, 0); return 0;
    case WM_DESTROY: PostQuitMessage(0); return 0;
    }
    return DefWindowProcA(h, m, w, l);
}

int WINAPI WinMain(HINSTANCE inst, HINSTANCE, LPSTR, int) {
    INITCOMMONCONTROLSEX icc = {sizeof icc, ICC_WIN95_CLASSES | ICC_STANDARD_CLASSES};
    InitCommonControlsEx(&icc);
    WNDCLASSA wc = {};
    wc.lpfnWndProc = Proc; wc.hInstance = inst; wc.lpszClassName = "CwtControls";
    wc.hCursor = LoadCursor(nullptr, IDC_ARROW);
    wc.hbrBackground = (HBRUSH)(COLOR_BTNFACE + 1);
    RegisterClassA(&wc);
    HMENU bar = CreateMenu(), file = CreatePopupMenu();
    AppendMenuA(file, MF_STRING, 100, "&Open...\tCtrl+O");
    AppendMenuA(file, MF_STRING | MF_CHECKED, 101, "&Checked item");
    AppendMenuA(file, MF_SEPARATOR, 0, nullptr);
    AppendMenuA(file, MF_STRING, 102, "E&xit");
    AppendMenuA(bar, MF_POPUP, (UINT_PTR)file, "&File");
    AppendMenuA(bar, MF_STRING, 103, "&Edit");
    AppendMenuA(bar, MF_STRING, 104, "&View");
    RECT r = {0, 0, 798, 392};
    AdjustWindowRect(&r, WS_OVERLAPPEDWINDOW, TRUE);
    CreateWindowA("CwtControls", "Controls Gallery", WS_OVERLAPPEDWINDOW | WS_VISIBLE,
                  40, 30, r.right - r.left, r.bottom - r.top, nullptr, bar, inst, nullptr);
    MSG msg;
    while (GetMessageA(&msg, nullptr, 0, 0)) {
        if (!IsDialogMessageA(GetActiveWindow(), &msg)) { TranslateMessage(&msg); DispatchMessageA(&msg); }
    }
    return 0;
}
