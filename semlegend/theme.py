"""Small native Tk styles and vector-like glyphs, with no theme dependencies."""
import tkinter as tk
from tkinter import ttk
from PIL import Image, ImageDraw, ImageTk

INK = '#192636'
MUTED = '#647286'
LINE = '#e3e8ee'
TEAL = '#007c70'
MINT = '#e2f5f0'
LIGHT = '#f4f6fa'
DARK = '#232932'
FONT = ('Microsoft YaHei UI', -13)
SMALL = ('Microsoft YaHei UI', -12)
BOLD = ('Microsoft YaHei UI', -14, 'bold')


def logo(size=36):
    im = Image.new('RGBA', (144, 144))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, 143, 143), radius=37, fill=TEAL)
    d.line((29, 77, 29, 40, 53, 65, 78, 40, 78, 77), fill='white', width=11, joint='curve')
    d.line((100, 39, 100, 79), fill='#9cf4d9', width=10)
    d.line((27, 101, 116, 101), fill='white', width=10)
    for x in (32, 58, 84, 110):
        d.line((x, 94, x, 115 if x in (32,110) else 107), fill='white', width=8)
    return im.resize((size, size), Image.Resampling.LANCZOS)


def icon(name, color):
    im = Image.new('RGBA', (72, 72))
    d = ImageDraw.Draw(im)
    def line(*coords):
        d.line([v*4 for v in coords], fill=color, width=6, joint='curve')
    def rect(*coords):
        d.rounded_rectangle([v*4 for v in coords], radius=5, outline=color, width=6)
    if name == 'add':
        line(3,9,15,9)
        line(9,3,9,15)
    elif name == 'folder':
        line(2,14,2,4,7,4,9,6,16,6,16,14,2,14)
        line(2,8,16,8)
    elif name == 'copy':
        rect(6,6,15,16)
        line(3,12,3,2,12,2,12,4)
    elif name == 'export':
        line(9,2,9,12)
        line(4,7,9,12,14,7)
        line(2,12,2,16,16,16,16,12)
    elif name == 'crop':
        line(5,1,5,13,17,13)
        line(1,5,13,5,13,17)
    elif name == 'rule':
        line(2,4,16,4,16,14,2,14,2,4)
        for x in (5,9,13):
            line(x,4,x,9 if x == 9 else 7)
    elif name == 'edit':
        line(3,2,3,15,7,11,10,16,13,14,10,9,16,8,3,2)
    elif name in ('undo', 'redo'):
        line(7,3,2,8,7,13)
        line(2,8,10,8,13,9,15,11,16,15)
        if name == 'redo':
            im = im.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
    elif name == 'fit':
        for x, dx in ((3,4),(15,-4)):
            for y, dy in ((3,4),(15,-4)):
                line(x+dx,y,x,y,x,y+dy)
    elif name == 'text':
        line(3,6,3,3,15,3,15,6)
        line(9,3,9,15)
        line(6,15,12,15)
    elif name == 'trash':
        line(2,5,16,5)
        line(6,4,6,2,12,2,12,4)
        line(4,6,5,16,13,16,14,6)
        line(9,8,9,13)
    elif name == 'preset':
        for y, x in ((4,10),(9,6),(14,12)):
            line(2,y,16,y)
            d.ellipse((x*4-7,y*4-7,x*4+7,y*4+7), fill=color)
    return ImageTk.PhotoImage(im.resize((18,18), Image.Resampling.LANCZOS))


