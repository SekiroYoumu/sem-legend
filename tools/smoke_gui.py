"""Exercise the actual Tk widgets and batch worker against repository samples."""
import csv
import sys
import time
from pathlib import Path
from types import SimpleNamespace
from tkinter import ttk
from unittest.mock import patch

from PIL import Image, ImageChops

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
sys.path.insert(0,str(ROOT/'.vendor'))
from tkinterdnd2 import TkinterDnD
from semlegend.gui import App
from semlegend.samples import ORIGINAL_EXAMPLES


def pump(root, predicate, timeout=30):
    deadline=time.monotonic()+timeout
    while time.monotonic()<deadline:
        root.update()
        if predicate(): return
        time.sleep(.03)
    raise AssertionError('GUI operation timed out')


def check_workspace(app, key):
    root, c = app.root, app.canvas

    def ready():
        pump(root, lambda: not (app.preview_pending or app.preview_busy or app.redraw_task))

    def center(name):
        l, t, r, b = app.screen_box(app.layers[name])
        return (l+r)//2, (t+b)//2

    def descendants(w):
        for child in w.winfo_children():
            yield child
            yield from descendants(child)

    ready()
    app.open_tab('调色')
    root.update()
    slider = next(w for w in descendants(root) if isinstance(w, ttk.Scale)
                  and str(w.cget('variable')) == str(app.vars['gamma']))
    before = app.preview_image
    x, y = slider.coords()
    slider.event_generate('<ButtonPress-1>', x=x, y=y)
    slider.event_generate('<B1-Motion>', x=x+30, y=y)
    slider.event_generate('<ButtonRelease-1>', x=x+30, y=y)
    assert app.vars['gamma'].get() > 1.1, (x, y, slider.identify(x,y))
    ready()
    assert ImageChops.difference(before, app.preview_image).getbbox()
    x, y = slider.coords(2.1)
    slider.event_generate('<ButtonPress-1>', x=x, y=y)
    slider.event_generate('<ButtonRelease-1>', x=x, y=y)
    assert abs(app.vars['gamma'].get()-2.1) < .04, app.vars['gamma'].get()
    app.reset_tone()
    x, y = center('bar')
    c.event_generate('<ButtonPress-1>', x=x, y=y, time=1000)
    pump(root, lambda: app.deferred_preview is not None)
    c.event_generate('<B1-Motion>', x=x+65, y=y-60)
    c.event_generate('<ButtonRelease-1>', x=x+65, y=y-60)
    ready()
    moved = app.annotations
    assert moved.bar and app.preview_report['settings']['gamma'] == 1
    assert abs(center('bar')[0]-x-65) <= 1
    app.history()
    ready()
    assert app.annotations.bar is None
    app.history(True)
    ready()
    assert app.annotations == moved

    # A default caption below a top-left bar should stay put when that bar moves.
    app.reset_positions()
    app.vars['corner'].set('左上')
    app.caption_var.set('试样 A')
    app.commit_caption()
    ready()
    position = app.layers['caption'].xy
    app.place_layer(app.layers['bar'], 350, 130, commit=True)
    app.schedule_preview()
    ready()
    assert app.layers['caption'].xy == position
    app.caption_var.set('')
    app.commit_caption()
    app.vars['corner'].set('左下')
    app.set_marks(bar=moved.bar)
    ready()
    ox, oy, sx, sy, w, h = app.transforms['result']
    target = SimpleNamespace(x=round(ox+w*sx/2), y=round(oy+h*sy/2))
    app.double_click(target)
    root.update()
    assert app.inline_caption.winfo_ismapped()
    app.inline_caption.insert(0, '(a)')
    app.inline_caption.event_generate('<Return>')
    ready()
    assert not app.inline_caption.winfo_ismapped()
    x, y = center('caption')
    assert abs(x-target.x) <= 1 and abs(y-target.y) <= 1
    c.event_generate('<MouseWheel>', delta=120, x=x, y=y)
    assert app.zoom_factor > 1
    x, y = center('caption')
    c.event_generate('<ButtonPress-1>', x=x, y=y, time=2000)
    c.event_generate('<B1-Motion>', x=x+42, y=y-30)
    c.event_generate('<ButtonRelease-1>', x=x+42, y=y-30)
    assert abs(center('caption')[0]-x-42) <= 1
    assert app.annotations.bar == moved.bar
    x0, y0 = app.layers['caption'].xy
    app.nudge(SimpleNamespace(keysym='Right', state=1))
    assert app.layers['caption'].xy == (x0+10, y0)
    app.double_click(SimpleNamespace(x=center('caption')[0], y=center('caption')[1]))
    root.update()
    app.inline_caption.insert('end', 'X')
    app.inline_caption.event_generate('<Escape>')
    root.update()
    assert app.annotations.caption == app.caption_var.get() == '(a)'
    app.fit()
    x, y = center('bar')
    app.drag_start(SimpleNamespace(x=x, y=y))
    app.drag_move(SimpleNamespace(x=-300, y=-300))
    assert app.layers['bar'].xy == (0, 0)
    app.cancel_gesture()
    assert abs(center('bar')[0]-x) <= 1
    expected = app.preview_image
    other = next(k for k in app.items if k != key)
    for selected in (other, key):
        app.tree.selection_set(selected)
        app.select()
        ready()
        assert bool(app.annotations.caption) == (selected == key)
    assert not ImageChops.difference(expected, app.preview_image).getbbox()
    with patch('semlegend.clipboard.copy_image') as copy_image:
        app.copy_current_image()
        assert not ImageChops.difference(expected, copy_image.call_args.args[0]).getbbox()
    return expected


