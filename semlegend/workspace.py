"""Canvas interactions. View coordinates never enter the processing settings."""
from __future__ import annotations

import math
import tkinter as tk
from dataclasses import replace
from tkinter import ttk

from PIL import Image, ImageTk

from .core import Annotations, Layer, caption_bitmap, compose

ACCENT = '#67e6d6'
STAGE = '#191d24'


def clamp(value, low, high):
    return max(low, min(high, value))


def visible_tile(image, origin, scale, viewport):
    """Resample just the visible region, even at high zoom in split view."""
    x, y = origin
    sx, sy = scale
    l, t, r, b = viewport
    l, t = max(l, x), max(t, y)
    r, b = min(r, x + round(image.width*sx)), min(b, y + round(image.height*sy))
    if r <= l or b <= t:
        return None
    box = (max(0, (l-x)/sx), max(0, (t-y)/sy),
           min(image.width, (r-x)/sx), min(image.height, (b-y)/sy))
    tile = image.resize((r-l, b-t), Image.Resampling.BILINEAR, box=box)
    return l, t, tile


class Workspace:
    def setup_canvas(self):
        self.pan = (0, 0)
        self.zoom_factor = 1.
        self.transforms = {}
        self.photos = []
        self.layer_photos = {}
        self.layers = {}
        self.base = self.original = None
        self.preview_report = {}
        self.drag = None
        self.selected = None
        self.hover = None
        self.marks = {}
        self.undo_stacks = {}
        self.redo_stacks = {}
        self.redraw_task = None
        self.canvas.configure(takefocus=True)
        self.inline_caption = tk.Entry(
            self.canvas, textvariable=self.caption_var, font=('Microsoft YaHei UI', -17, 'bold'),
            relief='flat', bg=STAGE, fg='white', insertbackground='white', justify='center',
            highlightthickness=1, highlightbackground=ACCENT, highlightcolor=ACCENT,
            selectbackground='#287970', selectforeground='white')
        self.inline_caption.bind('<Return>', self.commit_caption)
        self.inline_caption.bind('<FocusOut>', self.commit_caption)
        self.inline_caption.bind('<Escape>', self.cancel_caption)
        for event, callback in [
            ('<Configure>', self.resize_canvas), ('<Motion>', self.mouse_over),
            ('<Leave>', self.leave_canvas), ('<ButtonPress-1>', self.drag_start),
            ('<B1-Motion>', self.drag_move), ('<ButtonRelease-1>', self.drag_end),
            ('<ButtonPress-2>', self.begin_pan), ('<B2-Motion>', self.drag_move),
            ('<ButtonRelease-2>', self.drag_end), ('<MouseWheel>', self.zoom),
            ('<Double-Button-1>', self.double_click), ('<Button-3>', self.context_menu),
            ('<Delete>', self.delete_selected), ('<Home>', self.fit),
        ]:
            self.canvas.bind(event, callback)
        for direction in ('Left', 'Right', 'Up', 'Down'):
            self.canvas.bind('<' + direction + '>', self.nudge)
        self.root.bind('<Escape>', self.cancel_gesture)
        self.root.bind('<Control-z>', lambda e: self.history_key(e, False))
        self.root.bind('<Control-y>', lambda e: self.history_key(e, True))
        self.root.bind('<Control-0>', self.fit)
        self.root.bind('<Control-Shift-C>', lambda e: self.copy_current_image())

    @property
    def preview_image(self):
        return compose(self.base, self.layers) if self.base is not None else None

    @property
    def annotations(self):
        return self.marks.get(self.current, Annotations())

    def snapshot(self):
        return (self.annotations, self.custom_crops.get(self.current), self.scales.get(self.current))

    def store_change(self, before):
        if before != self.snapshot():
            history = self.undo_stacks.setdefault(self.current, [])
            history.append(before)
            del history[:-50]
            self.redo_stacks.pop(self.current, None)
        self.sync_tools()

    def history_key(self, event, redo):
        if isinstance(event.widget, (tk.Entry, ttk.Entry, tk.Text)):
            return
        self.history(redo)
        return 'break'

    def history(self, redo=False):
        self.commit_caption()
        source, dest = self.undo_stacks, self.redo_stacks
        if redo:
            source, dest = dest, source
        key = self.current
        if not source.get(key):
            return
        self.cancel_drag()
        dest.setdefault(key, []).append(self.snapshot())
        marks, crop, scale = source[key].pop()
        self.marks[key] = marks
        for d, value in ((self.custom_crops, crop), (self.scales, scale)):
            if value is None:
                d.pop(key, None)
            else:
                d[key] = value
        self.selected = None
        self.sync_current()
        self.show_result()

    def set_marks(self, **kwargs):
        if not self.current:
            return
        before = self.snapshot()
        self.marks[self.current] = replace(self.annotations, **kwargs)
        self.caption_var.set(self.annotations.caption)
        self.store_change(before)
        self.show_result()

    def reset_positions(self):
        self.set_marks(bar=None, caption_pos=None)

    def set_caption(self, position=None):
        if not self.current:
            return
        text = self.caption_var.get().strip()
        if text == self.annotations.caption and position is None:
            return
        if text and self.base is not None:
            try:
                bitmap = caption_bitmap(text, self.base.size, self.get_settings())
            except (ValueError, tk.TclError) as exc:
                self.status.set(str(exc))
                self.caption_var.set(self.annotations.caption)
                return
            if position is not None:
                x, y = position
                position = Layer('caption', bitmap, (0, 0)).fraction(
                    self.base.size, x-bitmap.width/2, y-bitmap.height/2)
        self.selected = 'caption' if text else None
        self.set_marks(caption=text, caption_pos=(position if position is not None else
                       self.annotations.caption_pos) if text else None)

    def delete_selected(self, event=None):
        if self.selected == 'caption':
            self.caption_var.set('')
            self.set_caption()
        return 'break'

    def edit_caption(self, point=None, anchor=None):
        if not self.current:
            self.status.set('请先导入图像')
            return
        if self.preview_kind.get() == '原始图像' or self.mode.get() != '查看':
            self.show_result()
        if anchor is None and self.inspector.grid_info():
            self.open_tab('标注')
            entry = self.caption_entry
        else:
            entry = self.inline_caption
            w, h = self.canvas.winfo_width(), self.canvas.winfo_height()
            x, y = anchor or (w//2, h//2)
            width = min(250, max(80, w-20))
            left = clamp(round(x-width/2), 8, w-width-8)
            top = y+20 if y < 70 else y-62
            entry.place(x=left, y=clamp(top, 8, h-46), width=width, height=38)
            self.hint.set('输入图注    ·    Enter 应用    ·    Esc 放弃')
        entry.focus_set()
        entry.selection_range(0, 'end')
        self.caption_target = point
        self.status.set('输入图注，按 Enter 应用。可在画布上拖动图注')

    def commit_caption(self, event=None):
        point = self.caption_target
        self.caption_target = None
        self.inline_caption.place_forget()
        if getattr(event, 'type', None) == tk.EventType.FocusOut and self.caption_var.get() == self.annotations.caption:
            point = None
        self.set_caption(position=point)
        self.sync_tools()
        if event is not None and getattr(event, 'keysym', '') == 'Return':
            self.canvas.focus_set()

    def show_result(self):
        self.mode.set('查看')
        if self.preview_kind.get() == '原始图像':
            self.preview_kind.set('处理结果')
        self.sync_tools()
        self.schedule_preview()

    def change_mode(self):
        mode = self.mode.get()
        self.commit_caption()
        self.mode.set(mode)
        self.cancel_drag()
        self.selected = None
        if self.mode.get() != '查看':
            self.preview_kind.set('原始图像')
            if self.mode.get() == '画线校准':
                self.open_tab('标注')
        else:
            self.preview_kind.set('处理结果')
        self.sync_tools()
        self.draw_preview()

    def change_view(self):
        view = self.preview_kind.get()
        self.commit_caption()
        self.preview_kind.set(view)
        self.cancel_drag()
        self.selected = None
        self.mode.set('查看')
        self.sync_tools()
        self.draw_preview()

    def resize_canvas(self, event):
        if self.redraw_task:
            self.root.after_cancel(self.redraw_task)
        self.redraw_task = self.root.after(35, self._resize_done)

    def _resize_done(self):
        self.redraw_task = None
        self.cancel_drag()
        self.draw_preview()

    def fit(self, event=None):
        self.cancel_drag()
        self.zoom_factor, self.pan = 1., (0, 0)
        self.draw_preview()
        return 'break'

    def zoom(self, event):
        self.zoom_by(1.2 if event.delta > 0 else 1/1.2, event.x, event.y)

    def zoom_by(self, factor, x=None, y=None):
        if self.drag or not self.transforms:
            return
        if self.inline_caption.winfo_manager():
            self.commit_caption()
            self.canvas.focus_set()
        new = clamp(self.zoom_factor * factor, 1., 16.)
        if abs(new - 1) < .001:
            self.fit()
            return
        w, h = self.canvas.winfo_width(), self.canvas.winfo_height()
        split = self.preview_kind.get() == '并排对比'
        mid = w * (.25 if x is None or x < w/2 else .75) if split else w/2
        dx = 0 if x is None else x - mid
        dy = 0 if y is None else y - h/2
        r = new / self.zoom_factor
        self.pan = tuple(delta + (old - delta)*r for old, delta in zip(self.pan, (dx, dy)))
        self.zoom_factor = new
        self.draw_preview()

    def _empty(self, w, h):
        c = self.canvas
        x, y = w//2, h//2 - 55
        if self.current or self.items:
            c.create_text(x, y+45, text='正在准备图像…' if self.current or any(
                self.tree.item(k, 'values')[0] == '读取中' for k in self.items) else '请选择可读取的图像',
                          fill='#b7c2d4', font=('Microsoft YaHei UI', -15))
            return
        for a, b in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
            c.create_line(x+a*23, y+b*24, x+a*35, y+b*24, x+a*35, y+b*12, fill='#718499', width=2)
        c.create_line(x-19, y+8, x-6, y-6, x+1, y, x+12, y-11, x+20, y-3,
                      fill=ACCENT, width=3, joinstyle='round')
        c.create_line(x-18, y+15, x+18, y+15, fill=ACCENT, width=3)
        c.create_text(x, y+62, text='拖入图像或文件夹', fill='#f0f4fa', font=('Microsoft YaHei UI', -21, 'bold'))
        c.create_text(x, y+96, text='点击选择文件    ·    TIFF   PNG   JPEG   BMP',
                      fill='#a3adbf', font=('Microsoft YaHei UI', -13))
        c.create_text(x, y+143, text='打开示例图像   →', fill=ACCENT,
                      font=('Microsoft YaHei UI', -14), tags='sample')
        c.configure(cursor='hand2')

    def draw_preview(self):
        c = self.canvas
        c.delete('all')
        self.photos.clear()
        self.layer_photos.clear()
        self.transforms.clear()
        self.hover = None
        self.zoom_text.set(f'{self.zoom_factor*100:.0f}%')
        w, h = c.winfo_width(), c.winfo_height()
        if w < 5 or h < 5:
            return
        if not self.current or self.original is None:
            self._empty(w, h)
            return
        kind = self.preview_kind.get()
        panels = [('original', self.original), ('result', self.base)]
        if kind != '并排对比':
            panels = [panels[0 if kind == '原始图像' else 1]]
        split = len(panels) == 2
        self.viewports = {}
        for i, (key, image) in enumerate(panels):
            l, r = w*i//len(panels), w*(i+1)//len(panels)
            viewport = (l+1, 0, r, h)
            self.viewports[key] = viewport
            if image is None:
                c.create_text((l+r)//2, h//2, text=self.preview_error or '更新中…', fill='#ffc995',
                              font=('Microsoft YaHei UI', -14), width=max(80, r-l-45))
                continue
            ratio = max(.001, min((r-l-36)/image.width, (h-36)/image.height)) * self.zoom_factor
            iw, ih = max(1, round(image.width*ratio)), max(1, round(image.height*ratio))
            sx, sy = iw/image.width, ih/image.height
            # Constrain panning so the image never disappears outside the viewport.
            px, py = [clamp(offset, -limit, limit) for offset, limit in zip(
                self.pan, (max(0, (iw-(r-l-36))/2), max(0, (ih-(h-36))/2)))]
            if not split or key == 'result':
                self.pan = (px, py)
            x, y = round((l+r-iw)/2+px), round((h-ih)/2+py)
            self.transforms[key] = (x, y, sx, sy, image.width, image.height)
            tile = visible_tile(image, (x, y), (sx, sy), viewport)
            if tile:
                tx, ty, bitmap = tile
                photo = ImageTk.PhotoImage(bitmap)
                self.photos.append(photo)
                c.create_image(tx, ty, image=photo, anchor='nw')
            if key == 'original' and self.mode.get() == '框选裁剪':
                crop = self.custom_crops.get(self.current)
                if crop:
                    x0, y0, x1, y1 = crop
                    c.create_rectangle(x+x0*sx, y+y0*sy, x+x1*sx, y+y1*sy, outline=ACCENT, dash=(6, 3))
        self.draw_layers()
        if split:
            c.create_line(w//2, 0, w//2, h, fill='#48505b', tags='split')
            for x, label in ((14, '原图'), (w//2+14, '处理结果')):
                c.create_rectangle(x-4, 8, x+64, 34, fill=STAGE, outline='', tags='split')
                c.create_text(x, 21, anchor='w', text=label, fill='#d6ddea',
                              font=('Microsoft YaHei UI', -12), tags='split')
        c.configure(cursor='crosshair' if self.mode.get() != '查看' else
                    ('hand2' if self.zoom_factor > 1 else 'arrow'))

    def screen_box(self, layer):
        ox, oy, sx, sy, _, _ = self.transforms['result']
        x, y, r, b = layer.box
        return (round(ox+x*sx), round(oy+y*sy), round(ox+r*sx), round(oy+b*sy))

    def draw_layers(self):
        c = self.canvas
        c.delete('mark')
        self.layer_photos.clear()
        if 'result' not in self.transforms:
            return
        _, _, sx, sy, _, _ = self.transforms['result']
        for layer in self.layers.values():
            x, y, _, _ = self.screen_box(layer)
            tile = visible_tile(layer.bitmap, (x, y), (sx, sy), self.viewports['result'])
            if tile:
                tx, ty, bitmap = tile
                photo = ImageTk.PhotoImage(bitmap)
                self.layer_photos[layer.name] = photo
                c.create_image(tx, ty, image=photo, anchor='nw', tags='mark')
        self.draw_highlight()
        c.tag_raise('split')

    def draw_highlight(self):
        c = self.canvas
        c.delete('highlight')
        name = self.hover or self.selected
        if name not in self.layers or 'result' not in self.transforms:
            return
        l, t, r, b = self.viewports['result']
        x, y, u, v = self.screen_box(self.layers[name])
        x, y, u, v = max(l, x-5), max(t, y-5), min(r, u+5), min(b, v+5)
        if x >= u or y >= v:
            return
        c.create_rectangle(x, y, u, v, outline=ACCENT, width=1, dash=() if self.selected == name else (4, 3),
                           tags='highlight')
        for i in (x, u):
            for j in (y, v):
                c.create_rectangle(i-2, j-2, i+2, j+2, fill=ACCENT, outline='', tags='highlight')

    def hit_test(self, x, y):
        if self.mode.get() != '查看' or 'result' not in self.transforms:
            return None
        l, t, r, b = self.viewports['result']
        if not l <= x < r or not t <= y < b:
            return None
        for layer in reversed(list(self.layers.values())):
            x0, y0, x1, y1 = self.screen_box(layer)
            if x0-5 <= x <= x1+5 and y0-5 <= y <= y1+5:
                return layer.name
        return None

    def mouse_over(self, event):
        if self.drag or not self.current:
            return
        hit = self.hit_test(event.x, event.y)
        if hit != self.hover:
            self.hover = hit
            self.draw_highlight()
            self.canvas.configure(cursor='fleur' if hit else ('hand2' if self.zoom_factor>1 else 'arrow'))

    def leave_canvas(self, event):
        if not self.drag:
            self.hover = None
            self.draw_highlight()

    def image_point(self, x, y, key='original', clip=True):
        transform = self.transforms.get(key)
        if not transform:
            return None
        ox, oy, sx, sy, w, h = transform
        u, v = (x-ox)/sx, (y-oy)/sy
        if not clip and not (0 <= u <= w and 0 <= v <= h):
            return None
        return clamp(u, 0, w), clamp(v, 0, h)

    def begin_pan(self, event):
        if self.current and self.zoom_factor > 1:
            self.drag = ('pan', event.x, event.y, self.pan)
            self.canvas.configure(cursor='fleur')

    def drag_start(self, event):
        if self.inline_caption.winfo_manager():
            self.commit_caption()
        self.canvas.focus_set()
        if not self.current:
            if not self.items:
                if 'sample' in self.canvas.gettags('current'):
                    self.load_samples()
                else:
                    self.add_files()
            return
        if self.mode.get() != '查看':
            p = self.image_point(event.x, event.y, clip=False)
            if p:
                self.drag = ('tool', p)
            return
        hit = self.hit_test(event.x, event.y)
        self.selected = self.hover = hit
        self.sync_tools()
        self.draw_highlight()
        if hit:
            self.drag = ('move', event.x, event.y, self.layers[hit])
            self.canvas.configure(cursor='fleur')
        else:
            self.begin_pan(event)

    def drag_move(self, event):
        if not self.drag:
            return
        operation = self.drag[0]
        if operation == 'tool':
            p = self.drag[1]
            q = self.image_point(event.x, event.y)
            if not q:
                return
            self.draw_selection(p, q)
            return
        _, x, y, initial = self.drag
        dx, dy = event.x - x, event.y - y
        if operation == 'pan':
            self.pan = (initial[0]+dx, initial[1]+dy)
            self.draw_preview()
            return
        _, _, sx, sy, _, _ = self.transforms['result']
        self.place_layer(initial, dx/sx, dy/sy, commit=False)

    def place_layer(self, layer, dx, dy, commit):
        x, y = layer.xy
        pos = layer.fraction(self.base.size, x+dx, y+dy)
        moved = layer.moved(self.base.size, pos)
        self.layers[layer.name] = moved
        if commit:
            before = self.snapshot()
            field = 'bar' if layer.name == 'bar' else 'caption_pos'
            changes = {field: pos}
            # A caption placed automatically may have avoided the original bar.
            # Keep it where the user saw it, even when the bar moves away.
            if layer.name == 'bar' and 'caption' in self.layers and self.annotations.caption_pos is None:
                caption = self.layers['caption']
                changes['caption_pos'] = caption.fraction(self.base.size, *caption.xy)
            self.marks[self.current] = replace(self.annotations, **changes)
            self.preview_report['annotation_boxes'][layer.name] = moved.box
            self.preview_report['annotations'].update(changes)
            self.store_change(before)
            if self.preview_busy or self.preview_pending:
                self.schedule_preview()
        self.draw_layers()

    def nudge(self, event):
        if self.drag or self.selected not in self.layers or 'result' not in self.transforms:
            return
        step = 10 if event.state & 1 else 1
        dx, dy = {'Left':(-step, 0), 'Right':(step, 0), 'Up':(0, -step), 'Down':(0, step)}[event.keysym]
        self.place_layer(self.layers[self.selected], dx, dy, commit=True)
        return 'break'

    def draw_selection(self, p, q):
        c = self.canvas
        c.delete('selection')
        ox, oy, sx, sy, _, _ = self.transforms['original']
        x, y, u, v = ox+p[0]*sx, oy+p[1]*sy, ox+q[0]*sx, oy+q[1]*sy
        if self.mode.get() == '画线校准':
            c.create_line(x, y, u, v, fill=ACCENT, width=2, tags='selection')
            for i, j in ((x, y), (u, v)):
                c.create_oval(i-3, j-3, i+3, j+3, fill=ACCENT, outline=STAGE, tags='selection')
            text = f'{math.dist(p,q):.1f} px'
        else:
            c.create_rectangle(x, y, u, v, outline=ACCENT, width=2, tags='selection')
            text = f'{abs(round(p[0])-round(q[0]))} × {abs(round(p[1])-round(q[1]))} px'
        u = clamp(u, 76, c.winfo_width()-76)
        v = clamp(v-24, 15, c.winfo_height()-15)
        label = c.create_text(u, v, text=text, fill='white', font=('Segoe UI', -13), tags='selection')
        a, b, d, e = c.bbox(label)
        bg = c.create_rectangle(a-6, b-3, d+6, e+3, fill=STAGE, outline='', tags='selection')
        c.tag_lower(bg, label)

    def drag_end(self, event):
        if not self.drag:
            return
        drag, self.drag = self.drag, None
        if drag[0] == 'pan':
            self.canvas.configure(cursor='hand2')
        elif drag[0] == 'move':
            _, x, y, layer = drag
            _, _, sx, sy, _, _ = self.transforms['result']
            dx, dy = event.x-x, event.y-y
            self.place_layer(layer, dx/sx, dy/sy, commit=bool(dx or dy))
        else:
            self.canvas.delete('selection')
            p, q = drag[1], self.image_point(event.x, event.y)
            if not q:
                return
            try:
                if self.mode.get() == '框选裁剪':
                    x0, x1 = sorted((round(p[0]), round(q[0])))
                    y0, y1 = sorted((round(p[1]), round(q[1])))
                    if x1-x0 < 32 or y1-y0 < 32:
                        raise ValueError('裁剪区域至少 32 × 32 像素')
                    before = self.snapshot()
                    self.custom_crops[self.current] = (x0, y0, x1, y1)
                    self.store_change(before)
                else:
                    length, pixels = float(self.cal_length.get()), math.dist(p, q)
                    if not math.isfinite(length) or length <= 0 or pixels < 5:
                        raise ValueError('请输入正的原标尺长度，并画出至少 5 像素的线')
                    factor = {'nm':1, 'µm':1000, 'mm':1e6}[self.cal_unit.get()]
                    self.scale_var.set(f'{length*factor/pixels:.10g}')
                    self.apply_scale()
                self.zoom_factor, self.pan = 1., (0, 0)
                self.show_result()
            except ValueError as exc:
                self.status.set(str(exc))

    def cancel_drag(self):
        if self.drag and self.drag[0] == 'move':
            layer = self.drag[3]
            self.layers[layer.name] = layer
            self.draw_layers()
        self.drag = None
        self.canvas.delete('selection')

    def cancel_gesture(self, event=None):
        self.cancel_drag()
        self.hover = self.selected = None
        self.sync_tools()
        self.draw_highlight()
        if self.mode.get() != '查看':
            self.mode.set('查看')
            self.change_mode()
        self.canvas.focus_set()

    def double_click(self, event):
        if self.mode.get() != '查看' or 'result' not in self.transforms:
            self.drag_start(event)
            return
        self.cancel_drag()
        hit = self.hit_test(event.x, event.y)
        if hit == 'bar':
            self.open_tab('标注')
        elif hit == 'caption':
            self.edit_caption(anchor=(event.x, event.y))
        else:
            p = self.image_point(event.x, event.y, 'result', clip=False)
            if p and event.x >= self.viewports['result'][0]:
                self.edit_caption(p, (event.x, event.y))

    def context_menu(self, event):
        if not self.current:
            return
        menu = tk.Menu(self.root, tearoff=False, font=('Microsoft YaHei UI', -13))
        menu.add_command(label='编辑图注', command=self.edit_caption)
        menu.add_command(label='复位标注位置', command=self.reset_positions)
        menu.add_command(label='清除手动裁剪', command=self.reset_crop)
        menu.add_separator()
        menu.add_command(label='适应窗口', command=self.fit)
        menu.add_command(label='复制处理结果', command=self.copy_current_image)
        menu.tk_popup(event.x_root, event.y_root)