def setup(root):
    root.configure(bg='white')
    root.option_add('*TCombobox*Listbox.font', FONT)
    root.option_add('*Menu.font', FONT)
    s = ttk.Style(root)
    s.theme_use('clam')
    s.configure('.', font=FONT, foreground=INK, background='white',
                bordercolor=LINE, darkcolor=LINE, lightcolor=LINE,
                focuscolor=TEAL, selectbackground=MINT, selectforeground=TEAL)
    s.configure('TFrame', background='white')
    s.configure('TLabel', background='white', foreground=INK)
    s.configure('Title.TLabel', font=('Segoe UI', -21, 'bold'))
    s.configure('Heading.TLabel', font=BOLD)
    s.configure('Sub.TLabel', font=SMALL, foreground=MUTED)
    s.configure('Brand.TLabel', font=('Microsoft YaHei UI', -17, 'bold'), foreground=TEAL)
    s.configure('TSeparator', background=LINE, bordercolor=LINE, lightcolor=LINE, darkcolor=LINE)
    s.configure('TButton', padding=(11, 7), relief='flat', anchor='center', background=LIGHT,
                foreground=INK, borderwidth=0, bordercolor=LIGHT, focusthickness=1)
    for name, bg, fg, active in (('TButton', LIGHT, INK, '#e7edf4'),
                                  ('Main.TButton', TEAL, 'white', '#00685e'),
                                  ('Plain.TButton', 'white', MUTED, LIGHT),
                                  ('Stage.TButton', DARK, '#c3cdd9', '#39424e'),
                                  ('Mint.TButton', MINT, TEAL, '#d0eee7')):
        s.configure(name, background=bg, foreground=fg, bordercolor=bg, lightcolor=bg, darkcolor=bg)
        for prop in ('background', 'lightcolor', 'darkcolor', 'bordercolor'):
            s.map(name, **{prop: [('pressed', active), ('active', active)]})
        s.map(name, foreground=[('disabled', '#929ead')])
    s.configure('Plain.TButton', padding=(7, 5))
    s.configure('Stage.TButton', padding=(6, 4))
    s.configure('TCheckbutton', padding=(0, 4), background='white', indicatorbackground='white',
                indicatorforeground=TEAL, indicatormargin=6)
    s.map('TCheckbutton', background=[('active','white')], indicatorbackground=[('selected',TEAL)],
          indicatorforeground=[('selected','white')])
    s.configure('Treeview', rowheight=66, indent=0, borderwidth=0,
                font=FONT, background='white', fieldbackground='white', foreground=INK)
    s.layout('Treeview', [('Treeview.treearea', {'sticky':'nswe'})])
    s.layout('Item', [('Treeitem.padding', {'sticky':'nswe', 'children': [
        ('Treeitem.image', {'side':'left', 'sticky':''}),
        ('Treeitem.text', {'side':'left', 'sticky':''})]})])
    s.map('Treeview', background=[('selected', MINT)], foreground=[('selected', TEAL)])
    s.configure('TEntry', padding=6, fieldbackground=LIGHT, bordercolor=LINE)
    for kind in ('TCombobox','TSpinbox'):
        s.configure(kind, padding=5, fieldbackground=LIGHT, arrowcolor=MUTED, arrowsize=12,
                    background=LIGHT, lightcolor=LIGHT, darkcolor=LIGHT)
        s.map(kind, fieldbackground=[('readonly', LIGHT)], foreground=[('readonly', INK)],
              bordercolor=[('focus', TEAL)], selectbackground=[('readonly', LIGHT)],
              selectforeground=[('readonly', INK)])
    knob = Image.new('RGBA', (64,64))
    ImageDraw.Draw(knob).ellipse((2,2,61,61),fill=TEAL,outline='white',width=6)
    track = Image.new('RGBA', (5,16))
    ImageDraw.Draw(track).rectangle((0,6,4,9),fill='#dce5eb')
    root.knob = ImageTk.PhotoImage(knob.resize((16,16),Image.Resampling.LANCZOS))
    root.track = ImageTk.PhotoImage(track)
    s.element_create('Micro.slider', 'image', root.knob, sticky='')
    s.element_create('Micro.trough', 'image', root.track, border=0, sticky='ew')
    s.layout('Horizontal.TScale', [('Micro.trough', {'sticky':'ew', 'children':[
        ('Micro.slider', {'side':'left','sticky':''})]})])
    s.map('Horizontal.TScale', background=[('active','#009986')])
    s.configure('Vertical.TScrollbar', arrowsize=9, troughcolor='white', background='#dce3eb',
                borderwidth=0, arrowcolor=MUTED, gripcount=0)
    s.configure('Horizontal.TProgressbar', thickness=4, background=TEAL, troughcolor=LINE,
                bordercolor=LINE, lightcolor=TEAL, darkcolor=TEAL)
    root.brand_icon = ImageTk.PhotoImage(logo())
    root.iconphoto(True, root.brand_icon)


def button(parent, label, command, glyph=None, style='TButton', **kwargs):
    opts = {}
    if glyph:
        color = {'Stage.TButton':'#c3cdd9','Main.TButton':'white','Mint.TButton':TEAL}.get(style, MUTED)
        opts['image'] = icon(glyph, color)
        opts['compound'] = 'left'
        if label:
            label = '  ' + label
    w = ttk.Button(parent, text=label, command=command, style=style, width=0, cursor='hand2', **opts, **kwargs)
    w.glyph = opts.get('image')
    return w


def segments(parent, choices, variable, command, dark=False):
    """A keyboard-accessible set of radio buttons with a single selection."""
    bg = DARK if dark else LIGHT
    frame = tk.Frame(parent, bg=bg, padx=3, pady=3)
    for label, value, glyph in choices:
        img = icon(glyph, '#a2cfca' if dark else MUTED) if glyph else None
        w = tk.Radiobutton(frame, text=('  ' if img else '') + label, variable=variable,
                           value=value, image=img or '', compound='left', command=command, indicatoron=False,
                           font=FONT, padx=9, pady=5, cursor='hand2', bd=0, highlightthickness=0,
                           relief='flat', offrelief='flat', overrelief='flat',
                           background=bg, foreground='#f1f5fa' if dark else INK,
                           activebackground='#455462' if dark else '#e7eef3',
                           activeforeground='white' if dark else TEAL,
                           selectcolor='#37605f' if dark else '#d4efe9')
        w.glyph = img
        w.pack(side='left', fill='x', expand=True)
    return frame