root=TkinterDnD.Tk()
errors = []
root.report_callback_exception = lambda cls, exc, trace: errors.append(exc)
app=App(root)
try:
    sample_count=len(list(ORIGINAL_EXAMPLES.glob('*.tif')))
    # Exercise the Tcl drop parser, including a name containing parentheses.
    class Drop: data = root.tk.call('list',str(ORIGINAL_EXAMPLES))
    app.drop(Drop())
    pump(root,lambda:len(app.items)==sample_count and all(app.items.values()))
    pump(root,lambda:len(app.photos)>0)
    assert len(app.tree.get_children())==sample_count
    missing=str((ORIGINAL_EXAMPLES/'200rpm31(1).tif').resolve())
    app.tree.selection_set(missing);app.select()
    assert app.scale_state(missing)=='自动识别'
    assert not app.items[missing].requires_confirmation
    app.show_recognition()
    root.update()
    import tkinter as tk
    dialogs=[widget for widget in root.winfo_children() if isinstance(widget,tk.Toplevel)]
    assert dialogs
    for dialog in dialogs: dialog.destroy()
    app.scale_var.set('159.5');app.apply_scale()
    assert app.scales[missing]==159.5
    app.preview_kind.set('并排对比');app.schedule_preview()
    pump(root,lambda:len(app.photos)==2)
    app.mode.set('框选裁剪');app.change_mode()
    pump(root,lambda:app.preview_kind.get()=='原始图像' and 'original' in app.transforms and len(app.photos)==1)
    # Use coordinate transform to select a real source ROI through the mouse handlers.
    ox,oy,sx,sy,w,h=app.transforms['original']
    class Event: pass
    start,end=Event(),Event()
    start.x,start.y=ox+50*sx,oy+50*sy
    end.x,end.y=ox+950*sx,oy+650*sy
    app.drag_start(start);app.drag_move(end);app.drag_end(end)
    assert app.custom_crops[missing]==(50,50,950,650)
    app.reset_crop()
    app.mode.set('画线校准')
    app.change_mode()
    pump(root, lambda: 'original' in app.transforms and not (app.preview_pending or app.preview_busy))
    ox,oy,sx,sy,w,h=app.transforms['original']
    start.x,start.y=ox+100*sx,oy+80*sy
    end.x,end.y=ox+200*sx,oy+80*sy
    app.drag_start(start);app.drag_move(end);app.drag_end(end)
    assert app.scales[missing] == 100
    app.history()
    assert app.scales[missing] == 159.5
    app.mode.set('查看');app.preview_kind.set('处理结果');app.schedule_preview()
    pump(root,lambda:len(app.photos)==1 and app.preview_report.get('calibration_source')=='手动输入')
    expected = check_workspace(app, missing)
    drag=app.drag_export(None)
    assert Path(drag[2][0]).is_file()
    with Image.open(drag[2][0]) as image:
        assert not ImageChops.difference(expected, image.convert('RGB')).getbbox()
    app.output.set(str(ROOT/'validation_output'/'gui_batch'))
    app.export(True)
    pump(root,lambda:not app.exporting)
    assert len(app.last_exports)==sample_count
    with Image.open(app.last_exports[missing]) as image:
        assert not ImageChops.difference(expected, image.convert('RGB')).getbbox()
    files=list((ROOT/'validation_output'/'gui_batch').glob('*.csv'))
    with max(files,key=lambda p:p.stat().st_mtime).open(encoding='utf-8-sig',newline='') as f:
        rows=list(csv.DictReader(f))
    assert len(rows)==sample_count and all(r['status']=='成功' for r in rows)
    assert not errors, errors
    print(f'GUI PASS: drop, slider, crop, calibration, move, zoom, undo, copy, drag export, batch {sample_count}/{sample_count}')
    # Capture this app's own window without requiring access to the desktop.
    try:
        import ctypes
        from ctypes import wintypes
        from PIL import Image
        root.update()
        hwnd=root.winfo_id()
        user=ctypes.windll.user32;gdi=ctypes.windll.gdi32
        user.GetDC.restype=wintypes.HDC
        gdi.CreateCompatibleDC.restype=wintypes.HDC
        gdi.CreateCompatibleBitmap.restype=wintypes.HBITMAP
        gdi.SelectObject.restype=wintypes.HGDIOBJ
        for fn,args in [(gdi.CreateCompatibleDC,[wintypes.HDC]),(gdi.CreateCompatibleBitmap,[wintypes.HDC,ctypes.c_int,ctypes.c_int]),
                        (gdi.SelectObject,[wintypes.HDC,wintypes.HGDIOBJ]),(gdi.DeleteDC,[wintypes.HDC]),
                        (gdi.DeleteObject,[wintypes.HGDIOBJ]),(user.PrintWindow,[wintypes.HWND,wintypes.HDC,wintypes.UINT]),
                        (user.ReleaseDC,[wintypes.HWND,wintypes.HDC])]:fn.argtypes=args
        w,h=root.winfo_width(),root.winfo_height()
        dc=user.GetDC(hwnd);mem=gdi.CreateCompatibleDC(dc);bmp=gdi.CreateCompatibleBitmap(dc,w,h)
        previous=gdi.SelectObject(mem,bmp)
        class Header(ctypes.Structure):
            _fields_=[('size',wintypes.DWORD),('width',wintypes.LONG),('height',wintypes.LONG),('planes',wintypes.WORD),('bits',wintypes.WORD),('compression',wintypes.DWORD),('image_size',wintypes.DWORD),('xppm',wintypes.LONG),('yppm',wintypes.LONG),('used',wintypes.DWORD),('important',wintypes.DWORD)]
        header=Header(ctypes.sizeof(Header),w,-h,1,32,0,0,0,0,0,0)
        data=ctypes.create_string_buffer(w*h*4)
        user.PrintWindow(hwnd,mem,3)
        gdi.GetDIBits.argtypes=[wintypes.HDC,wintypes.HBITMAP,wintypes.UINT,wintypes.UINT,ctypes.c_void_p,ctypes.c_void_p,wintypes.UINT]
        gdi.SelectObject(mem,previous)
        result=gdi.GetDIBits(mem,bmp,0,h,data,ctypes.byref(header),0)
        if result:
            Image.frombuffer('RGB',(w,h),data.raw,'raw','BGRX',0,1).save(ROOT/'validation_output'/'gui_preview.png')
        gdi.DeleteObject(bmp);gdi.DeleteDC(mem);user.ReleaseDC(hwnd,dc)
    except Exception as e: print('Window capture unavailable:',str(e))
finally:
    app.close()
