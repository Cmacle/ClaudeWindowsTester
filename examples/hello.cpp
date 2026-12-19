// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 Cmacle and contributors
#include <windows.h>
LRESULT CALLBACK P(HWND h,UINT m,WPARAM w,LPARAM l){
 if(m==WM_PAINT){PAINTSTRUCT ps;HDC d=BeginPaint(h,&ps);RECT r;GetClientRect(h,&r);
  HBRUSH b=CreateSolidBrush(RGB(30,60,120));FillRect(d,&r,b);DeleteObject(b);
  SetTextColor(d,RGB(255,255,0));SetBkMode(d,TRANSPARENT);TextOutA(d,20,20,"Hello GDI",9);
  Ellipse(d,100,80,200,180);EndPaint(h,&ps);return 0;}
 if(m==WM_DESTROY){PostQuitMessage(0);return 0;}
 return DefWindowProc(h,m,w,l);}
int WINAPI WinMain(HINSTANCE i,HINSTANCE,LPSTR,int){WNDCLASSA c={};c.lpfnWndProc=P;c.hInstance=i;c.lpszClassName="T";c.hCursor=LoadCursor(0,IDC_ARROW);RegisterClassA(&c);
 HWND h=CreateWindowA("T","Test Window",WS_OVERLAPPEDWINDOW|WS_VISIBLE,50,50,400,300,0,0,i,0);
 MSG msg;while(GetMessage(&msg,0,0,0)){TranslateMessage(&msg);DispatchMessage(&msg);}return 0;}
