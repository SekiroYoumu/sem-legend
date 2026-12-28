from __future__ import annotations

import copy
import csv
import json
import math
import os
import queue
import tempfile
import threading
import tkinter as tk
from dataclasses import asdict, fields
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from PIL import Image, ImageDraw, ImageOps, ImageTk
from . import __version__
from .panels import Panels
from .workspace import Workspace
from .core import EXTENSIONS, ROOT, Settings, analyze, export_image, load_image, make_layers, prepare_image, render

try:
    from tkinterdnd2 import COPY, DND_FILES, TkinterDnD
except ImportError:
    TkinterDnD = None


class App(Workspace, Panels):
    def __init__(self, root):
        self.root = root
        self.root.title(f'微刻 MicroMark  {__version__}   ·   SEM 图像工作台')
        width = min(1460, max(1024, root.winfo_screenwidth() - 70))
        height = min(920, max(640, root.winfo_screenheight() - 100))
        self.root.geometry(f'{width}x{height}')
        self.root.minsize(1024, 620)
        self.events = queue.Queue()
        self.items = {}
        self.current = None
        self.settings = Settings()
        self.custom_crops = {}
        self.scales = {}
        self.thumbnails = {}
        self.preview_error = ''
        self.preview_busy = False
        self.deferred_preview = None
        self.preview_queued = False
        self.original_key = None
        self.last_exports = {}
        self.drag_temp = tempfile.TemporaryDirectory(prefix='semlegend-drag-')
        self.exporting = False
        self.cancel = threading.Event()
        self.revision = 0
        self.preview_pending = None
        self.mode = tk.StringVar(value='查看')
        self.status = tk.StringVar(value='拖入图像或文件夹开始。所有处理均在本机完成。')
        self.detail = tk.StringVar(value='尚未选择图像')
        self.output = tk.StringVar(value=str(ROOT / 'output'))
        self.scale_var = tk.StringVar()
        self.cal_length = tk.StringVar(value='10')
        self.cal_unit = tk.StringVar(value='µm')
        self.preview_kind = tk.StringVar(value='处理结果')
        self.vars = {}
        self._build()
        self._bind_drop()
        self.poll_task = self.root.after(40, self._poll)
        self.root.protocol('WM_DELETE_WINDOW', self.close)
        self.root.bind('<Control-o>', lambda e: self.add_files())
        self.root.bind('<Control-s>', lambda e: self.export(False))

    def _bind_drop(self):
        if TkinterDnD and hasattr(self.root, 'drop_target_register'):
            for widget in (self.root, self.tree, self.canvas):
                widget.drop_target_register(DND_FILES)
                widget.dnd_bind('<<Drop>>', self.drop)
            self.drag_button.drag_source_register(1, DND_FILES)
            self.drag_button.dnd_bind('<<DragInitCmd>>', self.drag_export)
        else:
            self.drag_button.configure(text='拖拽组件未安装，可使用导入/导出按钮')

    def check(self, parent, key, text):
        v = tk.BooleanVar(value=getattr(self.settings, key)); self.vars[key] = v
        ttk.Checkbutton(parent, text=text, variable=v, command=self.schedule_preview).pack(anchor='w', pady=5)

    def combo(self, parent, key, label, values):
        ttk.Label(parent, text=label).pack(anchor='w', pady=(9, 2))
        v = tk.StringVar(value=getattr(self.settings, key)); self.vars[key] = v
        w = ttk.Combobox(parent, textvariable=v, values=values, state='readonly')
        w.bind('<MouseWheel>', self.scroll_inspector)
        w.pack(fill='x'); w.bind('<<ComboboxSelected>>', lambda e: self.schedule_preview())

    def number(self, parent, key, label, low, high, step):
        row = ttk.Frame(parent); row.pack(fill='x', pady=4)
        ttk.Label(row, text=label).pack(side='left')
        v = tk.StringVar(value=str(getattr(self.settings, key))); self.vars[key] = v
        w = ttk.Spinbox(row, textvariable=v, from_=low, to=high, increment=step, width=9,
                        command=self.schedule_preview)
        w.bind('<MouseWheel>', self.scroll_inspector)
        w.pack(side='right'); w.bind('<Return>', lambda e: self.schedule_preview())
        w.bind('<FocusOut>', lambda e: self.schedule_preview())

    def slider(self, parent, key, label, low, high):
        row = ttk.Frame(parent); row.pack(fill='x', pady=(7, 0))
        ttk.Label(row, text=label).pack(side='left')
        v = tk.DoubleVar(value=getattr(self.settings, key)); self.vars[key] = v
        entry = ttk.Spinbox(row, textvariable=v, from_=low, to=high,
                            increment=.1, width=9, command=self.schedule_preview)
        entry.pack(side='right')
        entry.bind('<MouseWheel>', self.scroll_inspector)
        entry.bind('<Return>', lambda e: self.schedule_preview())
        entry.bind('<FocusOut>', lambda e: self.schedule_preview())
        slider = ttk.Scale(parent, variable=v, from_=low, to=high,
                           command=lambda value: self.adjust_slider(v, value))
        slider.pack(fill='x')
        def seek(event):
            if event.type == tk.EventType.ButtonPress:
                slider.focus_set()
                slider.offset = (event.x-slider.coords()[0] if
                                 slider.identify(event.x, event.y).endswith('slider') else 0)
            slider.set(slider.get(event.x-getattr(slider, 'offset', 0), event.y))
            # Suppress ttk's extra one-unit step on a click in the trough.
            return 'break'
        slider.bind('<ButtonPress-1>', seek)
        slider.bind('<B1-Motion>', seek)
        slider.bind('<ButtonRelease-1>', lambda e: 'break')
        slider.bind('<MouseWheel>', self.scroll_inspector)

    def adjust_slider(self, variable, value):
        variable.set(round(float(value), 2))
        self.schedule_preview()

    def get_settings(self):
        result = Settings()
        for f in fields(result):
            raw = self.vars[f.name].get()
            default = getattr(result, f.name)
            if isinstance(default, bool): value = bool(raw)
            elif isinstance(default, str): value = str(raw)
            else:
                value = float(raw)
                if not math.isfinite(value): raise ValueError('参数必须是有限数字')
                # Float fields can have integer-valued defaults (e.g. gamma=1).
                # Only the declared integer field, output_width, needs rounding checks.
                if f.type is int or f.type == 'int':
                    if not value.is_integer(): raise ValueError('输出宽度必须是整数')
                    value = int(value)
            setattr(result, f.name, value)
        if not .005 <= result.font_ratio <= .2 or not .001 <= result.thickness_ratio <= .1 or not 0 <= result.margin_ratio <= .4:
            raise ValueError('字号、线宽或边距超出合理范围')
        if result.bar_nm < 0: raise ValueError('标尺长度不能为负数')
        return result

    def add_files(self):
        paths = filedialog.askopenfilenames(filetypes=[('图像', '*.tif *.tiff *.png *.jpg *.jpeg *.bmp'), ('所有文件', '*.*')])
        self.add_paths(paths)

    def add_folder(self):
        folder = filedialog.askdirectory()
        if folder: self.add_paths([folder])

    def drop(self, event):
        self.add_paths(self.root.tk.splitlist(event.data))
        return COPY

    def add_paths(self, paths):
        files = []
        for raw in paths:
            p = Path(raw).resolve()
            if p.is_dir(): files.extend(sorted(x for x in p.rglob('*') if x.is_file() and x.suffix.lower() in EXTENSIONS))
            elif p.is_file() and p.suffix.lower() in EXTENSIONS: files.append(p)
        fresh = []
        for p in files:
            key = str(p)
            if key in self.items: continue
            self.items[key] = None
            self.tree.insert('', 'end', iid=key, text=self.queue_text(key, '读取中'), values=('读取中',))
            fresh.append(key)
        if not fresh: return
        self.count.set(f'{len(self.items)} 张')
        self.draw_preview()
        self.status.set(f'正在读取 {len(fresh)} 张图像，识别原标尺并核对尺度…')
        def worker():
            for key in fresh:
                try:
                    source, _ = load_image(key)
                    source.thumbnail((50, 42))
                    padded = Image.new('RGBA', (72, 46))
                    padded.paste(source, (11, (46-source.height)//2))
                    self.events.put(('thumb', key, padded))
                    self.events.put(('analysis', key, analyze(key)))
                except Exception as e: self.events.put(('analysis_error', key, str(e)))
        threading.Thread(target=worker, daemon=True).start()

    def _poll(self):
        # Keep the image transform stable until the pointer is released.
        if not self.drag and self.deferred_preview is not None:
            self.events.put(self.deferred_preview)
            self.deferred_preview = None
        try:
            while True:
                event = self.events.get_nowait(); kind = event[0]
                if kind == 'thumb':
                    _, key, thumb = event
                    if key in self.items:
                        self.thumbnails[key] = ImageTk.PhotoImage(thumb)
                        self.tree.item(key, image=self.thumbnails[key])
                elif kind == 'analysis':
                    _, key, a = event
                    if key not in self.items: continue
                    self.items[key] = a
                    state = self.scale_state(key)
                    self.tree.item(key, text=self.queue_text(key, state), values=(state,),
                                   tags=('warn',) if a.requires_confirmation or not a.nm_per_pixel else ())
                    if self.tree.selection() == (key,) or self.current is None and not self.tree.selection():
                        self.tree.selection_set(key)
                        self.select()
                    self.status.set(f'已读取 {sum(a is not None for a in self.items.values())}/{len(self.items)} 张图像')
                elif kind == 'analysis_error':
                    _, key, error = event
                    if key in self.items:
                        self.tree.item(key, text=self.queue_text(key, '读取失败'), values=('读取失败',), tags=('error',))
                        self.status.set(f'{Path(key).name}：{error}')
                        if self.current is None:
                            self.draw_preview()
                elif kind == 'preview':
                    _, rev, key, source, base, report, layers, error = event
                    if self.drag and rev == self.revision and key == self.current:
                        self.deferred_preview = event
                        continue
                    self.preview_busy = False
                    if rev == self.revision and key == self.current:
                        self.original, self.original_key = source, key
                        self.base, self.preview_report, self.layers = base, report, layers
                        self.preview_error = error
                        if self.selected not in layers:
                            self.selected = None
                        self.hist_data = base.getchannel(0).histogram() if base is not None else None
                        self.update_histogram()
                        self.sync_tools()
                        self.draw_preview()
                        if not self.exporting:
                            self.status.set(error or report.get('warnings') or '预览已更新')
                        if base is not None:
                            self.detail.set(f'{Path(key).name}    ·    {base.width} × {base.height} px')
                    if self.preview_queued:
                        self.preview_queued = False
                        if self.preview_pending is None:
                            self.start_preview()
                elif kind == 'export_progress':
                    _, key, path, done, total = event
                    if path: self.last_exports[key] = path
                    self.progress.configure(value=done, maximum=total)
                    self.status.set(f'导出 {done}/{total}：{Path(key).name}')
                elif kind == 'export_done':
                    _, successes, failures, cancelled, report = event
                    self.exporting = False
                    self.progress.pack_forget()
                    self.status.set(f'导出完成：成功 {successes}，失败 {len(failures)}' + ('（已取消）' if cancelled else '') + f'；记录：{report}')
                    if failures: messagebox.showwarning('部分图像未导出', '\n'.join(failures[:12]) + '\n\n完整列表见批处理 CSV。')
        except queue.Empty:
            pass
        self.poll_task = self.root.after(40, self._poll)

    def select(self, event=None):
        selection = self.tree.selection()
        if not selection:
            return
        key = selection[0]
        if self.current == key:
            return
        if self.current:
            self.commit_caption()
        self.cancel_drag()
        self.revision += 1
        self.selected = self.hover = self.caption_target = None
        self.base = self.original = self.original_key = None
        self.preview_report, self.layers = {}, {}
        self.hist_data = None
        self.update_histogram()
        self.current = key if self.items.get(key) else None
        self.zoom_factor, self.pan = 1., (0, 0)
        self.mode.set('查看')
        self.sync_current()
        self.draw_preview()
        self.schedule_preview()

    def sync_current(self):
        key = self.current
        self.caption_var.set(self.annotations.caption)
        if key is None:
            self.detail.set('')
            self.scale_var.set('')
            self.scale_detail.set('尚未选择图像')
        else:
            a = self.items[key]
            value = self.scales.get(key, a.nm_per_pixel)
            self.scale_var.set(f'{value:.10g}' if value else '')
            state = self.scale_state(key)
            self.tree.item(key, text=self.queue_text(key, state), values=(state,),
                           tags=('warn',) if state in ('需核对','待校准') else ())
            self.scale_detail.set(f'{state}   ·   {value:.7g} nm/px' if value else '待校准，请输入像素尺寸或画线')
            self.detail.set(f'{Path(key).name}    ·    {a.width} × {a.height} px')
        self.sync_tools()

    def schedule_preview(self):
        self.revision += 1
        if self.preview_pending:
            self.root.after_cancel(self.preview_pending)
        self.preview_pending = self.root.after(90, self.start_preview)

    def start_preview(self):
        self.preview_pending = None
        if not self.current or not self.items.get(self.current):
            return
        if self.preview_busy:
            self.preview_queued = True
            return
        rev, key = self.revision, self.current
        try:
            settings = self.get_settings()
        except (ValueError, tk.TclError) as e:
            self.status.set(f'参数有误，请检查输入值。{e}')
            return
        a = self.items[key]
        crop, scale = self.custom_crops.get(key), self.scales.get(key)
        marks = self.annotations
        source = self.original if self.original_key == key else None
        if settings.add_bar and (not (scale or a.nm_per_pixel) or (a.requires_confirmation and scale is None)):
            settings.add_bar = False
            a = copy.copy(a)
            a.note = '预览未画标尺，请在「标注」中核对尺度或画线校准'
        self.preview_busy = True

        def worker():
            original, base, report, layers, error = source, None, {}, {}, ''
            try:
                if original is None:
                    original = load_image(key)[0]
                base, report = prepare_image(a, settings, crop, scale, original)
                layers = make_layers(base, report, a, settings, scale, marks)
            except Exception as e:
                error = str(e)
            self.events.put(('preview', rev, key, original, base, report, layers, error))
        threading.Thread(target=worker, daemon=True).start()

    def apply_scale(self):
        if not self.current:
            return
        try:
            scale = float(self.scale_var.get())
            if not math.isfinite(scale) or scale <= 0:
                raise ValueError('像素尺寸必须是正数')
            before = self.snapshot()
            self.scales[self.current] = scale
            self.store_change(before)
            self.sync_current()
            self.show_result()
        except ValueError as e:
            messagebox.showerror('无效尺度', str(e))

    def reset_scale(self):
        if self.current:
            before = self.snapshot()
            self.scales.pop(self.current, None)
            self.store_change(before)
            self.sync_current()
            self.show_result()

    def scale_state(self, key):
        if key in self.scales: return '手动校准'
        a = self.items[key]
        if not a or not a.nm_per_pixel: return '待校准'
        if a.requires_confirmation: return '需核对'
        return '元数据' if a.source.startswith(('Zeiss','FEI')) else '自动识别'

    def show_recognition(self):
        if not self.current or not self.items.get(self.current): return
        a = self.items[self.current]
        evidence = a.recognition
        dialog = tk.Toplevel(self.root)
        dialog.title('自动识别依据 · '+Path(self.current).name)
        dialog.geometry('780x490')
        dialog.transient(self.root)
        outer = ttk.Frame(dialog,padding=14);outer.pack(fill='both',expand=True)
        image,_ = load_image(self.current)
        line = evidence.get('bar_line')
        box = evidence.get('label_box')
        if line:
            length,x,y=line
            left=max(0,min(x,box[0] if box else x)-20)
            right=min(a.width,max(x+length,box[2] if box else x+length)+20)
            top=max(0,min(y,box[1] if box else y)-20)
            bottom=min(a.height,max(y,box[3] if box else y)+25)
        else:
            left,right=0,a.width
            top=max(0,a.crop_bottom-12) if a.crop_bottom<a.height else int(a.height*.75)
            bottom=a.height
        roi = image.crop((left,top,right,bottom)).convert('RGB')
        draw = ImageDraw.Draw(roi)
        if box:
            x0,y0,x1,y1=box
            draw.rectangle((x0-left-2,y0-top-2,x1-left+2,y1-top+2),outline='#10d9b3',width=2)
        if line:
            length,x,y=line
            draw.line((x-left,y-top,x+length-left,y-top),fill='#ffad42',width=2)
        roi = ImageOps.contain(roi,(744,180),Image.Resampling.NEAREST)
        photo = ImageTk.PhotoImage(roi)
        label = ttk.Label(outer,image=photo);label.image=photo;label.pack(anchor='w',pady=(0,12))
        lines=[f"结果：{evidence.get('status','尚无识别记录')}",f'当前自动尺度：{a.nm_per_pixel:g} nm/像素' if a.nm_per_pixel else '当前自动尺度：未知']
        if evidence.get('text'):
            lines.append(f"原标尺文字：{evidence['text']}")
        if line:
            lines.append(f'橙线：原标尺端点距离 {line[0]} 像素；绿框：识别的文字区域')
        if evidence.get('score') is not None:
            lines.append(f"最低字符形状分数：{evidence['score']:.3f}；与次选字符的最小差值：{evidence.get('margin',0):.3f}")
            lines.append('形状分数用于筛选匹配，不代表识别准确率。')
        if evidence.get('optical_nm_per_pixel'):
            lines.append(f"仅由原标尺算出的尺度：{evidence['optical_nm_per_pixel']:.6g} nm/像素")
        if evidence.get('relative_difference') is not None:
            lines.append(f"与元数据差异：{100*evidence['relative_difference']:.2f}%；本图允许的像素测量容差：{100*evidence['comparison_tolerance']:.2f}%")
        if evidence.get('system_ocr_texts'):
            lines.append('系统 OCR：'+' / '.join(repr(t) for t in evidence['system_ocr_texts']))
        ttk.Label(outer,text='\n'.join(lines),wraplength=740,justify='left').pack(anchor='w')
        ttk.Button(outer,text='关闭',command=dialog.destroy).pack(side='bottom',anchor='e',pady=8)

    def reset_crop(self):
        if self.current:
            before = self.snapshot()
            self.custom_crops.pop(self.current, None)
            self.store_change(before)
            self.show_result()

    def reset_tone(self):
        defaults = Settings()
        for key in ('tone','low','high','black','white','brightness','contrast','gamma'):
            self.vars[key].set(getattr(defaults,key))
        self.schedule_preview()

    def remove(self):
        for key in self.tree.selection():
            self.tree.delete(key)
            for d in (self.items, self.scales, self.custom_crops, self.marks, self.thumbnails,
                      self.undo_stacks, self.redo_stacks, self.last_exports):
                d.pop(key, None)
        self.count.set(f'{len(self.items)} 张')
        if self.current not in self.items:
            self.cancel_drag()
            self.selected = self.hover = self.caption_target = None
            self.revision += 1
            self.current = self.original = self.base = self.original_key = None
            self.layers, self.preview_report = {}, {}
            self.hist_data = None
            self.update_histogram()
            self.sync_current()
            self.draw_preview()
            children = self.tree.get_children()
            if children:
                self.tree.selection_set(children[0])
                self.select()
            else:
                self.status.set('拖入图像或文件夹开始')

    def choose_output(self):
        folder = filedialog.askdirectory()
        if folder: self.output.set(folder)

    def open_output(self):
        path = Path(self.output.get()).resolve(); path.mkdir(parents=True,exist_ok=True)
        if os.name == 'nt': os.startfile(path)

    def export(self, batch):
        self.commit_caption()
        if self.exporting:
            messagebox.showinfo('正在导出', '请等待当前批次完成。'); return
        keys = list(self.items) if batch else ([self.current] if self.current else [])
        if not keys:
            self.status.set('请先选择一张已读取的图像')
            return
        if any(self.items[k] is None and self.tree.item(k,'values')[0] == '读取中' for k in keys):
            messagebox.showinfo('正在识别', '请等待所选图像识别完成。'); return
        try:
            settings = self.get_settings()
            folder = Path(self.output.get()).resolve(); folder.mkdir(parents=True,exist_ok=True)
        except Exception as e:
            messagebox.showerror('无法导出', str(e)); return
        # Snapshot the entire job so edits during export cannot alter its parameters.
        jobs = [(k,copy.copy(self.items[k]),self.custom_crops.get(k),self.scales.get(k),self.marks.get(k)) for k in keys]
        self.cancel.clear(); self.exporting = True
        self.progress.pack(side='right', padx=(12, 0))
        self.progress.configure(maximum=len(jobs), value=0)
        def worker():
            rows=[]; failures=[]; successes=0
            for i,(key,a,crop,scale,marks) in enumerate(jobs):
                if self.cancel.is_set(): break
                try:
                    if a is None: raise ValueError('图像读取失败')
                    path,report = export_image(a,settings,folder,crop,scale,marks)
                    successes+=1
                    rows.append({'input':key,'output':str(path),'status':'成功','message':report['warnings']})
                    self.events.put(('export_progress',key,str(path),i+1,len(jobs)))
                except Exception as e:
                    failures.append(f'{Path(key).name}：{e}')
                    rows.append({'input':key,'output':'','status':'失败','message':str(e)})
                    self.events.put(('export_progress',key,None,i+1,len(jobs)))
            from datetime import datetime
            log = folder / ('batch_' + datetime.now().strftime('%Y%m%d_%H%M%S_%f') + '.csv')
            try:
                with log.open('w', newline='', encoding='utf-8-sig') as f:
                    writer=csv.DictWriter(f,fieldnames=['input','output','status','message']);writer.writeheader();writer.writerows(rows)
            except OSError as e: failures.append(f'批处理记录保存失败：{e}')
            self.events.put(('export_done',successes,failures,self.cancel.is_set(),str(log)))
        threading.Thread(target=worker,daemon=True).start()

    def copy_current_image(self):
        if not self.current or not self.items.get(self.current):
            self.status.set('请先选择一张已读取的图像。')
            return
        try:
            self.commit_caption()
            from .clipboard import copy_image
            settings = self.get_settings()
            image, _ = render(self.items[self.current], settings,
                              self.custom_crops.get(self.current), self.scales.get(self.current), self.annotations)
            copy_image(image, self.root.winfo_id())
            self.status.set(f'已复制当前处理图片（{image.width} × {image.height} px），可直接粘贴。')
        except Exception as e:
            self.status.set(f'复制失败：{e}')
            messagebox.showerror('无法复制图片', str(e))

    def drag_export(self, event):
        if not self.current: return ('none', DND_FILES, '')
        try:
            self.commit_caption()
            settings = self.get_settings()
            # Render on drag so the dragged image always reflects current controls.
            image, report = render(self.items[self.current],settings,self.custom_crops.get(self.current),self.scales.get(self.current),self.annotations)
            path = Path(self.drag_temp.name) / (Path(self.current).stem + '_SEM.png')
            image.save(path)
            return (COPY, DND_FILES, (str(path),))
        except Exception as e:
            self.status.set(str(e)); return ('none', DND_FILES, '')

    def save_preset(self):
        try: values = asdict(self.get_settings())
        except Exception as e: messagebox.showerror('参数有误', str(e)); return
        path = filedialog.asksaveasfilename(defaultextension='.json', filetypes=[('预设','*.json')])
        if path: Path(path).write_text(json.dumps(values,ensure_ascii=False,indent=2),encoding='utf-8')

    def load_preset(self):
        path = filedialog.askopenfilename(filetypes=[('预设','*.json')])
        if not path: return
        before = {key:v.get() for key,v in self.vars.items()}
        try:
            values = json.loads(Path(path).read_text(encoding='utf-8'))
            for key,value in values.items():
                if key in self.vars: self.vars[key].set(value)
            self.get_settings(); self.schedule_preview()
        except Exception as e:
            for key,value in before.items(): self.vars[key].set(value)
            messagebox.showerror('预设读取失败',str(e))

    def close(self):
        if self.exporting:
            messagebox.showinfo('正在导出','请等待导出结束，或先取消批处理。'); return
        self.cancel.set()
        for task in (self.poll_task, self.preview_pending, self.redraw_task):
            if task:
                self.root.after_cancel(task)
        self.drag_temp.cleanup()
        self.root.destroy()


def main():
    root = TkinterDnD.Tk() if TkinterDnD else tk.Tk()
    app = App(root)
    import sys
    if len(sys.argv) > 1: app.add_paths(sys.argv[1:])
    root.mainloop()
