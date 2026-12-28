"""Window layout and inspector panels for MicroMark."""
import tkinter as tk
from tkinter import font as tkfont
from tkinter import ttk

from .core import ROOT
from .theme import DARK, FONT, LINE, MUTED, SMALL, TEAL, button, segments, setup
from .workspace import STAGE


class Panels:
    def _build(self):
        setup(self.root)
        self.count = tk.StringVar(value='0 张')
        self.tab = tk.StringVar(value='调色')
        self.zoom_text = tk.StringVar(value='100%')
        self.hint = tk.StringVar()
        self.caption_var = tk.StringVar()
        self.caption_target = None
        self.scale_detail = tk.StringVar(value='尚未选择图像')
        self.position_detail = tk.StringVar(value='使用默认位置')
        self._header()
        ttk.Separator(self.root).pack(fill='x')
        self._footer()
        body = ttk.Frame(self.root)
        body.pack(fill='both', expand=True)
        body.rowconfigure(0, weight=1)
        body.columnconfigure(1, weight=1)
        self.sidebar = ttk.Frame(body, width=235)
        self.sidebar.grid(row=0, column=0, sticky='ns')
        self.sidebar.pack_propagate(False)
        self._queue(self.sidebar)
        self.stage = tk.Frame(body, bg=STAGE)
        self.stage.grid(row=0, column=1, sticky='nsew')
        self.inspector = ttk.Frame(body, width=298)
        self.inspector.grid(row=0, column=2, sticky='ns')
        self.inspector.pack_propagate(False)
        self._stage(self.stage)
        self._inspector(self.inspector)
        self.sync_tools()
        self.root.bind('<F11>', self.focus_mode)
        self.root.bind('<Control-Shift-S>', lambda e: self.export(True))

    def _header(self):
        top = ttk.Frame(self.root, padding=(17, 12))
        top.pack(fill='x')
        ttk.Label(top, image=self.root.brand_icon).pack(side='left')
        ttk.Label(top, text='MicroMark', style='Title.TLabel').pack(side='left', padx=(9, 7))
        ttk.Label(top, text='微刻', style='Brand.TLabel').pack(side='left', padx=(0, 22))
        button(top, '导入图像', self.add_files, 'add', 'Mint.TButton').pack(side='left')
        button(top, '文件夹', self.add_folder, 'folder', 'Plain.TButton').pack(side='left', padx=6)
        button(top, '导出当前', lambda: self.export(False), 'export', 'Main.TButton').pack(side='right')
        button(top, '复制图片', self.copy_current_image, 'copy').pack(side='right', padx=8)
        presets = button(top, '预设  ▾', lambda: self.preset_menu(presets), 'preset', 'Plain.TButton')
        presets.pack(side='right', padx=8)

    def preset_menu(self, widget):
        menu = tk.Menu(self.root, tearoff=False)
        menu.add_command(label='读取预设…', command=self.load_preset)
        menu.add_command(label='保存当前参数…', command=self.save_preset)
        menu.tk_popup(widget.winfo_rootx(), widget.winfo_rooty()+widget.winfo_height())

    def _footer(self):
        bottom = ttk.Frame(self.root, padding=(15, 6))
        bottom.pack(side='bottom', fill='x')
        ttk.Separator(self.root).pack(side='bottom', fill='x')
        self.progress = ttk.Progressbar(bottom, length=115, mode='determinate')
        self.queue_info = tk.StringVar()
        status = ttk.Label(bottom, textvariable=self.status, style='Sub.TLabel', width=1)
        status.pack(side='left', fill='x', expand=True)
        self.queue_info.trace_add('write', lambda *_: status.configure(
            textvariable=self.queue_info if self.queue_info.get() else self.status))

    def _queue(self, parent):
        row = ttk.Frame(parent, padding=(16, 14, 12, 13))
        row.pack(fill='x')
        ttk.Label(row, text='图像队列', style='Heading.TLabel').pack(side='left')
        ttk.Label(row, textvariable=self.count, style='Sub.TLabel').pack(side='right')
        side = ttk.Frame(parent, padding=(9, 8))
        side.pack(fill='x', side='bottom')
        button(side, '打开样例', self.load_samples, style='Plain.TButton').pack(side='left')
        button(side, '移除', self.remove, 'trash', 'Plain.TButton').pack(side='right')
        ttk.Separator(parent).pack(side='bottom', fill='x', padx=12)
        self.queue_font = tkfont.Font(root=self.root, font=FONT)
        self.tree = ttk.Treeview(parent, columns=('state',), displaycolumns=(), show='tree',
                                 selectmode='extended', height=1)
        self.tree.column('#0', width=215, minwidth=100)
        scroll = ttk.Scrollbar(parent, orient='vertical', command=self.tree.yview)
        scroll.pack(side='right', fill='y')
        self.tree.configure(yscrollcommand=scroll.set)
        self.tree.pack(fill='both', expand=True)
        self.tree.tag_configure('warn', foreground='#a56218')
        self.tree.tag_configure('error', foreground='#b83a49')
        self.tree.bind('<<TreeviewSelect>>', self.select)
        self.tree.bind('<Motion>', self.queue_hover)
        self.tree.bind('<Leave>', lambda e: self.queue_info.set(''))
        self.tree.bind('<Double-Button-1>', lambda e: self.open_tab('标注'))
        self.root.bind('<Delete>', lambda e: self.remove() if self.root.focus_get() == self.tree else None)

    def load_samples(self):
        self.add_paths([ROOT / 'example'])

    def queue_text(self, key, state):
        from pathlib import Path
        name = Path(key).name
        if self.queue_font.measure(name) > 143:
            suffix = name[-7:]
            lead = name[:-7]
            while lead and self.queue_font.measure(lead+'…'+suffix) > 143:
                lead = lead[:-1]
            name = lead + '…' + suffix
        return name + '\n' + state

    def queue_hover(self, event):
        key = self.tree.identify_row(event.y)
        self.queue_info.set(key)

    def _stage(self, parent):
        top = tk.Frame(parent, bg=DARK, padx=8, pady=7)
        top.pack(fill='x')
        self.tool_group = segments(top, [('移动','查看','edit'), ('裁剪','框选裁剪','crop'),
                                         ('校准','画线校准','rule')], self.mode, self.change_mode, True)
        self.tool_group.pack(side='left')
        button(top, '图注', self.edit_caption, 'text', 'Stage.TButton').pack(side='left', padx=(3, 0))
        self.views = segments(top, [('原图','原始图像',None), ('结果','处理结果',None),
                                    ('对比','并排对比',None)], self.preview_kind, self.change_view, True)
        self.views.pack(side='right')
        foot = tk.Frame(parent, bg=DARK, padx=9, pady=6)
        foot.pack(side='bottom', fill='x')
        self.undo_button = button(foot, '', self.history, 'undo', 'Stage.TButton')
        self.undo_button.pack(side='left')
        self.redo_button = button(foot, '', lambda: self.history(True), 'redo', 'Stage.TButton')
        self.redo_button.pack(side='left')
        focus = button(foot, '专注', self.focus_mode, style='Stage.TButton')
        focus.pack(side='right')
        fit = button(foot, '', self.fit, 'fit', 'Stage.TButton')
        fit.pack(side='right')
        for widget, help_text in ((self.undo_button, '撤销当前图的操作    Ctrl+Z'),
                                  (self.redo_button, '重做当前图的操作    Ctrl+Y'),
                                  (fit, '适应窗口    Ctrl+0'), (focus, '隐藏或恢复两侧面板    F11')):
            widget.bind('<Enter>', lambda e, text=help_text: self.queue_info.set(text))
            widget.bind('<Leave>', lambda e: self.queue_info.set(''))
        button(foot, '＋', lambda: self.zoom_by(1.2), style='Stage.TButton').pack(side='right')
        tk.Label(foot, textvariable=self.zoom_text, font=('Segoe UI', -13), width=6,
                 fg='#e4eaf1', bg=DARK).pack(side='right')
        button(foot, '－', lambda: self.zoom_by(1/1.2), style='Stage.TButton').pack(side='right')
        tk.Label(foot, textvariable=self.detail, font=SMALL, bg=DARK, fg='#c6cfdb',
                 anchor='w', width=1).pack(side='left', fill='x', expand=True, padx=6)
        tk.Label(parent, textvariable=self.hint, bg=STAGE, fg='#aab7c9', font=SMALL,
                 height=2, width=1).pack(side='bottom', fill='x')
        self.canvas = tk.Canvas(parent, bg=STAGE, width=1, height=1, highlightthickness=0)
        self.canvas.pack(fill='both', expand=True)
        self.setup_canvas()

    def focus_mode(self, event=None):
        if self.sidebar.winfo_ismapped():
            self.sidebar.grid_remove()
            self.inspector.grid_remove()
        else:
            self.sidebar.grid()
            self.inspector.grid()
        self.canvas.focus_set()
        return 'break'

    def sync_tools(self):
        self.undo_button.configure(state='normal' if self.undo_stacks.get(self.current) else 'disabled')
        self.redo_button.configure(state='normal' if self.redo_stacks.get(self.current) else 'disabled')
        self.position_detail.set('当前图已单独定位' if self.annotations.bar is not None or
                                 self.annotations.caption_pos is not None else '使用默认位置')
        if not self.current:
            text = ''
        elif self.mode.get() == '框选裁剪':
            text = '拖出保留区域，松开应用    ·    Esc 取消'
        elif self.mode.get() == '画线校准':
            text = '先填原标尺长度，再连接两端    ·    Esc 取消'
        elif self.preview_kind.get() == '原始图像':
            text = '原图只读    ·    切回结果可拖动标注'
        elif self.selected:
            text = '方向键微调    ·    Shift 加速    ·    Esc 取消选择'
        elif self.layers:
            text = '拖动标注    ·    滚轮缩放    ·    双击添加图注'
        else:
            text = '滚轮缩放    ·    双击添加图注'
        self.hint.set(text)

    def open_tab(self, name):
        if not self.inspector.grid_info():
            self.focus_mode()
        self.tab.set(name)
        self.show_tab()

    def show_tab(self):
        for name, frame in self.pages.items():
            if self.tab.get() == name:
                frame.grid()
            else:
                if str(self.root.focus_get()).startswith(str(frame) + '.'):
                    self.canvas.focus_set()
                frame.grid_remove()
        if self.tab.get() == '标注':
            self.scrollers['标注'].yview_moveto(0)

    def _inspector(self, parent):
        segments(parent, [(t,t,None) for t in ('调色','标注','导出')], self.tab, self.show_tab).pack(
            fill='x', padx=14, pady=(14, 11))
        ttk.Separator(parent).pack(fill='x')
        stack = ttk.Frame(parent)
        stack.pack(expand=True, fill='both')
        stack.rowconfigure(0, weight=1)
        stack.columnconfigure(0, weight=1)
        self.pages, self.scrollers = {}, {}
        for name, build in [('调色', self._tone), ('标注', self._marks), ('导出', self._output)]:
            page = self.pages[name] = ttk.Frame(stack)
            page.grid(row=0, column=0, sticky='nsew')
            c = self.scrollers[name] = tk.Canvas(page, bg='white', highlightthickness=0, width=1, height=1)
            scrollbar = ttk.Scrollbar(page, orient='vertical', command=c.yview)
            c.configure(yscrollcommand=scrollbar.set)
            scrollbar.pack(side='right', fill='y')
            c.pack(side='left', fill='both', expand=True)
            content = ttk.Frame(c, padding=(16, 13, 9, 16))
            win = c.create_window((0,0), window=content, anchor='nw')
            content.bind('<Configure>', lambda e, canvas=c: canvas.configure(scrollregion=canvas.bbox('all')))
            c.bind('<Configure>', lambda e, canvas=c, item=win: canvas.itemconfigure(item, width=e.width))
            build(content)
        self.root.bind('<MouseWheel>', self.scroll_inspector, add='+')
        self.show_tab()

    def scroll_inspector(self, event):
        c = self.scrollers[self.tab.get()]
        if not str(event.widget).startswith(str(c)):
            return
        if c.yview() != (0., 1.):
            c.yview_scroll(-1 if event.delta > 0 else 1, 'units')
        return 'break'

    def heading(self, parent, title, subtitle=''):
        row = ttk.Frame(parent)
        row.pack(fill='x', pady=(0,7))
        ttk.Label(row, text=title, style='Heading.TLabel').pack(side='left')
        if subtitle:
            ttk.Label(row, text=subtitle, style='Sub.TLabel').pack(side='right')
        return row

    def divider(self, parent):
        ttk.Separator(parent).pack(fill='x', pady=14)

    def _tone(self, p):
        self.heading(p, '灰度分布', '处理后 · 不含标注')
        self.histogram = tk.Canvas(p, height=62, width=1, highlightthickness=0, bg='#f5f8fb')
        self.histogram.pack(fill='x')
        self.histogram.bind('<Configure>', lambda e: self.update_histogram())
        self.hist_data = None
        self.combo(p, 'tone', '亮度统一方式', ['逐图自动', '固定黑白场', '保留原始'])
        self.levels = ttk.Frame(p)
        self.levels.pack(fill='x', pady=(6, 0))
        self.auto_fields = ttk.Frame(self.levels)
        self.fixed_fields = ttk.Frame(self.levels)
        self.number(self.auto_fields, 'low', '黑场百分位', 0, 25, .1)
        self.number(self.auto_fields, 'high', '白场百分位', 75, 100, .1)
        self.number(self.fixed_fields, 'black', '黑场  /  0–255', 0, 254, 1)
        self.number(self.fixed_fields, 'white', '白场  /  0–255', 1, 255, 1)
        self.vars['tone'].trace_add('write', self.sync_tone)
        self.sync_tone()
        self.divider(p)
        self.heading(p, '明暗调整', '整批生效')
        self.slider(p, 'brightness', '亮度', -100, 100)
        self.slider(p, 'contrast', '对比度', .2, 3)
        self.slider(p, 'gamma', 'Gamma', .2, 3)
        button(p, '重置调色', self.reset_tone).pack(fill='x', pady=(14, 0))
        self.divider(p)
        self.heading(p, '裁剪')
        self.check(p, 'auto_crop', '自动裁掉底部信息栏')
        button(p, '清除当前手动裁剪', self.reset_crop, style='Plain.TButton').pack(anchor='w')

    def sync_tone(self, *args):
        self.auto_fields.pack_forget()
        self.fixed_fields.pack_forget()
        group = {'逐图自动':self.auto_fields, '固定黑白场':self.fixed_fields}.get(self.vars['tone'].get())
        if group is not None:
            group.pack(fill='x')

    def update_histogram(self):
        c = self.histogram
        c.delete('all')
        w, h = c.winfo_width(), c.winfo_height()
        if not self.hist_data:
            c.create_text(w/2, h/2, text='导入后显示直方图', font=SMALL, fill=MUTED)
            return
        for x in (.25, .5, .75):
            c.create_line(w*x, 0, w*x, h, fill=LINE, dash=(3, 3))
        peak = max(1, max(self.hist_data))
        points = [(i*w/255, h-1-(h-7)*v/peak) for i,v in enumerate(self.hist_data)]
        c.create_polygon([(0,h), *points, (w,h)], fill='#b0e3d9')
        c.create_line(points, fill=TEAL, width=1.3)

    def _marks(self, p):
        self.heading(p, '图注', '仅当前图')
        row = ttk.Frame(p)
        row.pack(fill='x')
        self.caption_entry = ttk.Entry(row, textvariable=self.caption_var, width=10)
        self.caption_entry.pack(side='left', fill='x', expand=True)
        self.caption_entry.bind('<Return>', self.commit_caption)
        self.caption_entry.bind('<FocusOut>', self.commit_caption)
        self.caption_entry.bind('<Escape>', self.cancel_caption)
        button(row, '应用', self.commit_caption, style='Mint.TButton').pack(side='right', padx=(5,0))
        row = ttk.Frame(p)
        row.pack(fill='x', pady=(4,0))
        ttk.Label(row, textvariable=self.position_detail, style='Sub.TLabel').pack(side='left')
        button(row, '复位位置', self.reset_positions, style='Plain.TButton').pack(side='right')
        self.divider(p)
        self.heading(p, '尺度校准', '仅当前图')
        ttk.Label(p, textvariable=self.scale_detail, style='Sub.TLabel', wraplength=245).pack(anchor='w')
        row = ttk.Frame(p)
        row.pack(fill='x', pady=(7,3))
        ttk.Entry(row, textvariable=self.scale_var, width=10).pack(side='left', fill='x', expand=True)
        ttk.Label(row, text=' nm/px  ', style='Sub.TLabel').pack(side='left')
        button(row, '应用', self.apply_scale, style='Mint.TButton').pack(side='right')
        row = ttk.Frame(p)
        row.pack(fill='x')
        button(row, '识别依据', self.show_recognition, style='Plain.TButton').pack(side='left')
        button(row, '恢复自动尺度', self.reset_scale, style='Plain.TButton').pack(side='right')
        row = ttk.Frame(p)
        row.pack(fill='x', pady=(5,0))
        ttk.Label(row, text='原标尺长度').pack(side='left')
        unit = ttk.Combobox(row, textvariable=self.cal_unit, values=['nm', 'µm', 'mm'], width=4,
                            state='readonly')
        unit.pack(side='right')
        unit.bind('<MouseWheel>', self.scroll_inspector)
        ttk.Entry(row, textvariable=self.cal_length, width=7).pack(side='right', padx=5)
        self.divider(p)
        self.heading(p, '标尺与样式', '整批生效')
        self.check(p, 'add_bar', '显示标尺')
        self.number(p, 'bar_nm', '长度 · nm（0 自动）', 0, 1e10, 1000)
        self.combo(p, 'corner', '默认位置', ['左下','右下','左上','右上'])
        self.combo(p, 'color', '标注颜色', ['白色','黑色'])
        self.check(p, 'outline', '标注描边')
        self.number(p, 'font_ratio', '字号 / 图高', .01, .15, .005)
        self.number(p, 'thickness_ratio', '线宽 / 图高', .002, .06, .002)
        self.number(p, 'margin_ratio', '边距 / 短边', .01, .25, .005)
        self.number(p, 'auto_bar_min_ratio', '自动最小长度 / 图宽', .01, .5, .01)

    def cancel_caption(self, event):
        self.caption_var.set(self.annotations.caption)
        self.caption_target = None
        self.inline_caption.place_forget()
        self.canvas.focus_set()
        self.sync_tools()
        self.status.set('已取消编辑图注')
        return 'break'

    def _output(self, p):
        self.heading(p, '导出设置')
        self.combo(p, 'output_format', '无损格式', ['PNG', 'TIFF'])
        self.number(p, 'output_width', '宽度 · px（0 原图）', 0, 16384, 128)
        ttk.Label(p, text='输出文件夹').pack(anchor='w', pady=(10, 5))
        ttk.Entry(p, textvariable=self.output).pack(fill='x')
        row = ttk.Frame(p)
        row.pack(fill='x', pady=6)
        button(row, '选择文件夹', self.choose_output).pack(side='left')
        button(row, '打开目录', self.open_output, style='Plain.TButton').pack(side='right')
        self.divider(p)
        self.heading(p, '当前图像')
        button(p, '导出当前图像', lambda: self.export(False), 'export', 'Main.TButton').pack(fill='x')
        button(p, '复制到剪贴板', self.copy_current_image, 'copy').pack(fill='x', pady=7)
        self.drag_button = ttk.Label(p, text='按住这里拖出 PNG', anchor='center', padding=12,
                                     background='#e7f5f2', foreground=TEAL, cursor='hand2')
        self.drag_button.pack(fill='x')
        self.divider(p)
        self.heading(p, '批量导出')
        button(p, '导出全部图像', lambda: self.export(True), 'export', 'Main.TButton').pack(fill='x')
        button(p, '取消批处理', self.cancel.set).pack(fill='x', pady=7)
        ttk.Label(p, text='每张图保留各自的裁剪、校准和标注位置。导出时同时保存处理记录。',
                  style='Sub.TLabel', wraplength=234).pack(anchor='w', pady=(4,0))
