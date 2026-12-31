# Сборка сайта: python3 src/build.py
# Собирает index.html и страницы сборок из исходников в src/ (стили и иконки встраиваются в HTML).
# Быстрая сборка только тестовой страницы: python3 src/build.py --test-only
# (секунды вместо ~10 минут: не трогает страницы сборок, sitemap и нарезку фото).
import os,re,sys
TEST_ONLY='--test-only' in sys.argv
SRC=os.path.dirname(os.path.abspath(__file__))
ROOT=os.path.dirname(SRC)
os.chdir(SRC)
# Обложки роликов: уменьшенные копии poster.jpg с Kinescope (~700 КБ → ~30 КБ)
# лежат в assets/video-poster/. Если для нового ролика копии нет — создаём.
if not TEST_ONLY:
    try:
        sys.path.insert(0, os.path.join(ROOT, 'tools'))
        import gen_video_posters
        gen_video_posters.main()
    except Exception as _poster_err:
        print('video posters skipped:', _poster_err)
A='icons/'
def svg(name, attrs, folder=None):
    s=open((folder or A)+name,encoding='utf-8').read()
    s=re.sub(r'<\?xml[^>]*\?>\s*','',s).strip()
    s=re.sub(r'<metadata>.*?</metadata>','',s)
    s=re.sub(r'></(path|rect|circle|stop)>','/>',s)
    s=re.sub(r'<svg ', '<svg '+attrs+' ', s, count=1)
    return s
logo_icon=svg('logo-icon.svg','class="logo__icon" aria-hidden="true"')
logo_word=svg('logo2.svg','class="logo__word" aria-hidden="true"')
max_svg=svg('MAX.svg','width="35" height="35" aria-hidden="true"').replace('id="a"','id="mx-a"').replace('id="b"','id="mx-b"').replace('id="c"','id="mx-c"').replace('id="d"','id="mx-d"').replace('href="#a"','href="#mx-a"').replace('href="#b"','href="#mx-b"').replace('url(#c)','url(#mx-c)').replace('url(#d)','url(#mx-d)')
vk_svg=re.sub(r' width="800px" height="800px"','',svg('vk-v2-svgrepo-com.svg','width="35" height="35" aria-hidden="true"'))
tg_svg='<svg width="35" height="35" viewBox="0 0 100 100" aria-hidden="true"><circle cx="50" cy="50" r="46" fill="#fff"/><path fill="#29a9eb" fill-rule="evenodd" d="M50 100c27.614 0 50-22.386 50-50S77.614 0 50 0 0 22.386 0 50s22.386 50 50 50Zm21.977-68.056c.386-4.38-4.24-2.576-4.24-2.576-3.415 1.414-6.937 2.85-10.497 4.302-11.04 4.503-22.444 9.155-32.159 13.734-5.268 1.932-2.184 3.864-2.184 3.864l8.351 2.577c3.855 1.16 5.91-.129 5.91-.129l17.988-12.238c6.424-4.38 4.882-.773 3.34.773l-13.49 12.882c-2.056 1.804-1.028 3.35-.129 4.123 2.55 2.249 8.82 6.364 11.557 8.16.712.467 1.185.778 1.292.858.642.515 4.111 2.834 6.424 2.319 2.313-.516 2.57-3.479 2.57-3.479l3.083-20.226c.462-3.511.993-6.886 1.417-9.582.4-2.546.705-4.485.767-5.362Z"/></svg>'

# ---------- контент сайта из content/*.json: правится в админке /admin ----------
import json as _json
def load_content(name,default):
    try:
        return _json.load(open(os.path.join(ROOT,'content',name),encoding='utf-8'))
    except FileNotFoundError:
        return default
S=load_content('settings.json',{})            # контакты, соцсети, цифры рейтинга
H=load_content('home.json',{})                # тексты главной
P=load_content('perks.json',{}).get('perks') or []  # блок «Наши преимущества»
F=load_content('faq.json',{})                 # вопросы и ответы (управляется в админке)
_codes=load_content('codes.json',{})          # коды счётчиков для всех страниц
# Ссылка на открытие чата Jivosite (кнопки «Связаться» и другие контакты).
_JIVO_HREF="javascript:jivo_api.open({start:'menu'})"

def inject_code(html):
    """Вставляет коды из CMS: head_code — перед </head>, body_code — перед </body>,
    а также верхнее уведомление на все страницы сайта.
    Значение может быть строкой или объектом {code, lang} (так сохраняет виджет кода)."""
    def text(v):
        if isinstance(v,dict): v=v.get('code') or ''
        return (v or '').strip()
    if _notice_css: html=html.replace('</head>',_notice_css+'\n</head>',1)
    if _notice_html: html=html.replace('<body>','<body>\n'+_notice_html,1)
    head=text(_codes.get('head_code'))
    body=text(_codes.get('body_code'))
    if head: html=html.replace('</head>',head+'\n</head>',1)
    if body: html=html.replace('</body>',body+'\n</body>',1)
    return html

_css=open('page.css',encoding='utf-8-sig').read()
_body=open('page.body.html',encoding='utf-8').read()
_js=open('page.js',encoding='utf-8-sig').read()
_inner_css=open('inner.css',encoding='utf-8-sig').read()
_inner_js=open('inner.js',encoding='utf-8-sig').read()

# ---------- внешние файлы стилей и скриптов ----------
# Раньше CSS/JS вшивались в каждую страницу (25–43 КБ на страницу). Теперь они
# лежат в assets/ отдельными файлами: браузер скачивает их один раз и кэширует
# при переходах между страницами. Метка в адресе (?v=...) — короткий хэш содержимого
# конкретного файла: меняется только при изменении самого CSS/JS. Поэтому правка
# текста в админке не меняет ссылки на стили во всех HTML, и на хостинг уходит
# только то, что реально поменялось.
import time,hashlib
def _ver(*parts):
    h=hashlib.sha256()
    for p in parts: h.update(p.encode('utf-8'))
    return h.hexdigest()[:10]
_test_css=open('test.css',encoding='utf-8').read()
_inner_css_full=(':root{padding-top:env(safe-area-inset-top,0px);padding-bottom:env(safe-area-inset-bottom,0px)}\n'
                 'img{max-width:100%}\n'+_css+_inner_css)
def _menu_js_part():
    # Внутренним страницам нужен тот же JS, что и главной: меню + попап контактов.
    start=_js.index('  var menu =')
    end=_js.find("// Бейджи-фильтры «AMD/INTEL»")
    if end<0: end=len(_js)
    return '(function () {\n'+_js[start:end]

# ---------- карточки «Популярных конфигураций» из content/cards.json ----------
_cards=load_content('cards.json',{}).get('cards') or []
# Ползунок «Скрыть карточку» (hide) в админке: такие карточки не выводятся
# на главной. Полный список _cards остаётся — из него берётся цена страниц сборок.
_cards_main=[c for c in _cards if not c.get('hide')]

# бейджи-фильтры по процессору (AMD/INTEL) над карточками на главной.
# ВНИМАНИЕ: пока выключены по решению владельца (17.11.2026) — «продолжу с ним работать».
# Чтобы вернуть фильтр, поставьте _FILTERS_ON=True и пересоберите сайт.
_FILTERS_ON=False

# ---------- карточки «Компьютеров в наличии» из content/stock.json ----------
# Ползунок «Скрыть блок» (hidden) в админке прячет весь блок на главной.
# Ползунок «Скрыть карточку» (hide) прячет отдельную карточку из любого списка.
_STK=load_content('stock.json',{})
_stk_cards=_STK.get('cards') or []
_stk_cards_main=[c for c in _stk_cards if not c.get('hide')]

# ---------- страницы сборок: по одной на каждый файл в content/builds/ ----------
# Данные (название, цена, фото, видео, комплектующие) правятся в админке /admin или прямо в JSON.
# Фото лежат в content/photos/ в исходном виде; нужные размеры AVIF/WebP сборщик нарезает сам в assets/.
import json,glob,html,hashlib
from html.parser import HTMLParser

# ---------- контроль дублей в «Базе железа» ----------
# Владелец может случайно добавить модель, которая уже есть (Sveltia при этом
# молча создаёт файл с «-1» в имени). Сайт это переживает (значения — обычные
# строки), но в админке модели будут повторяться — сообщаем в лог сборки.
_hw={}
for _hf in glob.glob(os.path.join(ROOT,'content','hardware','*.json')):
    try:
        _hd=json.load(open(_hf,encoding='utf-8'))
    except Exception:
        continue
    _hm=(_hd.get('model') or '').strip().lower()
    if _hm:
        _hw.setdefault(_hm,[]).append(os.path.basename(_hf))
_hw_dupes={m:files for m,files in _hw.items() if len(files)>1}
if _hw_dupes:
    print('ВНИМАНИЕ: в «Базе железа» дубли моделей — на сайте всё работает, но модели повторяются в админке:')
    for _hm,_hfiles in _hw_dupes.items():
        print('  «'+_hm.upper()+'»:', ', '.join(_hfiles))
    print('  Оставьте один файл, лишние удалите (в админке или на GitHub).')
from PIL import Image,ImageOps

# ---------- очередь кодирования фото ----------
# Кодирование AVIF медленное (~10-40 сек на крупный кадр). Все кадры нарезки
# ставятся в очередь, а кодируются пулом потоков в конце сборки — быстрее в ~4 раза.
import concurrent.futures as _fut
_enc_jobs=[]
def _enc(fn,*a):
    _enc_jobs.append((fn,a))
def _encode_width(path,base,w,ratio):
    """Кадр `w` по центру исходника: WebP 95 + AVIF 80."""
    im=ImageOps.exif_transpose(Image.open(path)).convert('RGB')
    t=ImageOps.fit(im,(w,round(w/ratio)),Image.LANCZOS)
    t.save(_asset_path(base,f'-{w}.webp'),quality=95,method=6)
    t.save(_asset_path(base,f'-{w}.avif'),quality=80)
def _encode_crop(crop,base,w,ratio):
    """Кадр `w` из уже вырезанной области (по точке фокуса)."""
    t=crop.resize((w,round(w/ratio)),Image.LANCZOS)
    t.save(_asset_path(base,f'-{w}.webp'),quality=95,method=6)
    t.save(_asset_path(base,f'-{w}.avif'),quality=80)
def _encode_jpg(path,base,w,ratio):
    """Кадр `w` по центру исходника в JPG — для ВК и площадок, не принимающих WebP."""
    im=ImageOps.exif_transpose(Image.open(path)).convert('RGB')
    t=ImageOps.fit(im,(w,round(w/ratio)),Image.LANCZOS)
    t.save(_asset_path(base,f'-{w}.jpg'),quality=88,optimize=True,progressive=True)
def _run_enc_queue():
    """Кодирует всё, что накопилось в очереди, пулом потоков."""
    if not _enc_jobs:
        return
    n=len(_enc_jobs)
    t0=time.time()
    with _fut.ThreadPoolExecutor(max_workers=min(8,n)) as pool:
        futures=[pool.submit(fn,*a) for fn,a in _enc_jobs]
        for f in futures: f.result()
    _enc_jobs.clear()
    print('нарезка фото:',n,'кадров за',round(time.time()-t0,1),'сек')

def esc(x): return html.escape(str(x or '').strip(),quote=True)
def typo(x):
    """Неразрывные пробелы после коротких предлогов и перед знаком рубля — чтобы строки не рвались некрасиво."""
    x=re.sub(r'(?<![\w-])(в|на|и|с|к|о|у|а|за|из|по|от|до|для|или|не|но|под|при)\s+',lambda m:m.group(1)+'&nbsp;',x,flags=re.I)
    x=re.sub(r'\s+(—|₽)',r'&nbsp;\1',x)
    return x
def txt(x): return typo(esc(x))
def money(n): return f'{int(n):,}'.replace(',','&nbsp;')+'&nbsp;₽'

# ---------- Верхнее уведомление (розовая плашка, управляется в админке) ----------
# content/notice.json: {enabled, text}. Плашка вставляется на все страницы через
# inject_code(), закрывается крестиком и запоминается в localStorage по хэшу текста —
# поэтому после правки текста в админке она покажется снова даже тем, кто её закрыл.
_N=load_content('notice.json',{})
_notice_text=str(_N.get('text') or '').strip()
_notice_css=''
_notice_html=''
if _N.get('enabled') and _notice_text:
    _notice_key=hashlib.sha256(_notice_text.encode('utf-8')).hexdigest()[:10]
    _notice_css='''<style>
/* Розовая плашка уведомления: поверх страницы, шапка и контент сдвигаются на её высоту */
html.has-notice{--notice-h:40px}
html.has-notice body{padding-top:var(--notice-h)}
html.has-notice .header{top:calc(max(var(--gutter),calc((100vw - var(--container))/2)) + var(--notice-h))}
@media (min-width:64rem){html.has-notice .header{top:calc(2% + var(--notice-h))}}
.notice{position:fixed;left:0;right:0;top:0;z-index:30;background:#ff3dae;color:#0a0a0c}
.notice__in{max-width:calc(var(--container) + var(--gutter) + var(--gutter-r));margin-inline:auto;
  padding:.625rem calc(var(--gutter-r) + 2.25rem) .625rem var(--gutter);
  font-size:1rem;line-height:1.35;font-weight:600;text-align:center}
.notice__text{white-space:pre-line}
.notice__close{position:absolute;top:50%;right:max(.75rem,var(--gutter-r));transform:translateY(-50%);
  width:2rem;height:2rem;padding:0;border:0;border-radius:50%;background:rgba(10,10,12,.12);
  color:#0a0a0c;cursor:pointer;display:grid;place-items:center;transition:background .2s}
.notice__close svg{width:1rem;height:1rem;fill:none;stroke:currentColor;stroke-width:2;stroke-linecap:round}
@media (hover:hover){.notice__close:hover{background:rgba(10,10,12,.24)}}
</style>'''
    _notice_html=('''<div class="notice" id="site-notice" role="region" aria-label="Уведомление">
  <div class="notice__in"><p class="notice__text">__TEXT__</p></div>
  <button class="notice__close" type="button" aria-label="Закрыть уведомление"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 6l12 12M18 6L6 18"/></svg></button>
</div>
<script>
(function(){
  var key='star-comp-notice-__KEY__', bar=document.getElementById('site-notice');
  if(!bar) return;
  var root=document.documentElement;
  try{ if(localStorage.getItem(key)){ bar.remove(); return; } }catch(e){}
  function size(){ root.style.setProperty('--notice-h',bar.offsetHeight+'px'); }
  root.classList.add('has-notice');
  size();
  window.addEventListener('resize',size);
  bar.addEventListener('click',function(e){
    if(!e.target.closest('.notice__close')) return;
    bar.remove();
    root.classList.remove('has-notice');
    root.style.removeProperty('--notice-h');
    try{ localStorage.setItem(key,'1'); }catch(e){}
  });
})();
</script>''').replace('__TEXT__',esc(_notice_text)).replace('__KEY__',_notice_key)

# бейджи-фильтры по процессору (AMD/INTEL) над карточками на главной:
# показываются, только если у сборок встречается больше одного бренда
_brands=[]
for _c in _cards:
    _sp=_c.get('specs')
    _cpu=(_sp.get('cpu') if isinstance(_sp,dict) else '') or ''
    _b=_cpu.split()[0].upper() if _cpu else ''
    if _b and _b not in _brands: _brands.append(_b)
_cpu_filters=('' if not _FILTERS_ON or len(_brands)<2 else
    '<div class="filters" id="cpu-filters" aria-label="Фильтр по процессору">'
    +''.join(f'<button class="filters__btn" type="button" data-cpu="{esc(b)}" aria-pressed="false">{esc(b)}</button>' for b in _brands)
    +'</div>')
def money_tr(n):
    """Цена в тысячах рублей, как на старом сайте: 348 т.р."""
    t=n/1000
    s=f'{t:.0f}' if abs(t-round(t))<0.05 else f'{t:.1f}'.replace('.',',')
    return s+'&nbsp;т.р.'

def asset_base(src):
    """Путь производного файла внутри assets/ (без расширения и суффикса размера), с подпапками как в CMS.
    content/photos/golden/1.webp -> golden/1, content/photos/cards/foo.webp -> cards/foo."""
    rel=src.lstrip('/').replace('\\','/')
    for p in ('content/photos/','content\\photos\\'):
        if rel.startswith(p): rel=rel[len(p):]
    return os.path.splitext(rel)[0]


def _asset_path(base, suffix):
    """Полный путь на диске для производного файла; создаёт подпапку при необходимости."""
    path=os.path.join(ROOT,'assets',base.replace('/',os.sep)+suffix)
    os.makedirs(os.path.dirname(path),exist_ok=True)
    return path

def derive(src,widths,ratio):
    """Нарезает фото под нужные ширины (обрезка по центру до ratio=ширина/высота). Возвращает (базовый путь в assets, [ширины])."""
    path=os.path.join(ROOT,src.lstrip('/'))
    base=asset_base(src)
    with Image.open(path) as im:
        W,H=ImageOps.exif_transpose(im).size
    W=min(W,int(H*ratio))  # ширина после обрезки
    ws=[w for w in widths if w<=W] or [widths[0]]
    todo=[w for w in ws if not all(os.path.exists(os.path.join(ROOT,'assets',base.replace('/',os.sep)+f'-{w}.{e}')) for e in ('avif','webp'))]
    for w in todo:
        _enc(_encode_width,path,base,w,ratio)
    return base,ws

def focal_derive(src,widths,ratio,focal,zoom=1,tag=''):
    """Обрезка фото вокруг фокусной точки. focal=(x,y) — проценты исходного фото (50/50 — центр).
    zoom — увеличение (1 — без увеличения, 2 — видна половина ширины, максимум 4); то же считает admin/custom-fields.js.
    Имя файла включает точку фокуса и увеличение: сменишь фокус в админке — сменится и файл, кэш не помешает.
    tag — суффикс имени: нужен, когда у одного фото несколько кадров с одной точкой,
    но разной пропорцией (десктоп 16/9 и телефон 3/4) — чтобы файлы не перезаписали друг друга.
    Кадры пересоздаются при каждой сборке, потому что результат зависит от данных."""
    path=os.path.join(ROOT,src.lstrip('/'))
    X=int(round(max(0,min(100,focal[0]))))
    Y=int(round(max(0,min(100,focal[1]))))
    try: Z=max(1.0,min(4.0,float(zoom or 1)))
    except (TypeError,ValueError): Z=1.0
    base=asset_base(src)+f'-f{X}x{Y}'+(f'z{round(Z*10)}' if Z>1 else '')+(f'-{tag}' if tag else '')
    with Image.open(path) as im:
        W,H=ImageOps.exif_transpose(im).size
    cw=round(min(W,int(H*ratio))/Z)  # ширина рамки кадрирования
    ch=round(cw/ratio)               # высота рамки кадрирования
    left=min(max(round(X/100*W-cw/2),0),W-cw)   # верхний левый угол кадра (внутри
    top=min(max(round(Y/100*H-ch/2),0),H-ch)
    ws=[w for w in widths if w<=cw] or [widths[0]]
    crop=ImageOps.exif_transpose(Image.open(path)).convert('RGB').crop((left,top,left+cw,top+ch))
    for w in ws:
        _enc(_encode_crop,crop,base,w,ratio)
    return base,ws

def card_image(c):
    """Картинка карточки: либо строка-путь (центральная обрезка), либо объект {path,x,y,zoom} (обрезка по фокусу с увеличением)."""
    img=c.get('image')
    if isinstance(img,dict):
        return focal_derive(img.get('path',''),[480,960],4/3,(img.get('x',50) or 50,img.get('y',50) or 50),img.get('zoom',1))
    return derive(img or '',[480,960],4/3)

def og_image(src):
    path=os.path.join(ROOT,src.lstrip('/'))
    base=asset_base(src)
    rel=f'assets/{base}-og.jpg'
    out=os.path.join(ROOT,rel.replace('/',os.sep))
    if not os.path.exists(out):
        os.makedirs(os.path.dirname(out),exist_ok=True)
        ImageOps.fit(ImageOps.exif_transpose(Image.open(path)).convert('RGB'),(1200,630),Image.LANCZOS).save(out,quality=82,optimize=True,progressive=True)
    return rel
def srcset(stem,ws,ext): return ', '.join(f'assets/{stem}-{w}.{ext} {w}w' for w in ws)

# ---------- текст с форматированием («Текст о сборке») ----------
# В админке это поле редактируется как HTML (admin/richtext.js). Сборщик
# пропускает его через белый список тегов и свойств, чтобы в страницу не попал
# чужой скрипт, а картинки из медиатеки автоматически нарезаются в assets/.
# Старые значения — обычный текст с переносами — рендерятся как раньше.
def inline_photo(src):
    """Готовит фото из content/photos для статьи. Возвращает (база в assets, ширины, ширина, высота) или None.
    В отличие от derive() не обрезает кадр: статья показывает фото целиком, как его загрузили."""
    src=str(src or '').strip()
    rel=src.lstrip('/').replace('\\','/')
    path=os.path.join(ROOT,rel.replace('/',os.sep))
    if not os.path.isfile(path): return None
    try:
        with Image.open(path) as im:
            W,H=ImageOps.exif_transpose(im).size
    except Exception:
        return None
    if not W or not H: return None
    # Имя по содержимому файла: безопасно для любых имён из медиатеки и меняется,
    # если владелец заменил фото. Папка article/ не пересекается с нарезкой галереи.
    h=hashlib.md5()
    with open(path,'rb') as fh:
        for chunk in iter(lambda: fh.read(1048576),b''): h.update(chunk)
    base='article/'+h.hexdigest()[:12]
    ratio=W/H
    ws=[w for w in (480,960,1600) if w<=W] or [W]
    todo=[w for w in ws if not all(os.path.exists(_asset_path(base,f'-{w}.{e}')) for e in ('avif','webp'))]
    for w in todo:
        _enc(_encode_width,path,base,w,ratio)
    big=ws[-1]
    return base,ws,big,max(1,round(big*H/W))

_RICH_TAGS={'p','br','strong','b','em','i','u','s','strike','del','code','pre',
            'h1','h2','h3','h4','h5','h6','ul','ol','li','blockquote','a','img',
            'figure','figcaption','table','thead','tbody','tfoot','tr','th','td',
            'hr','div','span','sub','sup','small'}
_RICH_VOID={'br','img','hr'}
# теги, которые выбрасываются вместе с содержимым
_RICH_DROP={'script','style','iframe','object','embed','form','input','button',
            'textarea','select','option','svg','math','link','meta','base','template','noscript'}
_RICH_ATTRS={'a':{'href','title'},'img':{'src','alt','title'},'*':{'style','title'},
             'th':{'colspan','rowspan'},'td':{'colspan','rowspan'}}
_RICH_STYLE={'font-size','color','background-color','text-align','font-weight',
             'font-style','text-decoration'}

def _rich_style(value):
    """Оставляет только безопасные свойства оформления (размер, цвет, выравнивание)."""
    out=[]
    for decl in str(value or '').split(';'):
        if ':' not in decl: continue
        prop,val=decl.split(':',1)
        prop=prop.strip().lower(); val=val.strip()
        if prop not in _RICH_STYLE or not val: continue
        if re.search(r'url\s*\(|expression|javascript\s*:|behavior\s*:|@import|[\\<>]',val,re.I): continue
        if prop=='font-size':
            if not re.fullmatch(r'[1-9]\d?(?:\.\d+)?(?:px|pt|em|rem|%)',val,re.I): continue
        elif prop in ('color','background-color'):
            if not re.fullmatch(r'#[0-9a-f]{3,8}|[a-z]{3,20}|rgba?\([\d\s.,%]+\)|hsla?\([\d\s.,%]+\)',val,re.I): continue
        elif prop=='text-align':
            val=val.lower()
            if val not in ('left','right','center','justify'): continue
        elif prop=='font-weight':
            if not re.fullmatch(r'normal|bold|bolder|lighter|[1-9]00',val,re.I): continue
        elif prop=='font-style':
            if val.lower() not in ('normal','italic','oblique'): continue
        elif prop=='text-decoration':
            if not re.fullmatch(r'none|(?:underline|line-through|overline)(?:\s+(?:underline|line-through|overline))*',val,re.I): continue
        out.append(f'{prop}:{val}')
    return ';'.join(out)

def _rich_url(url,kind):
    """Разрешает http(s), почту, телефон и относительные адреса; запрещает javascript: и data:."""
    u=str(url or '').strip()
    if not u: return ''
    m=re.match(r'^([^:/?#]+):',u)
    if m:
        # браузеры игнорируют пробелы и переводы строк внутри схемы (java\nscript:)
        scheme=re.sub(r'\s+','',m.group(1)).lower()
        if scheme in ('http','https'): return u
        if kind=='link' and scheme in ('mailto','tel'): return u
        return ''
    if kind=='img' and not u.lower().startswith(('content/photos/','assets/','/content/photos/','/assets/')):
        return ''
    return u

class _RichHTML(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts=[]; self.stack=[]; self.skip=0

    def _img(self,attrs):
        d={k.lower():(v or '') for k,v in attrs}
        src=_rich_url(d.get('src'),'img')
        if not src: return
        alt=html.escape(d.get('alt',''),quote=True)
        local=src.lstrip('/').replace('\\','/')
        if local.lower().startswith('content/photos/'):
            info=inline_photo(local)
            if not info:
                print('ВНИМАНИЕ: фото из текста о сборке не найдено:',local)
                return
            base,ws,w,h=info
            big=next((x for x in ws if x>=960),ws[-1])
            media='(min-width:64rem) 46rem, 100vw'
            self.parts.append(
                f'<picture><source type="image/avif" srcset="{srcset(base,ws,"avif")}" sizes="{media}">'
                f'<img src="assets/{base}-{big}.webp" srcset="{srcset(base,ws,"webp")}" sizes="{media}"'
                f' width="{w}" height="{h}" alt="{alt}" loading="lazy" decoding="async"></picture>')
        else:
            self.parts.append(f'<img src="{html.escape(src,quote=True)}" alt="{alt}" loading="lazy" decoding="async">')

    def _attrs(self,tag,attrs):
        allowed=_RICH_ATTRS.get(tag,set())|_RICH_ATTRS['*']
        out=[]; href=''
        for k,v in attrs:
            k=k.lower(); v=v or ''
            if k.startswith('on') or k not in allowed: continue
            if k=='style':
                s=_rich_style(v)
                if s: out.append(f' style="{html.escape(s,quote=True)}"')
            elif k=='alt':
                out.append(f' alt="{html.escape(v,quote=True)}"')
            elif k=='title':
                out.append(f' title="{html.escape(v,quote=True)}"')
            elif k in ('colspan','rowspan'):
                if re.fullmatch(r'[1-9]\d?',v): out.append(f' {k}="{v}"')
            elif k=='href':
                u=_rich_url(v,'link')
                if u:
                    href=u; out.append(f' href="{html.escape(u,quote=True)}"')
        if tag=='a' and href:
            if re.match(r'^https?:',href,re.I):
                out.append(' target="_blank" rel="noopener noreferrer"')
            else:
                out.append(' rel="noopener"')
        return ''.join(out)

    def handle_starttag(self,tag,attrs):
        tag=tag.lower()
        if tag in _RICH_DROP:
            self.skip+=1; return
        if self.skip or tag not in _RICH_TAGS: return
        if tag=='img':
            self._img(attrs); return
        if tag=='br':
            self.parts.append('<br>'); return
        if tag=='hr':
            self.parts.append('<hr>'); return
        self.parts.append(f'<{tag}{self._attrs(tag,attrs)}>')
        self.stack.append(tag)

    def handle_endtag(self,tag):
        tag=tag.lower()
        if tag in _RICH_DROP:
            if self.skip: self.skip-=1
            return
        if self.skip or tag in _RICH_VOID or tag not in _RICH_TAGS: return
        if tag in self.stack:
            while self.stack:
                t=self.stack.pop(); self.parts.append(f'</{t}>')
                if t==tag: break

    def handle_data(self,data):
        if not self.skip:
            self.parts.append(html.escape(data,quote=False))

    def finish(self):
        while self.stack:
            self.parts.append(f'</{self.stack.pop()}>')
        return ''.join(self.parts)

def _shift_headings(out):
    """Статья — самостоятельный раздел страницы, поэтому её верхние заголовки
    должны быть H2. Если владелец вставил текст из Word с H3 (или глубже),
    поднимаем все заголовки так, чтобы самый верхний стал H2 — вложенность
    между ними сохраняется. Если H2 уже есть или глубже — не трогаем."""
    levels=[int(x) for x in re.findall(r'<h([1-6])\b',out)]
    if not levels: return out
    mn=min(levels)
    if mn<=2: return out
    shift=mn-2
    return re.sub(r'<(/?)h([1-6])\b',lambda m:f'<{m.group(1)}h{int(m.group(2))-shift}',out)

def rich_text(x):
    """HTML из админки → безопасный HTML. Старый обычный текст — как раньше, абзацем."""
    raw=str(x or '')
    if not raw.strip(): return ''
    if not re.search(r'</?[a-zA-Z][^>]*>',raw):
        return '<p>'+txt(raw)+'</p>'
    try:
        p=_RichHTML(); p.feed(raw); p.close(); out=p.finish()
    except Exception as e:
        print('ВНИМАНИЕ: не удалось разобрать текст о сборке:',e)
        return '<p>'+txt(raw)+'</p>'
    # пустые абзацы от редактора не должны создавать пустой блок на странице
    plain=re.sub(r'<[^>]+>','',out).replace('&nbsp;',' ').replace('\u200b','').strip()
    if not plain and not re.search(r'<(?:img|hr|table)\b',out): return ''
    return _shift_headings(out)

def about_html(x):
    raw=str(x or '')
    is_rich=bool(re.search(r'</?[a-zA-Z][^>]*>',raw))
    body=rich_text(x)
    if not body: return ''
    rich=' seo-text--rich' if is_rich else ''
    return f'\n        <div class="seo-text{rich}">{body}</div>'

def faq_html(x):
    # «Ответы на вопросы» из админки: список {question, answer}.
    # Оформление как на главной — линии-разделители и кнопка «+»; раскрывает inner.js.
    items=[]
    for it in (x or []):
        if not isinstance(it,dict): continue
        if it.get('hide'): continue
        q=txt(it.get('question'))
        a=_faq_answer_html(it.get('answer'))
        if q and a: items.append((q,a))
    if not items: return ''
    rows='\n'.join(
        f'''    <div class="faq__item">
       <button class="faq__q" type="button" aria-expanded="false">{q}<span class="faq__plus" aria-hidden="true"></span></button>
       <div class="faq__a">{a}</div>
     </div>'''
        for q,a in items)
    return f'''  <section class="section section--faq wrap" aria-labelledby="faq-title">
     <h2 class="section__title" id="faq-title">Ответы на вопросы</h2>
     <div class="faq">
       <div class="faq__list">
{rows}
       </div>
     </div>
   </section>'''

# ---------- контакты, соцсети и преимущества: из content/settings.json и perks.json ----------
_soc=(S.get('socials') or {})
_social_defs=[('max',max_svg,'Написать в MAX'),('telegram',tg_svg,'Написать в Telegram'),('vk',vk_svg,'Группа ВКонтакте')]
socials='\n'.join(f'<a class="social" href="{esc(_soc.get(k,""))}" target="_blank" rel="noopener" aria-label="{label}">{ic}</a>'
                  for k,ic,label in _social_defs if _soc.get(k))

# ---------- футер: блок «Отзывы» ----------
# Рейтинг организации в Яндексе (виден в блоке отзывов; та же оценка уходит в разметку магазина)
_YA_SCORE='5.0'    # оценка по 5-балльной шкале
_YA_REVIEWS=120    # число отзывов (в блоке показывается как «120+»)
_reviews=[
 ('Женя Мележик','24.06.2026','Заказывали два компа с одинаковой сборкой ко дням рождения. Всё супер – сделали и красиво, и быстро, и качественно и очень выгодно по цене. Всем большое спасибо за вашу проделанную работу и, безусловно, доставку и подключение💥💥💥','ava-1.webp'),
 ('Виктория Трофимова','14.06.2026','Сегодня приобрела компьютер сыну, и хочу поделиться своим восторгом от покупки и процесса доставки! Во-первых, сам компьютер превзошел все мои ожидания. Он работает быстро и без сбоев, все программы открываются...','ava-4.webp'),
 ('Евгений А.','10.02.2026','Заказал компьютер, всё сделали быстро и качественно! Собрали отличную конфигурацию! Привезли как мне было удобно, подключили, объяснили! Ребята молодцы. Доставлял и подключал Игорь, ему отдельный респект! Советую всем! Цены ниже чем в DNS и у других...','ava-5.webp'),
 ('Александр Михайлов','15.02.2026','Спасибо большое команде star-comp. Ребята делают на уровне и качественно Специалисты отзывчевы и оперативны Только заказал и вечром уже стоял в работе Все супер! Еще раз спасибо огромное я доволен работе star-corm 🤝🤝🤝🤝','ava-3.webp'),
 ('Эдуард Дроздов','31.01.2026','Заказал игровой компьютер с монитором для внуков, оптимально скомплектовали, разъяснили. Доставили по адресу в удобное для меня время, настроили. Компетентно, в разумной достаточности по характеристикам и цене. Итог, выше ожиданий.','ava-2.webp'),
]
_quote='<svg class="tf-quote" viewBox="0 0 28 16" aria-hidden="true"><path d="M0 16V9.6C0 4.3 3.2 1 8.9 0l1.2 2.6C6.9 3.7 5.3 5.5 5 8h4.4v8H0Zm18.6 0V9.6c0-5.3 3.2-8.6 8.9-9.6l1.2 2.6c-3.2 1.1-4.8 2.9-5.1 5.4H28v8h-9.4Z" fill="#00d9ff"/></svg>'
_reviews_cards=''
for _n,_r in enumerate(_reviews):
    _name,_date,_text,_ava=_r
    _reviews_cards+=f"""        <article class="tf-review2">
          <p class="tf-review2__text">{esc(_text)}</p>
          <div class="tf-review2__meta">
            <img class="tf-avatar" src="assets/footer/{_ava}" alt="Аватар: {esc(_name)}" loading="lazy" decoding="async">
            <div class="tf-review2__who"><b>{esc(_name)}</b><span>{esc(_date)}</span></div>
            {_quote}
          </div>
        </article>"""
REVIEWS_HTML=f'''  <section class="tf-section tf-reviews" id="otzivy" aria-label="Отзывы">
    <h2 class="tf-title">Доверие, <span class="txt-grad">подтверждённое отзывами</span></h2>
    <p class="tf-lead">Каждый компьютер собирается с вниманием к деталям, а лучшая оценка нашей работы — рекомендации и отзывы клиентов.</p>
    <div class="tf-reviews__grid">
{_reviews_cards}
        <div class="tf-ya-cell">
          <div class="tf-ya-card">
            <div class="tf-ya-top">
              <span class="tf-ya-ya">Я</span>
              <svg class="tf-ya-star" viewBox="0 0 35 35" aria-hidden="true"><path d="M17.5 1l4.4 11.4 12.6.5-10 8 3.4 12.1-10.4-6.6L7.1 33l3.4-12.1-10-8 12.6-.5z" fill="#ffc61b"/></svg>
              <b class="tf-ya-score">{_YA_SCORE}</b><span class="tf-ya-of">/5</span>
            </div>
            <div class="tf-ya-strip">Рейтинг организации в Яндексе</div>
          </div>
          <a class="tf-ya-btn" href="https://yandex.ru/maps/org/star_comp/101485963947/reviews/" target="_blank" rel="noopener">Смотреть на Яндекс</a>
          <span class="tf-ya-badge status-pill status-pill--stock">{_YA_REVIEWS}+ отзывов</span>
        </div>
    </div>
  </section>'''

# ---------- блок FAQ: стоит в футере сразу перед контактами ----------
# Раньше жил в page.body.html между «Наличием» и «7 причинами». Теперь это отдельный
# фрагмент, который вставляется в FOOTER после отзывов. На страницах сборок
# (inner-страницы) блок не показываем — там свой набор секций.
# Заголовок, текст кнопки и все вопросы берутся из content/faq.json (правятся в админке).
_faq_items=F.get('items') or []
_faq_title=txt(F.get('title') or 'Остались вопросы?')
_faq_accent=txt(F.get('title_accent') or '')
_faq_heading=(' '.join(x for x in [_faq_title,_faq_accent] if x))
_faq_lead=txt(F.get('lead') or 'Ответим на то, что чаще всего спрашивают перед заказом. Если вашего вопроса здесь нет — напишите нам.')
_faq_btn=txt(F.get('button') or 'Написать нам')
_faq_schedule='{{SCHEDULE}}'   # подставится из «Настроек сайта» ниже, в fill_text()

def _faq_answer_html(s):
    """Один абзац, а если в ответе есть пустая строка — несколько."""
    parts=[p.strip() for p in re.split(r'\n\s*\n', str(s or '')) if p.strip()]
    if not parts: parts=[str(s or '')]
    return ''.join('<p>'+txt(p)+'</p>' for p in parts)

_faq_rows=[]
for _it in _faq_items:
    if not isinstance(_it,dict): continue
    if _it.get('hide'): continue
    _q=txt(_it.get('question') or '')
    if not _q: continue
    _a=_faq_answer_html(_it.get('answer') or '')
    _i=len(_faq_rows)+1
    _faq_rows.append(f'''        <div class="faq__item">
          <button class="faq__q" type="button" aria-expanded="false" aria-controls="faq-a{_i}">{_q}<span class="faq__plus" aria-hidden="true"></span></button>
          <div class="faq__a" id="faq-a{_i}">{_a}</div>
        </div>''')

# Если вопросы все удалили — блока на сайте не будет
FAQ_SECTION='' if not _faq_rows else f'''    <section class="tf-section faq" id="faq" aria-labelledby="faq-title">
      <div class="faq__side">
        <h2 class="section__title" id="faq-title">{_faq_heading}</h2>
        <p class="faq__lead">{_faq_lead}</p>
      </div>
      <div class="faq__list">
{chr(10).join(_faq_rows)}
      </div>
    </section>
'''

# ---------- страница «Ответы на вопросы» ----------
# Отдельная страница собирается из вопросов, у которых в админке включён ползунок
# «Отображать на странице FAQ»: сначала общий FAQ (content/faq.json), затем вопросы
# из блоков «Ответы на вопросы» страниц сборок. Скрытые вопросы не попадают никуда.
def _faq_page_items():
    seen=set()
    out=[]
    def add(items):
        for it in (items or []):
            if not isinstance(it,dict): continue
            if it.get('hide') or not it.get('faq_page'): continue
            raw=str(it.get('question') or '').strip()
            key=re.sub(r'\s+',' ',raw).lower()
            if not raw or key in seen: continue
            a=_faq_answer_html(it.get('answer') or '')
            if not a: continue
            seen.add(key)
            out.append((txt(raw),a,re.sub(r'\s+',' ',str(it.get('answer') or '')).strip()))
    add(_faq_items)
    for _f in sorted(glob.glob(os.path.join(ROOT,'content','builds','*.json'))):
        try:
            _d=json.load(open(_f,encoding='utf-8'))
        except (OSError,ValueError):
            continue
        add(_d.get('faq'))
    return out

def faq_page_html(items):
    """Содержимое страницы: заголовок, вводный текст и раскрывающиеся вопросы."""
    if items:
        rows='\n'.join(
            f'''        <div class="faq__item">
          <button class="faq__q" type="button" aria-expanded="false" aria-controls="faq-page-a{i}">{q}<span class="faq__plus" aria-hidden="true"></span></button>
          <div class="faq__a" id="faq-page-a{i}">{a}</div>
        </div>'''
            for i,(q,a,_) in enumerate(items,1))
        body=f'''      <div class="faq">
        <div class="faq__list">
{rows}
        </div>
      </div>'''
    else:
        body='''      <p class="section__lead">Пока здесь нет вопросов. Они появятся, когда в админке у нужного вопроса включите «Отображать на странице FAQ».</p>'''
    return f'''    <section class="section wrap faq-page" aria-labelledby="faq-page-title">
      <h1 class="section__title" id="faq-page-title">Ответы на вопросы</h1>
      <p class="section__lead">Собрали то, что чаще всего спрашивают перед заказом: сроки сборки, гарантия, доставка, оплата и настройка. Если вашего вопроса нет — напишите нам, ответим лично.</p>
{body}
    </section>'''


# ---------- футер: блок «Контакты» из content/contacts.json ----------
C=load_content('contacts.json',{})
_tf_ph=[(p.get('image') if isinstance(p,dict) else p) for p in (C.get('photos') or [])]
# путь делаем относительным: сайт может жить в подпапке (GitHub Pages), абсолютный /content/... отвалится
_tf_ph=[str(p).strip().lstrip('/') for p in _tf_ph if p and str(p).strip()]
_tf_cells=''
for _n in range(3):
    if _n<len(_tf_ph):
        # фото нарезается как все: маленькая ячейка не должна тянуть 300КБ оригинал
        _stem,_ws=derive(_tf_ph[_n],[240,480],9/16)
        _src=f'assets/{_stem}-{_ws[-1]}.webp'
        _tf_cells+=f'\n            <img src="{esc(_src)}" alt="Фото мастерской STAR-COMP" loading="lazy" decoding="async">'
    else:
        _tf_cells+='\n            <div class="tf-ph" aria-hidden="true"></div>'
_tf_embed=(C.get('map_embed') or '').strip()
_tf_map=f'<iframe src="{esc(_tf_embed)}" title="Карта: как нас найти" loading="lazy"></iframe>' if _tf_embed else '<div class="tf-map-ph" aria-hidden="true"></div>'
_tf_social=''
for _k,_f,_l in [('telegram','tg-white.svg','Написать в Telegram'),('vk','vk-white.svg','Группа ВКонтакте'),('max','max-white.svg','Написать в MAX')]:
    _href=_soc.get(_k)
    if _href:
        _tf_social+=f'<a href="{esc(_href)}" target="_blank" rel="noopener" aria-label="{_l}"><img src="assets/footer/{_f}" alt="" loading="lazy" decoding="async"></a>'
# белые монохромные иконки (как в футере) — для меню
_social_white_defs=[('max','max-white.svg','Написать в MAX'),('telegram','tg-white.svg','Написать в Telegram'),('vk','vk-white.svg','Группа ВКонтакте')]
socials_white='\n'.join(f'<a class="social" href="{esc(_soc.get(k,""))}" target="_blank" rel="noopener" aria-label="{label}"><img src="assets/footer/{f}" alt="" loading="lazy" decoding="async"></a>'
                        for k,f,label in _social_white_defs if _soc.get(k))
_tf_title=txt(C.get('title') or 'Личная консультация там')
_tf_accent=txt(C.get('title_accent') or 'где удобно вам')
_tf_title_full=(_tf_title+' <span class="txt-grad">'+_tf_accent+'</span>') if _tf_accent else _tf_title
_tf_lead=txt(C.get('lead') or 'Проконсультируем по телефону, в мессенджере или при встрече в мастерской.')
FOOTER=f'''<footer class="tfooter">
  <div class="wrap">
    {REVIEWS_HTML}
    {FAQ_SECTION}    <section class="tf-section tf-contacts" id="contakty" aria-label="Контакты">
      <h2 class="tf-title">{_tf_title_full}</h2>
      <p class="tf-lead">{_tf_lead}</p>
      <div class="tf-contacts__grid">
        <div class="tf-photos">
          <p class="tf-label">Фото нашей мастерской:</p>
          <div class="tf-shop__grid">{_tf_cells}
          </div>
        </div>
        <div class="tf-map">{_tf_map}</div>
        <div class="tf-details">
          <p class="tf-label">Адрес:</p>
          <p class="tf-value">{txt(S.get('address_full') or 'г. Санкт-Петербург, Заневский пр. 65 к5, 2 этаж.')}</p>
          <p class="tf-label">Телефон:</p>
          <p class="tf-value"><a href="tel:{esc(S.get('phone_tel') or '+79939845505')}">{txt(S.get('phone_display') or '8 (993) 984-55-05')}</a></p>
          <p class="tf-label">График работы:</p>
          <p class="tf-value">{txt(S.get('schedule') or 'Ежедневно: 11:00–19:00')}</p>
          <p class="tf-label">Почта:</p>
          <p class="tf-value"><a href="mailto:{esc(S.get('email') or 'info@star-comp.ru')}">{esc(S.get('email') or 'info@star-comp.ru')}</a></p>
          <p class="tf-label">Социальные сети:</p>
          <div class="tf-socials">{_tf_social}</div>
        </div>
      </div>
      <div class="tf-bottom">
        <p>2009–2026 © STARCOMP. Все права защищены. Политика обработки данных.</p>
        <p>ИНН: 784200735088 ОГРН: 322784700364590.<br>Вся информация, размещённая на сайте, носит ознакомительный характер.</p>
      </div>
    </section>
  </div>
</footer>'''
FOOTER+='''
<script>
(function () {
  // фото мастерской: клик открывает просмотр на весь экран
  var t = document.querySelector('.tfooter');
  if (!t) return;
  t.addEventListener('click', function (e) {
    var img = e.target.closest('.tf-shop__grid img');
    if (!img) return;
    var box = document.createElement('dialog');
    box.className = 'tf-view';
    var big = document.createElement('img');
    big.src = img.currentSrc || img.src;
    big.alt = img.alt || '';
    var close = document.createElement('button');
    close.className = 'tf-view__close';
    close.type = 'button';
    close.setAttribute('aria-label', 'Закрыть');
    close.textContent = '×';
    box.append(big, close);
    document.body.appendChild(box);
    box.addEventListener('click', function () { box.close(); });
    box.addEventListener('close', function () { box.remove(); });
    box.showModal();
  });
})();
</script>'''

_perk_icons={
 'no-extra':'<svg viewBox="0 0 24 24" aria-hidden="true"><rect x="5" y="5" width="14" height="14" rx="2"/><path d="M9 2v3M15 2v3M9 19v3M15 19v3M2 9h3M2 15h3M19 9h3M19 15h3"/><path d="M9 14l3-3 3 3"/></svg>',
 'warranty':'<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 3l7 3v5.5c0 4.4-2.9 8-7 9.5-4.1-1.5-7-5.1-7-9.5V6l7-3z"/><path d="M8.8 12.2l2.2 2.2 4.2-4.4"/></svg>',
 'price':'<svg viewBox="0 0 24 24" aria-hidden="true"><rect x="4" y="3" width="16" height="18" rx="2.5"/><path d="M8 8h8M8 12h4M13 16.5l1.8 1.8 3.2-3.6"/></svg>',
}
perks_list='\n'.join(f'''      <li class="perk">
        <h2>{_perk_icons.get(p.get('icon'),_perk_icons['no-extra'])}{txt(p.get('title'))}</h2>
        <p>{txt(p.get('text'))}</p>
      </li>''' for p in P)

_st=S.get('stats') or {}
stats_list='\n'.join(f'        <li><b>{esc(_st.get(k,""))}</b><span>{lbl}</span></li>'
                     for k,lbl in (('rating','Рейтинг'),('reviews','Отзывов'),('experience','Лет опыта')) if _st.get(k))
maps_note=''
if _st.get('maps_url'):
    maps_note=f'{txt(_st.get("maps_note") or "*оценка организации на")} <a href="{esc(_st["maps_url"])}" target="_blank" rel="noopener">Яндекс картах</a>'

def hero_picture():
    """Фото первого экрана: если в настройках задан hero_image — нарезаем его; иначе готовые размеры из assets."""
    sizes='(min-width: 532px) 500px, calc(100vw - 32px)'
    srcimg=(H.get('hero_image') or '').strip()
    alt=esc(H.get('hero_alt') or 'Игровой компьютер STAR-COMP')
    if srcimg:
        stem,ws=derive(srcimg,[600,800,1000],0.8)
        av=', '.join(f'assets/{stem}-{w}.avif {w}w' for w in ws)
        wp=', '.join(f'assets/{stem}-{w}.webp {w}w' for w in ws)
        w0=ws[0]
        return (f'<source type="image/avif" srcset="{av}" sizes="{sizes}">'
                f'<source type="image/webp" srcset="{wp}" sizes="{sizes}">'
                f'<img src="assets/{stem}-{w0}.webp" width="{w0}" height="{round(w0*1.25)}" alt="{alt}" fetchpriority="high" decoding="async">')
    return (f'<source type="image/avif" srcset="assets/hero-600.avif 600w, assets/hero-800.avif 800w, assets/hero-1000.avif 1000w" sizes="{sizes}">'
            f'<source type="image/webp" srcset="assets/hero-600.webp 600w, assets/hero-800.webp 800w, assets/hero-1000.webp 1000w" sizes="{sizes}">'
            f'<img src="assets/hero-600.webp" width="600" height="750" alt="{alt}" fetchpriority="high" decoding="async">')

# Первый экран: если в content/hero.json задан ролик Kinescope — видео вместо фото.
# Десктоп — горизонтальная версия с автоплеем без звука после загрузки страницы,
# телефон — вертикальная, запуск по тапу. Обложка — свой файл из админки или
# уменьшенный первый кадр с Kinescope. Элементы управления плеера скрыты.
_HERO=load_content('hero.json',{})
def _vcode(x):
    x=str(x or '').strip()
    return x.split('/')[-1].split('?')[0] if x else ''
_HERO_V=_HERO.get('video') or {}
_HERO_HAS_VIDEO=bool(_vcode(_HERO_V.get('vertical')) or _vcode(_HERO_V.get('horizontal')))
def hero_media():
    v=_HERO_V
    h_id=_vcode(v.get('horizontal')); v_id=_vcode(v.get('vertical'))
    if not (h_id or v_id):
        return f'<picture>{hero_picture()}</picture>'
    alt=esc(_HERO.get('cover_alt') or 'Как мы собираем компьютеры STAR-COMP')
    pid=(v_id or h_id)
    sizes='(min-width: 532px) 500px, calc(100vw - 32px)'
    cover_raw=_HERO.get('cover')
    cover=cover_raw.get('path','') if isinstance(cover_raw,dict) else str(cover_raw or '').strip()
    if cover and os.path.exists(os.path.join(ROOT,cover.lstrip('/'))):
        # Обложка 9/16 вокруг точки фокуса из админки («Главный блок» → «Своя обложка»).
        # Старые записи без объекта {x,y,zoom} режутся по центру.
        f=(cover_raw.get('x',50) or 50,cover_raw.get('y',50) or 50) if isinstance(cover_raw,dict) else (50,50)
        z=cover_raw.get('zoom',1) if isinstance(cover_raw,dict) else 1
        stem,ws=focal_derive(cover,[600,800,1000],9/16,f,z)
        av=', '.join(f'assets/{stem}-{w}.avif {w}w' for w in ws)
        wp=', '.join(f'assets/{stem}-{w}.webp {w}w' for w in ws)
        # Если в админке задана отдельная точка телефона — свой кадр 9/16 для мобильного экрана
        msrc=''
        if isinstance(cover_raw,dict) and cover_raw.get('mx') is not None and cover_raw.get('my') is not None:
            mstem,mws=focal_derive(cover,[600,800,1000],9/16,(cover_raw.get('mx',50) or 50,cover_raw.get('my',50) or 50),z,tag='m')
            mav=', '.join(f'assets/{mstem}-{w}.avif {w}w' for w in mws)
            mwp=', '.join(f'assets/{mstem}-{w}.webp {w}w' for w in mws)
            msrc=(f'<source media="(max-width:63.99rem)" type="image/avif" srcset="{mav}" sizes="{sizes}">'
                  f'<source media="(max-width:63.99rem)" type="image/webp" srcset="{mwp}" sizes="{sizes}">')
        poster=(msrc
                + f'<source type="image/avif" srcset="{av}" sizes="{sizes}">'
                + f'<source type="image/webp" srcset="{wp}" sizes="{sizes}">'
                + f'<img src="assets/{stem}-{ws[0]}.webp" width="{ws[0]}" height="{round(ws[0]*16/9)}" alt="{alt}" decoding="async">')
    else:
        local=f'assets/video-poster/{pid}.webp'
        if os.path.exists(os.path.join(ROOT,local)):
            poster=f'<img src="{local}" alt="{alt}" decoding="async">'
        else:
            poster=f'<img src="https://kinescope.io/{esc(pid)}/poster.jpg" alt="{alt}" decoding="async" onerror="this.style.display=\'none\'">'
    return (f'<div class="video" id="video" data-v="{esc(v_id or h_id)}" data-title="{alt}">'
            f'<button class="video__play" type="button">'
            f'<picture>{poster}</picture>'
            f'<span class="video__icon" aria-hidden="true"><svg viewBox="0 0 24 24"><path d="M8 5.5v13l11-6.500z"/></svg></span>'
            f'</button></div>')

def _title_html():
    """Заголовок главной: приоритет у «Главного блока» (content/hero.json),
    при отсутствии полей — из home.json. Акцентная часть — градиентом сайта."""
    before=txt(_HERO.get('title') or H.get('title_before'))
    accent=txt(_HERO.get('title_accent') or H.get('title_accent'))
    after=txt(_HERO.get('title_after') or H.get('title_after'))
    parts=[before, f'<span class="txt-grad">{accent}</span>' if accent else '', after]
    h1=' '.join(p for p in parts if p)
    return re.sub(r'&nbsp; ',r'&nbsp;',h1)

def _more_hidden():
    """Флаг «спрятать кнопки "Показать ещё"/"Скрыть"»: когда прятать нечего."""
    return ' hidden' if not (len(_cards_main) > 8 or any(c.get('extra') for c in _cards_main)) else ''

def _cards_title_html():
    """Заголовок блока конфигураций: cards_title — градиентная часть,
    cards_title_accent (если задана) — продолжение обычным цветом."""
    title=txt(H.get('cards_title') or 'Последние проекты нашей мастерской')
    accent=txt(H.get('cards_title_accent'))
    t=('<span class="txt-grad">'+title+'</span>'+(' '+accent if accent else '')) if accent else title
    return re.sub(r'&nbsp; ',r'&nbsp;',t)

def _stock_title_html():
    """Заголовок «В наличии»: акцентная часть (title_accent) — градиентом сайта."""
    title=txt(_STK.get('title') or 'Компьютеры в наличии')
    accent=txt(_STK.get('title_accent'))
    t=(title+' <span class="txt-grad">'+accent+'</span>') if accent else title
    return re.sub(r'&nbsp; ',r'&nbsp;',t)

# ---------- боковое меню из content/menu.json ----------
_menu_links=load_content('menu.json',{}).get('links') or []
def menu_links_html(inner=False):
    """Пункты бокового меню. inner=True — для страниц сборок: якоря ведут на главную."""
    base='index.html' if inner else ''
    out=[]
    for l in _menu_links:
        label=(l.get('label') or '').strip()
        url=(l.get('url') or '').strip()
        if not label or not url: continue
        href=base+url if url.startswith('#') else url
        # На главной «Главная» = плавная прокрутка наверх (scroll-behavior:smooth),
        # а не перезагрузка страницы по index.html.
        if not inner and href=='index.html':
            href='#top'
        out.append(f'    <a href="{esc(href)}">{txt(label)}</a>')
    return '\n'.join(out)

# Подстановки для шапки, меню и главной страницы
FILLS={
 '{{PHONE_TEL}}':esc(S.get('phone_tel') or '+79939845505'),
 '{{PHONE_DISPLAY}}':txt(S.get('phone_display') or '8 (993) 984-55-05'),
 '{{PHONE_NOTE}}':txt(S.get('phone_note') or 'Без выходных, 11:00 до 19:00'),
 '{{MENU_NOTE}}':txt(S.get('menu_note') or 'Пн-Вс, 11:00 до 19:00'),
 '{{EMAIL}}':esc(S.get('email') or 'info@star-comp.ru'),
 '{{ADDRESS}}':txt(S.get('address') or 'Заневский 65к5, ст. м. Ладожская'),
 '{{SCHEDULE}}':txt(S.get('schedule') or 'Ежедневно, 11:00–19:00'),
 '{{STATS_LIST}}':stats_list,
 '{{MAPS_NOTE}}':maps_note,
 '{{PERKS_LIST}}':perks_list,
 '{{BADGE}}':txt(H.get('badge') or 'Профессиональная сборка'),
 '{{TITLE_HTML}}':_title_html(),
 '{{HERO_LEAD}}':txt(H.get('lead') or ''),
 '{{HERO_BUTTON}}':txt(H.get('button') or 'Подобрать компьютер'),
 '{{HERO_CAPTION}}':txt(H.get('hero_caption') or ''),
 '{{HERO_MEDIA_CLASS}}':' hero__media--video' if _HERO_HAS_VIDEO else '',
 '{{HERO_MEDIA}}':hero_media(),
 '{{CARDS_LEAD}}':txt(H.get('cards_lead') or ''),
 '{{CARDS_TITLE}}':_cards_title_html(),
 '{{LOGO_ICON}}':logo_icon,
 '{{LOGO_WORD}}':logo_word,
 '{{MENU_LOGO_HREF}}':'#top',
 '{{SOCIALS}}':socials,
 '{{SOCIALS_MENU}}':socials.replace('mx-','mxm-'),
 '{{SOCIALS_WHITE}}':socials_white,
 '{{JIVO_HREF}}':_JIVO_HREF,
 '{{ADDRESS_FULL}}':txt(S.get('address_full') or 'г. Санкт-Петербург, Заневский пр. 65 к5, 2 этаж.'),
 '{{MAPS_URL}}':esc(C.get('maps_url') or 'https://yandex.ru/maps/-/CXbR7LiO'),
}
def fill_text(x):
    for k,v in FILLS.items(): x=x.replace(k,v)
    return x

# Общий футер: на главной и её SEO-клоне показываем FAQ перед контактами,
# на страницах сборок оставляем только отзывы и контакты.
FOOTER_MAIN=fill_text(FOOTER)
FOOTER_INNER=FOOTER.replace(FAQ_SECTION,'')
# Для страницы «Ответы на вопросы»: внизу только блок контактов —
# без отзывов и без общего FAQ (вопросы уже есть в самой странице).
FOOTER_FAQ=fill_text(FOOTER.replace(REVIEWS_HTML,'').replace(FAQ_SECTION,''))

SIZES='(min-width: 1024px) max(66.6667vw, calc(100svh * 1.3334)), max(100vw, calc(70svh * 1.3334))'
CARD_SIZES='(min-width: 1920px) 24vw, (min-width: 1240px) 380px, (min-width: 1024px) 31vw, (min-width: 608px) 576px, calc(100vw - 32px)'
ARROW_L='<svg viewBox="0 0 16 16" aria-hidden="true"><path d="M10 3 5 8l5 5"/></svg>'
ARROW_R='<svg viewBox="0 0 16 16" aria-hidden="true"><path d="m6 3 5 5-5 5"/></svg>'

def card_cpu(c):
    """Бренд процессора карточки (AMD/INTEL) — для бейджей-фильтров и атрибута data-cpu."""
    sp=c.get('specs')
    cpu=(sp.get('cpu') if isinstance(sp,dict) else '') or ''
    return cpu.split()[0].upper() if cpu else ''

_GPU_VENDORS=r'(?:PALIT|MSI|GIGABYTE|ASUS|GAINWARD|INNO3D|ZOTAC|SAPPHIRE|POWERCOLOR|XFX|GALAX|EVGA|PNY|ASROCK|COLORFUL|DEEPCOOL)'
def _pill(v):
    """Короткое название для пилюли: без бренда (AMD/INTEL/NVIDIA), объёма памяти
    («NVIDIA RTX 3060 12GB» → «RTX 3060») и производителя видеокарты."""
    full=str(v or '').strip()
    t=full.upper()
    t=re.sub(r'^(?:AMD|INTEL|NVIDIA)\s+','',t)
    t=re.sub(r'^CORE\s+','',t)   # INTEL CORE I7-13700KF → I7-13700KF, чтобы пилюля была короче
    t=re.sub(r'\bRADEON\s+','',t)  # AMD RADEON RX 9060 → RX 9060
    t=t.replace('RYZEN','AMD')     # RYZEN 5 5500 → AMD 5 5500 — пилюли короче, влезают в ряд
    t=re.sub(r'\b\d+\s*GB\b','',t)
    m=re.search(_GPU_VENDORS,t)
    if m: t=t[:m.start()]
    t=re.sub(r'\s+',' ',t).strip(' .,-')
    return esc(t or full.upper())

def _card_crops(c,ratio=3/4):
    """Кадры фото карточки: основной (десктоп) и, если в админке задана отдельная
    точка центрирования для телефона (mx,my), отдельный мобильный кадр.
    Возвращает (stem, ws, mstem, mws); если мобильная точка не задана — кадры совпадают."""
    img=c.get('image')
    if isinstance(img,dict):
        f=(img.get('x',50) or 50, img.get('y',50) or 50)
        z=img.get('zoom',1)
        stem,ws=focal_derive(img.get('path',''),[480,960],ratio,f,z)
        mstem,mws=stem,ws
        try:
            mx=img.get('mx'); my=img.get('my')
            if mx is not None and my is not None and (abs(float(mx)-float(f[0]))>0.5 or abs(float(my)-float(f[1]))>0.5):
                mstem,mws=focal_derive(img.get('path',''),[480,960],ratio,(mx,my),z)
        except (TypeError,ValueError):
            pass
        return stem,ws,mstem,mws
    stem,ws=derive(img or '',[480,960],ratio)
    return stem,ws,stem,ws

def _card_picture(stem,ws,mstem,mws,alt,w0,h0):
    """<picture> карточки: при отдельной мобильной точке — свои avif/webp-кадры
    для экранов уже 64rem, остальным — общий кадр."""
    mobile=''
    if mstem!=stem:
        mobile=(f'            <source media="(max-width:63.99rem)" type="image/avif" srcset="{srcset(mstem,mws,"avif")}" sizes="{CARD_SIZES}">\n'
                f'            <source media="(max-width:63.99rem)" type="image/webp" srcset="{srcset(mstem,mws,"webp")}" sizes="{CARD_SIZES}">\n')
    return f'''          <picture>
{mobile}            <source type="image/avif" srcset="{srcset(stem,ws,'avif')}" sizes="{CARD_SIZES}">
            <img src="assets/{stem}-{w0}.webp" srcset="{srcset(stem,ws,'webp')}" sizes="{CARD_SIZES}" width="{w0}" height="{h0}" alt="{alt}" loading="lazy" decoding="async">
          </picture>'''

def card_html(c,hidden=False,compact=False):
    """Одна карточка конфигурации.
    compact=False — блок «Компьютеры в наличии»: цена + характеристики.
    compact=True — остальные блоки («Последние проекты», «Другие конфигурации»):
    только вертикальное фото и пилюли, без названия, цены и кнопки."""
    name=esc(c['name'])
    alt=txt(c.get('alt') or c['name'])
    href=esc(c.get('page') or '') or '#podbor'
    hidden_cls=' card--extra' if hidden else ''   # метка для «Показать ещё» и фильтра
    hidden_attr=' hidden' if hidden else ''
    _cpu=f' data-cpu="{esc(card_cpu(c))}"' if card_cpu(c) else ''
    if compact:
        # Информационная карточка: только вертикальное фото + пилюли, без названия и кнопки.
        # Вертикальный кадр 3/4 — фото крупнее, формат под телефоны.
        stem,ws,mstem,mws=_card_crops(c)
        w0=ws[0]; h0=round(w0*4/3)
        sp=c.get('specs') if isinstance(c.get('specs'),dict) else {}
        pills='\n'.join(f'            <li>{_pill(sp.get(k))}</li>'
                        for k in ('cpu','gpu') if str(sp.get(k) or '').strip())
        return f'''      <li class="card card--show{hidden_cls}"{hidden_attr}{_cpu}>
        <div class="card__media">
{_card_picture(stem,ws,mstem,mws,alt,w0,h0)}
          <ul class="card__pills">
{pills}
          </ul>
        </div>
        <a class="card__cover" href="{href}" aria-label="Открыть страницу: {name}"></a>
      </li>'''
    # конфигурация в пилюлях (короткие названия), цена остаётся в этом блоке;
    # фото — крупное вертикальное 3/4 по фокусной точке, как в «Последних проектах»
    sp=c.get('specs') if isinstance(c.get('specs'),dict) else {}
    pills='\n'.join(f'            <li>{_pill(sp.get(k))}</li>'
                    for k in ('cpu','gpu') if str(sp.get(k) or '').strip())
    specs = pills
    stem,ws,mstem,mws=_card_crops(c)
    w0=ws[0]; h0=round(w0*4/3)
    return f'''      <li class="card card--stock{hidden_cls}"{hidden_attr}{_cpu}>
        <div class="card__media">
{_card_picture(stem,ws,mstem,mws,alt,w0,h0)}
        </div>
        <div class="card__body">
          <h3 class="card__name"><a href="{href}">{name}</a></h3>
          <ul class="card__pills">
{specs}
          </ul>
          <div class="card__foot">
            <div class="card__foot-left">
              <p class="card__price"><span>Стоимость:</span><b>{'от&nbsp;' if c.get('show_from') is not False else ''}{money(c['price_from'])}</b></p>
            </div>
            <a class="card__go" href="{href}" aria-label="Открыть страницу: {name}"><svg viewBox="0 0 16 16"><path d="M4 12 12 4M5.5 4H12v6.5"/></svg></a>
          </div>
        </div>
      </li>'''

def cards_html(cards,with_hidden=False,compact=False):
    """Список карточек; with_hidden включает флаг «показывать только по кнопке "Показать ещё"».
    Правило главной: видно не более 8 карточек (в порядке списка) — остальные под кнопкой."""
    return '\n'.join(card_html(c,(c.get('extra') or i>=8) and with_hidden,compact) for i,c in enumerate(cards))

def other_builds_html(cards):
    """Блок «Другие конфигурации» внизу страниц сборок — из тех же данных, что и главная."""
    items='\n'.join(card_html(c,compact=True) for c in cards)
    return f'''  <section class="section section--other wrap" aria-labelledby="other-title">
    <h2 class="section__title" id="other-title">Другие конфигурации</h2>
    <p class="section__lead">Соберём под ваш бюджет и задачи</p>
    <!-- Карточки собираются из content/cards.json — того же файла, что и «Популярные конфигурации» на главной -->
    <ul class="cards">
{items}
    </ul>
  </section>'''

def stock_section_html(exclude_slug=None):
    """Блок «Компьютеры в наличии» на главной и внизу страниц сборок — из content/stock.json.
    Показывается только когда в админке выключен ползунок «Скрыть блок» и есть карточки.
    exclude_slug: на странице сборки прячем карточку этой же сборки, чтобы не было
    ссылки на саму себя (зацикливание)."""
    if _STK.get('hidden') or not _stk_cards_main: return ''
    cards=[c for c in _stk_cards_main if (c.get('page') or '').replace('.html', '') != (exclude_slug or '')]
    if not cards: return ''
    lead=f'\n    <p class="section__lead">{txt(_STK.get("lead"))}</p>' if _STK.get('lead') else ''
    return f'''  <section class="section wrap" id="v-nalichii" aria-labelledby="stock-title">
    <h2 class="section__title" id="stock-title">{_stock_title_html()}</h2>{lead}
    <!-- Карточки собираются из content/stock.json — страница «Компьютеры в наличии» в админке -->
    <ul class="cards cards--stock">
{cards_html(cards,False)}
    </ul>
  </section>'''

# ---------- блок «Подарки всем клиентам»: общий для всех страниц ----------
# Экспорт Frame 128. Разметка — src/gifts.body.html, картинки — уже скачанные
# с Тильды promo_1/promo_2, нарезку делает сборщик. Стили — в page.css,
# поэтому блок попадает и на главную, и на страницы сборок (inner.css = page.css + inner.css).
def _promo_picture(stem,ws,h,alt):
    """Картинка подарка: те же AVIF/WebP-нарезки, что и у остальных фото."""
    _sizes='(min-width:64rem) 18rem, 100vw'
    return (f'          <picture>\n'
            f'            <source type="image/avif" srcset="{srcset(stem,ws,"avif")}" sizes="{_sizes}">\n'
            f'            <img src="assets/{stem}-{ws[-1]}.webp" srcset="{srcset(stem,ws,"webp")}" sizes="{_sizes}" width="{ws[-1]}" height="{h}" alt="{alt}" loading="lazy" decoding="async">\n'
            f'          </picture>')

_gift_av_stem,_gift_av_ws=derive('content/photos/promo/promo_2.webp',[480],1)          # Kaspersky, квадрат
_gift_ms_stem,_gift_ms_ws=derive('content/photos/promo/promo_1.webp',[480,960],3/2)    # клавиатура и мышь, 3:2
_gift_antivirus=_promo_picture(_gift_av_stem,_gift_av_ws,480,'Антивирус Kaspersky в подарок — лицензия на 1 год')
_gift_mouse=_promo_picture(_gift_ms_stem,_gift_ms_ws,320,'Клавиатура и мышь в подарок при заказе от 155 000 ₽')
GIFTS_SECTION=(fill_text(open(os.path.join(ROOT,'src','gifts.body.html'),encoding='utf-8').read())
    .replace('{{GIFT_ANTIVIRUS}}',_gift_antivirus)
    .replace('{{GIFT_MOUSE}}',_gift_mouse))

# ---------- блок «Компьютеры, которые хочется рассматривать»: вертикальные ролики Kinescope ----------
# Данные — content/showcase.json (админка: «Блоки на главной» → «Видео сборок»).
# До клика — обложка: своё фото или, если его нет, первый кадр ролика с Kinescope.
# Плеер подключается по нажатию (page.js), обложка уходит, когда видео уже играет.
_SC=load_content('showcase.json',{})
def _kcode(x):
    """Код ролика из ссылки kinescope.io/… или из самого кода."""
    x=str(x or '').strip().rstrip('/')
    return x.split('/')[-1].split('?')[0] if x else ''
def showcase_section_html():
    if _SC.get('hidden'): return ''
    items=[]
    sizes='(min-width:64rem) 18rem, 78vw'
    for v in _SC.get('videos') or []:
        vid=_kcode(v.get('video'))
        if not vid or v.get('hide'): continue
        n=len(items)+1
        label=f'Смотреть видео {n}: компьютер STAR-COMP'
        cover=(v.get('cover') or '').strip()
        if cover and os.path.exists(os.path.join(ROOT,cover.lstrip('/'))):
            stem,ws=derive(cover,[320,540],9/16)
            pic=(f'        <picture>\n'
                 f'          <source type="image/avif" srcset="{srcset(stem,ws,"avif")}" sizes="{sizes}">\n'
                 f'          <img src="assets/{stem}-{ws[-1]}.webp" srcset="{srcset(stem,ws,"webp")}" sizes="{sizes}" width="{ws[-1]}" height="{round(ws[-1]*16/9)}" alt="" loading="lazy" decoding="async">\n'
                 f'        </picture>\n')
        else:
            local=f'assets/video-poster/{vid}.webp'
            poster=local if os.path.exists(os.path.join(ROOT,local)) else f'https://kinescope.io/{vid}/poster.jpg'
            pic=(f'        <img src="{poster}" width="540" height="960" alt="" loading="lazy" decoding="async" onerror="this.style.display=\'none\'">\n')
        items.append(
            f'      <li class="sc__item" data-kinescope="{esc(vid)}"><button class="sc__video" type="button" aria-label="{label}">\n'
            f'{pic}'
            f'        <span class="sc__play" aria-hidden="true"><svg viewBox="0 0 60 60"><circle cx="30" cy="30" r="30"/><path d="M41 29.75 24 19.25v21z"/></svg></span>\n'
            f'      </button></li>')
    if not items: return ''
    title=txt(_SC.get('title') or 'Посмотрите')
    title_accent=txt(_SC.get('title_accent') or '')
    title=(title+' <span class="txt-grad">'+title_accent+'</span>') if title_accent else title
    lead=f'\n    <p class="section__lead">{txt(_SC.get("lead"))}</p>' if _SC.get('lead') else ''
    return (f'  <section class="section wrap sc" id="video-sborok" aria-labelledby="sc-title">\n'
            f'    <h2 class="section__title" id="sc-title">{title}</h2>{lead}\n'
            f'    <ul class="sc__list">\n'+'\n'.join(items)+'\n    </ul>\n  </section>')
SHOWCASE_SECTION=showcase_section_html()

# ---------- главная страница ----------
_street=esc(S.get('street_address') or 'Заневский пр., 65 к5, 2 этаж')
_postal=esc(S.get('postal_code') or '195112')
_geo_lat=S.get('geo_lat') or 59.932551
_geo_lon=S.get('geo_lon') or 30.434457
_price_range=esc(S.get('price_range') or '90000-530000 RUB')
ld=json.dumps({"@context":"https://schema.org","@type":"ComputerStore","name":"STAR-COMP","url":"https://star-comp.ru","image":"https://star-comp.ru/assets/og-home.jpg","telephone":esc(S.get('phone_schema') or '+7-993-984-55-05'),"email":esc(S.get('email') or 'info@star-comp.ru'),"address":{"@type":"PostalAddress","streetAddress":_street,"addressLocality":"Санкт-Петербург","postalCode":_postal,"addressCountry":"RU"},"geo":{"@type":"GeoCoordinates","latitude":_geo_lat,"longitude":_geo_lon},"openingHours":esc(S.get('opening_hours_schema') or 'Mo-Su 11:00-19:00'),"priceRange":_price_range,"sameAs":[v for v in (_soc.get('vk'),_soc.get('telegram')) if v],"aggregateRating":{"@type":"AggregateRating","ratingValue":_YA_SCORE,"bestRating":"5","reviewCount":str(_YA_REVIEWS)}},ensure_ascii=False,separators=(',',':'))
# фото блока «7 причин» (перенос с Тильды): нарезка под десктопную колонку 23rem
_why_stem,_why_ws=derive('content/photos/blocktest/blocktest_1.webp',[480,800],5/8)
_why_photo=(f'      <picture class="why__photo">\n'
            f'        <source type="image/avif" srcset="{srcset(_why_stem,_why_ws,"avif")}" sizes="(min-width:64rem) 23rem, 1px">\n'
            f'        <img src="assets/{_why_stem}-{_why_ws[-1]}.webp" srcset="{srcset(_why_stem,_why_ws,"webp")}" sizes="(min-width:64rem) 23rem, 1px" width="{_why_ws[-1]}" height="{round(_why_ws[-1]*8/5)}" alt="Мастер собирает компьютер в мастерской STAR-COMP" loading="lazy">\n'
            f'      </picture>')
# popup контактов (вариант 4 без логотипа) — общий для всех страниц
_soc_links = (S.get('socials') or {})
_cp_tg = esc(_soc_links.get('telegram') or 'https://t.me/star_comp_spb_bot')
_cp_max = esc(_soc_links.get('max') or '#')
_cp_vk = esc(_soc_links.get('vk') or 'https://vk.com/star_comp_spb')
CONTACT_POPUP=f"""<dialog class="contact-popup" id="contact-popup" aria-label="Свяжитесь с нами">
  <div class="cp">
    <button class="menu__close cp__close" type="button" aria-label="Закрыть">×</button>
    <div class="cp__top"><h2 class="cp__title">Свяжитесь с нами</h2><p class="cp__lead">Выберите удобный канал — ответим быстро.</p></div>
    <div class="cp__list">
      <a class="cp__item cp__item--accent" href="{_JIVO_HREF}" data-jivo-chat><span class="cp__icon cp__icon--text">💬</span><span class="cp__text"><b>Онлайн-чат</b><small>Написать оператору</small></span><span class="cp__arr">→</span></a>
      <a class="cp__item" href="{_cp_tg}" target="_blank" rel="noopener"><span class="cp__icon">{svg('tg-white.svg','aria-hidden="true"',os.path.join(ROOT,'assets','footer')+os.sep)}</span><span class="cp__text"><b>Telegram</b><small>Написать в мессенджер</small></span><span class="cp__arr">→</span></a>
      <a class="cp__item" href="{_cp_max}" target="_blank" rel="noopener"><span class="cp__icon">{svg('max-white.svg','aria-hidden="true"',os.path.join(ROOT,'assets','footer')+os.sep)}</span><span class="cp__text"><b>MAX</b><small>Написать в MAX</small></span><span class="cp__arr">→</span></a>
      <a class="cp__item" href="{_cp_vk}" target="_blank" rel="noopener"><span class="cp__icon">{svg('vk-white.svg','aria-hidden="true"',os.path.join(ROOT,'assets','footer')+os.sep)}</span><span class="cp__text"><b>ВКонтакте</b><small>Сообщество STAR-COMP</small></span><span class="cp__arr">→</span></a>
      <a class="cp__item cp__item--accent" href="tel:{esc(S.get('phone_tel') or '+79939845505')}"><span class="cp__icon cp__icon--text">☎</span><span class="cp__text"><b>{txt(S.get('phone_display') or '8 (993) 984-55-05')}</b><small>Позвонить</small></span><span class="cp__arr">→</span></a>
      <a class="cp__item" href="mailto:{esc(S.get('email') or 'info@star-comp.ru')}"><span class="cp__icon cp__icon--text">@</span><span class="cp__text"><b>{esc(S.get('email') or 'info@star-comp.ru')}</b><small>Написать на почту</small></span><span class="cp__arr">→</span></a>
    </div>
    <div class="cp__footer"><p class="cp__address"><b>Адрес:</b> Заневский пр., 65 к5, 2 этаж<br><span class="cp__muted">Пн-Вс, 11:00-19:00</span></p><a class="cp__mapbtn" href="{esc(S.get('map_url') or 'https://yandex.ru/maps/-/CXbR7LiO')}" target="_blank" rel="noopener">Маршрут</a></div>
  </div>
</dialog>"""
_steps_stem,_steps_ws=derive('content/photos/steps/steps_1.webp',[480,800,1120],4/5)
_steps_photo=(f'      <picture class="steps__photo">\n'
        f'        <source type="image/avif" srcset="{srcset(_steps_stem,_steps_ws,"avif")}" sizes="(min-width:64rem) 35rem, 100vw">\n'
        f'        <img src="assets/{_steps_stem}-{_steps_ws[-1]}.webp" srcset="{srcset(_steps_stem,_steps_ws,"webp")}" sizes="(min-width:64rem) 35rem, 100vw" width="{_steps_ws[-1]}" height="{round(_steps_ws[-1]*5/4)}" alt="Сборка компьютера STAR-COMP" loading="lazy" decoding="async">\n'
        f'      </picture>') if os.path.exists(os.path.join(ROOT,'content/photos/steps/steps_1.webp')) else ''
# «Рабочее место под ключ»: галерея из content/workplace.json (админка → вкладка «Рабочее место под ключ»).
# Одно фото — широкая картинка как раньше; два и больше — галерея. Кадры: десктоп —
# горизонтальный 16/9, телефон — вертикальный 3/4 (свой файл, суффикс -m, чтобы не пересекались).
_WPD=load_content('workplace.json',{})
_wp_images=[p for p in (_WPD.get('images') or []) if p.get('image')]
def _wp_crops(ph):
    img=ph.get('image')
    if isinstance(img,dict):
        f=(img.get('x',50) or 50,img.get('y',50) or 50); z=img.get('zoom',1)
        stem,ws=focal_derive(img.get('path',''),[480,960],16/9,f,z)
        try:
            mx=img.get('mx'); my=img.get('my')
            if mx is not None and my is not None:
                mstem,mws=focal_derive(img.get('path',''),[480,960],3/4,(mx,my),z,tag='m')
            else:
                mstem,mws=focal_derive(img.get('path',''),[480,960],3/4,f,z,tag='m')
        except (TypeError,ValueError):
            mstem,mws=stem,ws
        return stem,ws,mstem,mws
    # строка-путь без фокуса: телефон берёт тот же кадр (CSS обрежет по пропорции)
    stem,ws=derive(img or '',[480,960],16/9)
    return stem,ws,stem,ws
def _wp_shot(ph,n):
    stem,ws,mstem,mws=_wp_crops(ph)
    w0=ws[0]; h0=round(w0*9/16)
    alt=txt(ph.get('alt') or f'Рабочее место с компьютером STAR-COMP — фото {n}')
    mobile=''
    if mstem!=stem:
        mobile=(f'            <source media="(max-width:63.99rem)" type="image/avif" srcset="{srcset(mstem,mws,"avif")}" sizes="calc(100vw - 3rem)">\n'
                f'            <source media="(max-width:63.99rem)" type="image/webp" srcset="{srcset(mstem,mws,"webp")}" sizes="calc(100vw - 3rem)">\n')
    return (f'      <figure class="workplace__shot">\n'
            f'        <picture>\n'
            f'{mobile}'
            f'            <source type="image/avif" srcset="{srcset(stem,ws,"avif")}" sizes="(min-width:64rem) 23rem, calc(100vw - 3rem)">\n'
            f'            <img src="assets/{stem}-{w0}.webp" srcset="{srcset(stem,ws,"webp")}" sizes="(min-width:64rem) 23rem, calc(100vw - 3rem)" width="{w0}" height="{h0}" alt="{alt}" loading="lazy" decoding="async">\n'
            f'        </picture>\n'
            f'      </figure>')
_workplace_photo=''
if len(_wp_images)>=2:
    _shots='\n'.join(_wp_shot(p,i+1) for i,p in enumerate(_wp_images))
    _workplace_photo=f'      <div class="workplace__gallery">\n{_shots}\n      </div>'
elif len(_wp_images)==1:
    stem,ws,mstem,mws=_wp_crops(_wp_images[0])
    w0=ws[0]; h0=round(w0*9/16)
    alt=txt(_wp_images[0].get('alt') or 'Готовое рабочее место с компьютером STAR-COMP')
    mobile=''
    if mstem!=stem:
        mobile=(f'            <source media="(max-width:63.99rem)" type="image/avif" srcset="{srcset(mstem,mws,"avif")}" sizes="calc(100vw - 3rem)">\n'
                f'            <source media="(max-width:63.99rem)" type="image/webp" srcset="{srcset(mstem,mws,"webp")}" sizes="calc(100vw - 3rem)">\n')
    _workplace_photo=(f'      <picture class="workplace__photo">\n'
            f'{mobile}'
            f'        <source type="image/avif" srcset="{srcset(stem,ws,"avif")}" sizes="(min-width:64rem) min(72.5rem, calc(100vw - 2.5rem)), calc(100vw - 3rem)">\n'
            f'        <img src="assets/{stem}-{w0}.webp" srcset="{srcset(stem,ws,"webp")}" sizes="(min-width:64rem) min(72.5rem, calc(100vw - 2.5rem)), calc(100vw - 3rem)" width="{w0}" height="{h0}" alt="{alt}" loading="lazy" decoding="async">\n'
            f'      </picture>')

body=(fill_text(_body).replace('{{CPU_FILTERS}}',_cpu_filters).replace('{{WHY_PHOTO}}',_why_photo).replace('{{STEPS_PHOTO}}',_steps_photo).replace('{{WORKPLACE_PHOTO}}',_workplace_photo)
      .replace('{{GIFTS_SECTION}}',GIFTS_SECTION).replace('{{SHOWCASE_SECTION}}',SHOWCASE_SECTION)
      .replace('{{MENU_LINKS}}',menu_links_html(False)))

_HOME_TITLE='Игровые компьютеры на заказ в СПб, сборка ПК | STAR-COMP'
_HOME_DESC='Игровые и рабочие компьютеры на заказ в СПб с 2009 года: 20+ готовых ПК в наличии, гарантия до 5 лет. Шоурум у м. Ладожская, доставка 0 ₽.'
_HOME_KEYWORDS='компьютеры на заказ СПб, игровые компьютеры СПб, сборка ПК на заказ, готовые игровые ПК, STAR-COMP, Стар Комп'
full=f'''<!doctype html>
<html lang="ru">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>{_HOME_TITLE}</title>
<meta name="description" content="{_HOME_DESC}">
<meta name="keywords" content="{_HOME_KEYWORDS}">
<link rel="canonical" href="https://star-comp.ru">
<meta name="yandex-verification" content="968cf8204a45d4a7">
<meta property="og:url" content="https://star-comp.ru">
<meta property="og:title" content="{_HOME_TITLE}">
<meta property="og:description" content="{_HOME_DESC}">
<meta property="og:type" content="website">
<meta property="og:locale" content="ru_RU">
<meta property="og:image" content="https://star-comp.ru/assets/og-home.jpg">
<meta name="theme-color" content="#0a0a0c">
<link rel="icon" type="image/svg+xml" href="assets/favicon.svg">
<link rel="apple-touch-icon" href="assets/icon-192.png">
<script type="application/ld+json">{ld.replace('</','<\\/')}</script>
<link rel="preload" href="assets/gilroy-semibold.woff2" as="font" type="font/woff2" crossorigin>
<link rel="preload" href="assets/gilroy-regular.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="assets/style.css?v={_ver(_css)}">
</head>
<body>
{body.replace('{{CARDS_LIST}}',cards_html(_cards_main,True,compact=True)).replace('{{MORE_HIDDEN}}',_more_hidden()).replace('{{STOCK_SECTION}}',stock_section_html()).replace('{{FOOTER}}',FOOTER_MAIN)}
<script src="assets/page.js?v={_ver(_js)}"></script>
{CONTACT_POPUP}
</body>
</html>
'''
open(os.path.join(ROOT,'index.html'),'w',encoding='utf-8').write(inject_code(full))

# ---------- страница «Ответы на вопросы» ----------
# Шапка и меню — с главной; список — из вопросов с ползунком «Отображать на странице FAQ»;
# внизу блок контактов. Адрес страницы: /faq.
_faq_page_list=_faq_page_items()
_faq_page_title='Ответы на вопросы — STAR-COMP'
_faq_page_desc='Ответы на частые вопросы о сборке компьютеров на заказ в STAR-COMP: сроки, гарантия, доставка, оплата, настройка и обслуживание.'
_faq_page_head=full[:full.index('<body>')].replace(
    f'<title>{_HOME_TITLE}</title>',
    f'<title>{_faq_page_title}</title>').replace(
    f'<meta name="description" content="{_HOME_DESC}">',
    f'<meta name="description" content="{_faq_page_desc}">').replace(
    '<link rel="canonical" href="https://star-comp.ru">',
    '<link rel="canonical" href="https://star-comp.ru/faq">').replace(
    '<meta property="og:url" content="https://star-comp.ru">',
    '<meta property="og:url" content="https://star-comp.ru/faq">').replace(
    f'<meta property="og:title" content="{_HOME_TITLE}">',
    f'<meta property="og:title" content="{_faq_page_title}">').replace(
    f'<meta property="og:description" content="{_HOME_DESC}">',
    f'<meta property="og:description" content="{_faq_page_desc}">')
# В шапке главной лежит микроразметка магазина — на странице FAQ заменяем её на FAQPage.
_faq_page_head=re.sub(r'\n?<script type="application/ld\+json">.*?</script>','',_faq_page_head,count=1,flags=re.S)
_faq_ld={"@context":"https://schema.org","@type":"FAQPage","mainEntity":[
    {"@type":"Question","name":q,
     "acceptedAnswer":{"@type":"Answer","text":a}} for q,_h,a in _faq_page_list]}
_faq_page_head=_faq_page_head.replace('</head>',
    f'<script type="application/ld+json">{json.dumps(_faq_ld,ensure_ascii=False,separators=(",",":")).replace("</","<\\/")}</script>\n</head>')
# Шапка — ровно как на главной (логотип, соцсети, телефон, бургер).
_faq_page_header=body[:body.index('</header>')+len('</header>')]
# Меню: на отдельной странице якоря ведут на главную (index.html#...).
_faq_page_menu=fill_text(_body[_body.index('<dialog class="menu"'):].replace('{{MENU_LOGO_HREF}}','index.html')).replace('{{MENU_LINKS}}',menu_links_html(True))
_faq_page=f'''{_faq_page_head}<body>
{_faq_page_header}
<main>
{faq_page_html(_faq_page_list)}
</main>

{FOOTER_FAQ}

{_faq_page_menu}
{CONTACT_POPUP}
<script src="assets/page.js?v={_ver(_js)}"></script>
</body>
</html>
'''
open(os.path.join(ROOT,'faq.html'),'w',encoding='utf-8').write(inject_code(_faq_page))
print('страница «Ответы на вопросы»',len(_faq_page))


# ---------- SEO-страницы-клоны главной ----------
# Собираются из тех же исходников, что и главная: любое изменение главной
# автоматически попадает сюда. Отличается только служебная часть для поисковиков
# (title, description, canonical) и заголовок H1, чтобы страницы не конкурировали
# в поиске друг с другом и с главной. Все SEO-тексты — в этом блоке.
_SEO_SLUGS=[]
_EXTRA_STATIC_PAGES=['remont-kompyuterov-spb']
def seo_clone(slug,title,desc,h1,keywords=''):
    _SEO_SLUGS.append(slug)
    kw=esc((keywords or '').strip())
    kw_tag=f'\n<meta name="keywords" content="{kw}">' if kw else ''
    html=full.replace(
        f'<title>{_HOME_TITLE}</title>',
        f'<title>{title}</title>').replace(
        f'<meta name="description" content="{_HOME_DESC}">',
        f'<meta name="description" content="{desc}">{kw_tag}').replace(
        f'<meta name="keywords" content="{_HOME_KEYWORDS}">',
        '').replace(
        '<link rel="canonical" href="https://star-comp.ru">',
        f'<link rel="canonical" href="https://star-comp.ru/{slug}">').replace(
        '<meta property="og:url" content="https://star-comp.ru">',
        f'<meta property="og:url" content="https://star-comp.ru/{slug}">').replace(
        f'<meta property="og:title" content="{_HOME_TITLE}">',
        f'<meta property="og:title" content="{title}">').replace(
        f'<meta property="og:description" content="{_HOME_DESC}">',
        f'<meta property="og:description" content="{desc}">').replace(
        '<h1>'+_title_html()+'</h1>',
        f'<h1>{h1}</h1>')
    return html

def write_seo_clone(slug,title,desc,h1,keywords=''):
    html=seo_clone(slug,title,desc,h1,keywords)
    open(os.path.join(ROOT,slug+'.html'),'w',encoding='utf-8').write(inject_code(html))
    print('SEO-страница',slug,len(html))

# «Купить компьютер в СПб» — запрос «купить компьютер…»
_KUPIT_TITLE='Купить компьютер в Санкт-Петербурге — сборка на заказ с гарантией | STAR-COMP'
_KUPIT_DESC='Купить компьютер в СПб с гарантией до 5 лет: 20+ готовых ПК в наличии, без предоплаты. Шоурум у м. Ладожская, доставка и подключение 0 ₽.'
_KUPIT_KEYWORDS='купить компьютер СПб, купить игровой компьютер в Санкт-Петербурге, магазин компьютеров СПб, готовые игровые ПК'
_KUPIT_H1='Купить компьютер с гарантией и запасом на 5 лет'
write_seo_clone('kupit-kompyuter-spb',_KUPIT_TITLE,_KUPIT_DESC,_KUPIT_H1,_KUPIT_KEYWORDS)

# «Сборка компьютеров на заказ» — адрес, который владелец продвигал ссылкой на Тильде.
# Title и H1 — дословно с тильдовской страницы (из индекса Яндекса), чтобы не сбить позицию.
# Description — текст с той же страницы, который Яндекс показывает в сниппете.
_SBORKA_TITLE='STARCOMP - сборка компьютеров на заказ'
_SBORKA_DESC='Сборка компьютеров на заказ в СПб с 2009 года. Расчёт за 15 минут, сборка от 2 дней, только новые комплектующие, Windows и Office в цене. Гарантия до 5 лет.'
_SBORKA_KEYWORDS='сборка компьютера на заказ, сборка ПК СПб, собрать компьютер на заказ, сборка игрового компьютера, подбор комплектующих'
_SBORKA_H1='СБОРКА КОМПЬЮТЕРОВ НА ЗАКАЗ С ГАРАНТИЕЙ ДО 5 ЛЕТ'
write_seo_clone('sborka-kompyuterov-na-zakaz',_SBORKA_TITLE,_SBORKA_DESC,_SBORKA_H1,_SBORKA_KEYWORDS)

# ---------- Страница услуги: ремонт компьютеров и ноутбуков ----------
# Отдельная посадочная /remont-kompyuterov-spb (контент перенесён с Tilda).
# Шапка/футер/попап контактов — как на главной; ниже блока «Как мы работаем»
# идут секции главной (отзывы/FAQ/контакты) из page.body.html.
_srv_body = fill_text(open(os.path.join(ROOT,'src','remont.body.html'),encoding='utf-8').read())
_srv_menu = fill_text(_body[_body.index('<dialog class="menu"'):].replace('{{MENU_LOGO_HREF}}','index.html')).replace('{{MENU_LINKS}}',menu_links_html(True))
_srv_main = body[:body.index('<main>')+len('<main>')] + '\n' + _srv_body + body[body.index('  <section class="perks wrap"'):body.index('<dialog class="menu"')] + _srv_menu
_srv_title = 'Ремонт компьютеров и ноутбуков в Санкт-Петербурге — STAR-COMP'
_srv_desc = 'Ремонт компьютеров и ноутбуков в СПб: диагностика при вас, честная цена до начала работ, гарантия на ремонт и запчасти. Мастерская у м. Ладожская, возможен выезд.'
_srv_kw = 'ремонт компьютеров спб, ремонт ноутбуков спб, компьютерный сервис санкт-петербург, ремонт пк спб, мастерская star-comp'
_srv_head = full[:full.index('<body>')].replace(
    f'<title>{_HOME_TITLE}</title>', f'<title>{_srv_title}</title>').replace(
    f'<meta name="description" content="{_HOME_DESC}">', f'<meta name="description" content="{_srv_desc}">').replace(
    f'<meta name="keywords" content="{_HOME_KEYWORDS}">', f'<meta name="keywords" content="{_srv_kw}">').replace(
    '<link rel="canonical" href="https://star-comp.ru">', '<link rel="canonical" href="https://star-comp.ru/remont-kompyuterov-spb">').replace(
    '<meta property="og:url" content="https://star-comp.ru">', '<meta property="og:url" content="https://star-comp.ru/remont-kompyuterov-spb">').replace(
    f'<meta property="og:title" content="{_HOME_TITLE}">', f'<meta property="og:title" content="{_srv_title}">').replace(
    f'<meta property="og:description" content="{_HOME_DESC}">', f'<meta property="og:description" content="{_srv_desc}">')
_srv_ld = {"@context":"https://schema.org","@type":"Service","name":"Ремонт компьютеров и ноутбуков","provider":{"@type":"LocalBusiness","name":"STAR-COMP","telephone":S.get('phone_tel') or '+79939845505',"url":"https://star-comp.ru"},"areaServed":"Санкт-Петербург","url":"https://star-comp.ru/remont-kompyuterov-spb","description":_srv_desc}
_srv_head = _srv_head.replace('</head>', f'<script type="application/ld+json">{json.dumps(_srv_ld,ensure_ascii=False,separators=(",",":")).replace("</","<\\/")}</script>\n</head>')
_srv = f'''{_srv_head}<body>
{_srv_main.replace('{{CARDS_LIST}}',cards_html(_cards_main,True,compact=True)).replace('{{MORE_HIDDEN}}',_more_hidden()).replace('{{STOCK_SECTION}}',stock_section_html()).replace('{{FOOTER}}',FOOTER_MAIN)}
<script src="assets/page.js?v={_ver(_js)}"></script>
{CONTACT_POPUP}
</body>
</html>
'''
open(os.path.join(ROOT,'remont-kompyuterov-spb.html'),'w',encoding='utf-8').write(inject_code(_srv))
print('страница услуги ремонт', len(_srv))


# ---------- тестовая страница blocktest: блок «7 причин заказать у нас» ----------
# Шапка, меню и подвал — от главной; вместо содержимого главной — один тестовый блок.
# Стили блока — assets/blocktest.css (из src/blocktest.css). Страница закрыта от поиска.
_bt_stem,_bt_ws=derive('content/photos/blocktest/blocktest_1.webp',[480,800],5/8)
_bt_photo=(f'      <picture class="why__photo">\n'
           f'        <source type="image/avif" srcset="{srcset(_bt_stem,_bt_ws,"avif")}" sizes="(min-width:64rem) 23rem, 1px">\n'
           f'        <img src="assets/{_bt_stem}-{_bt_ws[-1]}.webp" srcset="{srcset(_bt_stem,_bt_ws,"webp")}" sizes="(min-width:64rem) 23rem, 1px" width="{_bt_ws[-1]}" height="{round(_bt_ws[-1]*8/5)}" alt="Мастер собирает компьютер в мастерской STAR-COMP" loading="lazy">\n'
           f'      </picture>')
_bt_block=fill_text(open(os.path.join(ROOT,'src','blocktest.body.html'),encoding='utf-8').read()).replace('{{WHY_PHOTO}}',_bt_photo)
_bt_block+= '\n'+GIFTS_SECTION   # подарки показываем и на старой тестовой странице
_bt_main=full[full.index('<main>'):full.index('</main>')+len('</main>')]
_bt=full.replace(_bt_main,'<main>\n'+_bt_block+'</main>').replace(
    f'<title>{_HOME_TITLE}</title>',
    '<title>Тест блока «7 причин» | STAR-COMP</title>\n<meta name="robots" content="noindex, nofollow">')
open(os.path.join(ROOT,'blocktest.html'),'w',encoding='utf-8').write(inject_code(_bt))
print('тестовая страница blocktest',len(_bt))

# ---------- тестовая страница test: площадка новых блоков ----------
# Отдельная от blocktest.html страница (noindex) для доработки новых блоков.
# Шапку, меню, FAQ и контакты с главной НЕ берём. Сейчас на странице:
# «7 причин» №8, два блока с Тильды (rec2744824201 / rec2744824301),
# палитра для Figma и «Подарки всем клиентам». Блок отзывов временно скрыт —
# чтобы вернуть, поставить _TEST_REVIEWS_ON=True.
# Стили новых блоков — src/test.css → assets/test.css.
_TEST_REVIEWS_ON=False

# Картинки для перенесённых блоков: original лежит в content/photos, сборщик
# делает webp/avif в assets/ (CSS ссылается на webp-варианты).
_tb1_stem,_tb1_ws=derive('content/photos/tilda-blocks/tilda-blocks_1.webp',[960],4/3)
_tb2_stem,_tb2_ws=derive('content/photos/tilda-blocks/tilda-blocks_2.png',[380],380/480)

_test_photo=(f'        <picture>\n'
             f'          <source type="image/avif" srcset="{srcset(_bt_stem,_bt_ws,"avif")}" sizes="(min-width:65rem) 44vw, 100vw">\n'
             f'          <img src="assets/{_bt_stem}-{_bt_ws[-1]}.webp" srcset="{srcset(_bt_stem,_bt_ws,"webp")}" sizes="(min-width:65rem) 44vw, 100vw" width="{_bt_ws[-1]}" height="{round(_bt_ws[-1]*8/5)}" alt="Мастер собирает компьютер в мастерской STAR-COMP" loading="lazy">\n'
             f'        </picture>')
# Отзывы — тот же фрагмент REVIEWS_HTML, что и на основном сайте, только по флагу.
_test_reviews=f'<div class="wrap">\n{REVIEWS_HTML}\n  </div>' if _TEST_REVIEWS_ON else ''
# «Ответы на вопросы» на тестовой странице: тот же faq_html, что и на страницах сборок.
_TEST_FAQ=[{'question':'Можно ли сдать свой компьютер?',
            'answer':'Да, вы можете сдать свой компьютер в трейд-ин и получить скидку на новый компьютер.'}]
_test_block=(fill_text(open(os.path.join(ROOT,'src','test.body.html'),encoding='utf-8').read())
    .replace('{{TEST_PHOTO}}',_test_photo)
    .replace('{{GIFTS_SECTION}}',GIFTS_SECTION)
    .replace('{{TEST_FAQ}}',faq_html(_TEST_FAQ))
    .replace('{{REVIEWS_BLOCK}}',_test_reviews)
    .replace('{{STOCK_SECTION}}',stock_section_html())
    .replace('{{POPUP_LOGO}}',svg('logo-icon.svg','class="pp__logo" aria-hidden="true"'))
    .replace('{{POPUP_TG}}',svg('tg-white.svg','aria-hidden="true"',os.path.join(ROOT,'assets','footer')+os.sep))
    .replace('{{POPUP_MAX}}',svg('max-white.svg','aria-hidden="true"',os.path.join(ROOT,'assets','footer')+os.sep))
    .replace('{{POPUP_VK}}',svg('vk-white.svg','aria-hidden="true"',os.path.join(ROOT,'assets','footer')+os.sep)))
import quiz_build
quiz_build.build(ROOT)
_test_block=_test_block+'\n'+quiz_build.test_block(ROOT)
# Берём только <head> от главной, чтобы сохранить шрифты, метатеги и счётчики.
_test_head=full[:full.index('<body>')].replace(
    f'<title>{_HOME_TITLE}</title>',
    '<title>Тестовые блоки | STAR-COMP</title>\n<meta name="robots" content="noindex, nofollow">').replace(
    f'<link rel="stylesheet" href="assets/style.css?v={_ver(_css)}">',
    f'<link rel="stylesheet" href="assets/style.css?v={_ver(_css)}">\n<link rel="stylesheet" href="assets/test.css?v={_ver(_test_css)}">')
_test=f'{_test_head}<body>\n<main>\n{_test_block}\n</main>\n<script src="assets/page.js?v={_ver(_js)}"></script>\n</body>\n</html>\n'
open(os.path.join(ROOT,'test.html'),'w',encoding='utf-8').write(inject_code(_test))
print('тестовая страница test',len(_test))

# Быстрый режим: дальше идут страницы сборок и нарезка всех фото — самое долгое.
# Для правок тестовой страницы они не нужны, поэтому выходим сразу, обновив
# только три внешних файла, от которых зависит test.html.
if TEST_ONLY:
    _run_enc_queue()   # фото, нарезанные для тестовых блоков
    for _f,_data in [('style.css',_css),('page.js',_js),('test.css',_test_css)]:
        open(os.path.join(ROOT,'assets',_f),'w',encoding='utf-8').write(_data)
    print('быстрая сборка: готово test.html + assets/style.css, page.js, test.css')
    raise SystemExit(0)

# ---------- страница 404: GitHub Pages отдаёт её для несуществующих адресов ----------
# Сделана самодостаточной (стили внутри), чтобы работала и из вложенного адреса,
# где относительные пути к assets/ уже не находятся.
_404_HTML=r'''<!doctype html>
<html lang="ru">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>Страница не найдена — STAR-COMP</title>
<meta name="description" content="Такой страницы нет. Вернитесь на главную STAR-COMP.">
<meta name="robots" content="noindex, nofollow">
<meta name="theme-color" content="#0a0a0c">
<style>
:root{color-scheme:dark}
*{box-sizing:border-box}
html,body{margin:0;min-height:100%}
body{min-height:100svh;display:flex;align-items:center;justify-content:center;padding:24px;background:#0a0a0c;color:#fff;font-family:Gilroy,Arial,sans-serif;text-align:center}
.box{width:min(100%,560px)}
.code{margin:0 0 12px;font-size:96px;font-weight:600;line-height:1;color:#00d9ff;letter-spacing:-.04em}
.logo{margin:0 0 24px;font-size:14px;font-weight:600;letter-spacing:.16em;color:#bdbdc2}
h1{margin:0 0 16px;font-size:32px;line-height:1.2}
p.lead{margin:0 auto 32px;max-width:34rem;color:#bdbdc2;font-size:16px;line-height:1.5}
.btn{display:inline-flex;align-items:center;justify-content:center;gap:.5rem;min-height:52px;padding:12px 28px;border-radius:100px;background:#00d9ff;color:#0a0a0c;font-size:18px;font-weight:600;text-decoration:none;transition:transform .2s}
@media (hover:hover){.btn:hover{transform:translateY(-2px)}}
@media (max-width:480px){.code{font-size:72px}h1{font-size:26px}}
</style>
</head>
<body>
<main class="box">
  <p class="code">404</p>
  <p class="logo">STAR-COMP</p>
  <h1>Страница не найдена</h1>
  <p class="lead">Видимо информация устарела и мы её убрали. Вернитесь на главную — там все сборки и контакты.</p>
  <a class="btn" id="home-link" href="/">На главную <span aria-hidden="true">&rarr;</span></a>
</main>
<script>
(function(){
  var p=location.pathname, m=p.match(/^\/star-comp_cl\//);
  document.getElementById('home-link').href=(m?m[0]:'/');
})();
</script>
</body>
</html>
'''
open(os.path.join(ROOT,'404.html'),'w',encoding='utf-8').write(inject_code(_404_HTML))
print('страница 404',len(_404_HTML))
import thanks_build
thanks_build.build(ROOT,inject_code)
frag=f'''<title>STAR-COMP</title>
<meta name="claude:viewport-fit-sides" content="cover">
<style>
{_css}</style>
{body.replace('{{CARDS_LIST}}',cards_html(_cards_main,True,compact=True)).replace('{{MORE_HIDDEN}}',_more_hidden()).replace('{{STOCK_SECTION}}',stock_section_html()).replace('{{FOOTER}}',FOOTER_MAIN)}
<script>
{_js}</script>
'''
os.makedirs(os.path.join(ROOT,'.preview'),exist_ok=True)
open(os.path.join(ROOT,'.preview','star-comp.html'),'w',encoding='utf-8').write(frag)
print(len(full))


def gallery_html(d):
    name=esc(d['name']); slides=[]; dots=[]
    for n,ph in enumerate(d.get('photos') or []):
        stem,ws=derive(ph['image'],[240,640,1024,1600,2400],4/3)
        big=[w for w in ws if w>=640] or ws
        mid=1024 if 1024 in big else big[-1]
        alt=esc(ph.get('alt')) or f'фото {n+1}'
        load='fetchpriority="high"' if n==0 else 'loading="lazy"'
        slides.append(f"""        <li>
          <picture>
            <source type="image/avif" srcset="{srcset(stem,big,'avif')}" sizes="{SIZES}">
            <img src="assets/{stem}-{mid}.webp" srcset="{srcset(stem,big,'webp')}" sizes="{SIZES}" width="{mid}" height="{round(mid*3/4)}" alt="{name}: {alt}" {load} decoding="async">
          </picture>
        </li>""")
        cur=' aria-current="true"' if n==0 else ''
        dots.append(f'        <button type="button" aria-label="Фото {n+1}: {alt}"{cur}></button>')
    nl='\n'
    return f"""    <div class="gallery" id="gallery">
      <div class="gallery__stage">
      <ul class="gallery__track" tabindex="0" aria-label="Фотографии сборки. Нажмите, чтобы увеличить">
{nl.join(slides)}
      </ul>
      <button class="gallery__nav gallery__nav--prev" type="button" aria-label="Предыдущее фото">{ARROW_L}</button>
      <button class="gallery__nav gallery__nav--next" type="button" aria-label="Следующее фото">{ARROW_R}</button>
      </div>
      <div class="gallery__dots">
{nl.join(dots)}
      </div>
    </div>"""

def vcode(x):
    """Только код ролика: если вставили полную ссылку kinescope.io/…, вытаскиваем её последний сегмент."""
    x=str(x or '').strip()
    return x.split('/')[-1].split('?')[0] if x else ''

def video_html(d):
    v=d.get('video') or {}
    h_id=vcode(v.get('horizontal')); v_id=vcode(v.get('vertical'))
    if not (h_id or v_id): return ''
    name=esc(d['name'])
    # Локальная обложка вместо 4K poster.jpg с Kinescope (~700 КБ, сторонний запрос):
    # кадр уменьшен до 960px и сохранён в webp (~30 КБ), грузится с нашего домена.
    pid=(h_id or v_id)
    local=f'assets/video-poster/{pid}.webp'
    poster=local if os.path.exists(os.path.join(ROOT,local)) else f'https://kinescope.io/{pid}/poster.jpg'
    cls=' video video--vertical' if (v_id and not h_id) else ' video'
    cover=(f'\n          <img src="{poster}" alt="Смотреть видео о сборке {name}" loading="lazy" decoding="async" onerror="this.style.display=\'none\'">')
    return f"""      <div class="about__video">
        <div class="{cls}" id="video" data-h="{esc(h_id or v_id)}" data-v="{esc(v_id or h_id)}" data-title="Видео о сборке {name}" style="background:#0a0a0c url('{poster}') center/cover no-repeat">
          <button class="video__play" type="button">
            <picture>
              {cover}
            </picture>
            <span class="video__icon" aria-hidden="true"><svg viewBox="0 0 24 24"><path d="M8 5.5v13l11-6.500z"/></svg></span>
          </button>
        </div>
      </div>"""

_CAP_RE=re.compile(r'\d+\s?(?:GB|TB|ГБ|ТБ)',re.I)

def _spec_for(key,base_spec,label):
    """Строка «Конфигурации»: для памяти и накопителя меняется только объём, модель остаётся."""
    if key in ('ram','storage') and base_spec:
        cap=_CAP_RE.search(label)
        if cap and _CAP_RE.search(base_spec):
            return _CAP_RE.sub(cap.group(0),base_spec,count=1)
    return label

def _short_spec(key,spec):
    """Короткая подпись базовой кнопки, если «Короткое название» в админке не заполнено:
    для памяти и SSD оставляем объём/тип без бренда и модели (как на других кнопках)."""
    if key=='ram':
        m=re.match(r'(\d+\s?GB\s+DDR\d+)',spec,re.I)
        if m: return m.group(1)
    elif key=='storage':
        m=re.match(r'(SSD\s+M\.2\s+\d+\s?(?:GB|TB))',spec,re.I)
        if m: return m.group(1)
    return spec

def cfg_groups(d):
    """Группы выбора. Базовый вариант — деталь из «Комплектующих» (уже в цене карточки), первый,
    без доплаты. Альтернативы — варианты этой сборки с доплатой из поля «Доплата, ₽» (price).
    Группа без альтернатив не показывается."""
    out=[]
    specs=d.get('specs') if isinstance(d.get('specs'),dict) else {}
    for g in (d.get('configurator') or {}).get('groups') or []:
        if not isinstance(g,dict) or not g.get('key'): continue
        key=str(g['key'])
        opts=[o for o in (g.get('options') or []) if isinstance(o,dict) and str(o.get('label') or '').strip()]
        base_spec=str(specs.get(key) or '').strip()
        base=str(g.get('base_label') or '').strip() or _short_spec(key,base_spec) or base_spec
        if not base:
            base=next((str(o['label']).strip() for o in opts if o.get('default')), '') or (str(opts[0]['label']).strip() if opts else '')
        if not base: continue
        alts=[]
        for o in opts:
            lab=str(o['label']).strip()
            if lab.lower() in (base.lower(),base_spec.lower()) or any(a['label'].lower()==lab.lower() for a in alts): continue
            alts.append({'label':lab,'extra':int(o.get('price') or 0),'spec':_spec_for(key,base_spec,lab),'default':False})
        if not alts: continue
        items=[{'label':base,'extra':0,'spec':base_spec or base,'default':True}]+alts
        out.append({'key':key,'label':g.get('label') or key,'items':items})
    return out

def body_html(d):
    name=esc(d['name'])
    _cfg_groups=cfg_groups(d)
    sub=f' <i class="sr-only">— </i><span>{txt(d["subtitle"])}</span>' if d.get('subtitle') else ''
    note=f'\n      <p class="product__note">{txt(d["note"])}</p>' if d.get('note') else ''
    # Комплектующие: новый формат — объект {cpu: '…', gpu: '…', …} (из админки,
    # каждое поле — своя категория железа). Старый список [{label, value}] тоже читается.
    _SPEC_FIELDS=[('cpu','Процессор'),('gpu','Видеокарта'),('motherboard','Материнская плата'),
                  ('ram','Оперативная память'),('storage','Накопитель'),('psu','Блок питания'),
                  ('cooling','Охлаждение'),('case','Корпус')]
    def spec_rows(specs, descriptions):
        if isinstance(specs, dict):
            descs=descriptions if isinstance(descriptions, dict) else {}
            # Описание можно хранить рядом с деталью (cpu_desc) или в отдельном
            # объекте spec_descriptions — старые варианты тоже читаются.
            return [(label, specs.get(key), specs.get(key + '_desc') or descs.get(key), key)
                    for key, label in _SPEC_FIELDS if specs.get(key)]
        return [(x.get('label'), x.get('value'), x.get('description') or x.get('desc'), None)
                for x in specs or [] if x.get('label') and x.get('value')]
    def spec_desc(desc):
        desc=txt(desc) if desc else ''
        return f'<span class="spec-desc">{desc}</span>' if desc else ''
    def spec_attr(k):
        return f' data-spec="{k}"' if k else ''
    _sp=d.get('specs')
    if isinstance(_sp,dict):
        # строка характеристики = вариант по умолчанию из выбора комплектующих
        _sp=dict(_sp)
        for _g in _cfg_groups:
            _sp[_g['key']]=next(i['spec'] for i in _g['items'] if i['default'])
    specs='\n'.join(
        f'      <div><dt>{esc(l).rstrip(":")}:</dt><dd{spec_attr(k)}>{esc(v)}{spec_desc(desc)}</dd></div>'
        for l, v, desc, k in spec_rows(_sp, d.get('spec_descriptions'))
    )
    # Блок «О сборке»: короткое описание и видео; статья о сборке идёт после «Конфигурации»
    lead=f'\n        <p class="section__lead">{txt(d["lead"])}</p>' if d.get('lead') else ''
    about=about_html(d.get('about'))
    vid=video_html(d)
    text=lead
    # только вертикальное видео: на десктопе видео ставится вторым столбцом в блок «Конфигурация»
    vertical_only='video--vertical' in vid
    # страницы без видео и с горизонтальным видео — блок «Конфигурация» в две колонки
    # на всю ширину; только с вертикальным видео — плашки слева, видео справа
    spec_cols='' if vertical_only else ' section--spec--2col'
    flex_note=open('inner.flex-note.html',encoding='utf-8').read().rstrip()
    if vertical_only:
        # Вертикальное видео: «Описание сборки» живёт внутри блока «Конфигурация».
        # На десктопе оно стоит над заголовком (видео — вторым столбцом справа),
        # на мобильном CSS order поднимает видео наверх, и порядок получается:
        # видео → описание сборки → заголовок «Конфигурация».
        about_section=''
        lead_html=f'\n    <p class="section__lead spec__lead">{txt(d["lead"])}</p>' if d.get('lead') else ''
        spec_section=f'''  <section class="section section--spec wrap spec--video-v" aria-labelledby="spec-title">
{lead_html}    <h2 class="section__title" id="spec-title">Конфигурация</h2>
    <div class="spec__cols">
      <div class="spec__main">
    <dl class="spec-grid">
{specs}
    </dl>
{flex_note}
      </div>
      <div class="spec__video">
{vid}
      </div>
    </div>
  </section>'''
    else:
        if text or vid:
            has_v=' about--video-h' if vid else ''
            # видео стоит первым и прижато к галерее без верхнего отступа (как titan-r1);
            # без видео секция начинается с текста — с обычным отступом
            flush=' section--flush' if vid else ''
            text_html=f'\n      <div class="about__text">{lead}\n      </div>' if text else ''
            about_section=f'''  <section class="section section--about wrap{flush}" aria-label="О сборке">
    <div class="about{has_v}">{text_html}
{vid}
    </div>
  </section>'''
        else:
            about_section=''
        spec_section=f'''  <section class="section section--spec wrap{spec_cols}" aria-labelledby="spec-title">
    <h2 class="section__title" id="spec-title">Конфигурация</h2>
    <dl class="spec-grid">
{specs}
    </dl>
{flex_note}
  </section>'''
    about_text_section=(f'''  <section class="section section--about-text wrap" aria-label="Текст о сборке">
{about}
  </section>''' if about else '')
    faq_section=faq_html(d.get('faq'))
    _p_price = d['price']
    _p_show_from = d.get('show_from') is not False
    # Price source of truth: card in "Блоки на главной" (stock/cards), fallback to build json.
    _slug = d.get('slug') or ''
    # Цена на странице товара показывается только у компьютеров «В наличии»
    # (карточка в stock.json и не скрыта); у «выполненных работ» цены нет.
    _in_stock=False
    for _c in (_STK.get('cards', []) if isinstance(_STK, dict) else []):
        if str(_c.get('page') or '') == _slug:
            if _c.get('price_from') is not None:
                try: _p_price = int(_c['price_from'])
                except Exception: pass
            _p_show_from = _c.get('show_from') is not False
            if not _c.get('hide'): _in_stock=True
            break
    if not _in_stock:
        # цены нет в «В наличии» — берём из карточки «Последних проектов», но на странице не показываем
        for _c in _cards:
            if str(_c.get('page') or '') == _slug:
                if _c.get('price_from') is not None:
                    try: _p_price = int(_c['price_from'])
                    except Exception: pass
                _p_show_from = _c.get('show_from') is not False
                break
    _p_from='от&nbsp;' if _p_show_from else ''
    _price_html=('\n        <p class="product__label">Стоимость:</p>'
                 f'\n        <p class="product__price" data-base="{int(_p_price)}" data-prefix="{_p_from}">'+_p_from+money(_p_price)+'</p>' if _in_stock else '')
    # Выбор комплектующих над ценой (только для «В наличии»): к цене прибавляется доплата варианта
    _cfg_html=''
    if _in_stock and _cfg_groups:
        _cfg_parts=[]
        for g in _cfg_groups:
            _btns=[]
            for it in g['items']:
                _delta=it['extra']
                if it['default']: _hint='в базовой цене'
                elif _delta>0: _hint='+'+money(_delta)
                else: _hint='без доплаты'
                _is_d=it['default']
                _btns.append(f'<button class="cfg__opt" type="button" aria-pressed="{"true" if _is_d else "false"}" data-group="{esc(g["key"])}" data-spec="{esc(it["spec"])}" data-delta="{_delta}"><b>{esc(it["label"])}</b><small>{_hint}</small></button>')
            _cfg_parts.append(f'<div class="cfg__group"><p class="cfg__title">{esc(g["label"])}</p><div class="cfg__opts">{"".join(_btns)}</div></div>')
        _cfg_html='\n      <div class="cfg" aria-label="Выбор комплектующих">\n        '+'\n        '.join(_cfg_parts)+'\n      </div>'
    # с выбором комплектующих блок товара выравнивается по левому краю (как заголовок и галерея)
    _info_cls=' product__info--cfg' if _cfg_html else ''
    # без цены блок — только кнопка: 20px до неё, без «высокого экрана» надбавки
    _noprice='' if _in_stock else ' product__cost--noprice'
    return f"""<main>
  <section class="product wrap">
    <div class="product__gallery">
{gallery_html(d)}
    </div>

    <div class="product__info{_info_cls}">
      <h1>{name}{sub}</h1>{_cfg_html}
      <div class="product__cost{_noprice}">
        {_price_html}
        <a class="tf-ya-btn product__contact" href="{_JIVO_HREF}" data-contact-popup>Связаться</a>
      </div>
      {note}
    </div>
  </section>
{about_section}
{spec_section}
{about_text_section}
{faq_section}
{stock_section_html(d['slug'])}
</main>"""

src=open('page.body.html',encoding='utf-8').read()
header=src[:src.index('<main>')]
menu=src[src.index('<dialog'):]
def fill(x): return fill_text(x.replace('{{MENU_LINKS}}',menu_links_html(True)).replace('{{LOGO_ICON}}',logo_icon).replace('{{LOGO_WORD}}',logo_word).replace('{{MENU_LOGO_HREF}}','index.html').replace('{{SOCIALS}}',socials).replace('{{SOCIALS_MENU}}',socials.replace('mx-','mxm-')))
header_i=fill(header)
menu_i=fill(menu)
# файлы стилей/скриптов для внутренних страниц пишем заранее (см. блок в конце сборки)
_inner_js_full=_inner_js+_menu_js_part()
# артикулы уже занятых sku (для контроля уникальности микроразметки)
_SKU_SEEN={}

def page_html(d):
    slug=d['slug'].strip().strip('/')
    if not re.fullmatch(r'[a-z0-9][a-z0-9-]*',slug): raise SystemExit(f'Плохой адрес страницы: {slug!r} — только латиница, цифры и дефис')
    seo=d.get('seo') or {}
    name=d['name'].strip()
    title=esc(seo.get('title') or (f"{name} — {d['subtitle']}" if d.get('subtitle') else name))
    desc=esc(seo.get('description') or d.get('lead') or d.get('subtitle') or name)
    keywords=esc((seo.get('keywords') or '').strip())
    keywords_tag=f'\n<meta name="keywords" content="{keywords}">' if keywords else ''
    url=f'https://star-comp.ru/{slug}'
    photos=d.get('photos') or []
    og=og_image(photos[0]['image']) if photos else 'assets/og-home.jpg'
    # Микроразметка Product: полное название (подзаголовок + номер), артикул из номера,
    # состояние «новое»; сборка выполнена — такой же компьютер собирается под заказ (PreOrder)
    _sub=(d.get('subtitle') or '').strip()
    _full=(_sub[:1].upper()+_sub[1:]+' '+name) if _sub else name
    # Артикул: номер сборки из названия (№15826 → 15826), иначе модель из названия
    # (VERCEL V1 → VERCEL-V1). «1», «2» и т.п. из конца названия не годятся —
    # у разных товаров получается одинаковый артикул.
    _m=re.search(r'\d{4,}',name)
    _sku=_m.group(0) if _m else re.sub(r'\s+','-',name.replace('№','').strip().upper()) or slug
    if _sku in _SKU_SEEN and _SKU_SEEN[_sku]!=slug:
        print(f'ВНИМАНИЕ: артикул {_sku!r} уже у страницы {_SKU_SEEN[_sku]!r} — у {slug!r} заменяю на адрес')
        _sku=slug
    _SKU_SEEN[_sku]=slug
    ld={"@context":"https://schema.org","@type":"Product","name":_full,"description":(d.get('lead') or d.get('subtitle') or name),"image":f"https://star-comp.ru/{og}","sku":_sku,"itemCondition":"https://schema.org/NewCondition","brand":{"@type":"Brand","name":"STAR-COMP"},"offers":{"@type":"Offer","url":url,"price":str(int(d['price'])),"priceCurrency":"RUB","availability":"https://schema.org/PreOrder"}}
    return f"""<!doctype html>
<html lang="ru">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>{title}</title>
<meta name="description" content="{desc}">{keywords_tag}
<link rel="canonical" href="{url}">
<meta property="og:url" content="{url}">
<meta property="og:title" content="{title}">
<meta property="og:description" content="{esc(d.get('lead') or desc)}">
<meta property="og:type" content="product">
<meta property="og:locale" content="ru_RU">
<meta property="og:image" content="https://star-comp.ru/{og}">
<meta name="theme-color" content="#0a0a0c">
<link rel="icon" type="image/svg+xml" href="assets/favicon.svg">
<link rel="apple-touch-icon" href="assets/icon-192.png">
<script type="application/ld+json">{json.dumps(ld,ensure_ascii=False,separators=(',',':')).replace('</','<\\/')}</script>
<link rel="preload" href="assets/gilroy-semibold.woff2" as="font" type="font/woff2" crossorigin>
<link rel="preload" href="assets/gilroy-regular.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="assets/inner.css?v={_ver(_inner_css_full)}">
</head>
<body>
{header_i}
{body_html(d)}

{FOOTER_INNER}

{menu_i}
{CONTACT_POPUP}
<script src="assets/inner.js?v={_ver(_inner_js_full)}"></script>
</body>
</html>
"""

# Защита от публикации копий: две сборки с одним адресом (slug) не должны перезаписывать друг друга
_slugs={}
_dupes=[]
for f in sorted(glob.glob(os.path.join(ROOT,'content','builds','*.json'))):
    d=json.load(open(f,encoding='utf-8'))
    d.setdefault('slug',os.path.splitext(os.path.basename(f))[0])
    s=d['slug'].strip().strip('/')
    if s in _slugs:
        _dupes.append((s,os.path.basename(_slugs[s]),os.path.basename(f)))
    _slugs[s]=f
if _dupes:
    print('ОШИБКА: найдены сборки с одинаковым адресом (slug). Публикация заблокирована.')
    for s,a,b in _dupes:
        print(f'  адрес «{s}»: {a} и {b} — измените адрес у копии в админке')
    raise SystemExit(1)

for f in sorted(glob.glob(os.path.join(ROOT,'content','builds','*.json'))):
    d=json.load(open(f,encoding='utf-8'))
    d.setdefault('slug',os.path.splitext(os.path.basename(f))[0])
    out=inject_code(page_html(d))
    open(os.path.join(ROOT,d['slug']+'.html'),'w',encoding='utf-8').write(out)
    print('сборка',d['slug'],len(out))

# sitemap.xml: главная + SEO-клоны + все страницы сборок. Адреса без .html — ровно как в canonical.
from datetime import date as _date
_today=_date.today().isoformat()
def _lastmod(*paths):
    dates=[]
    for p in paths:
        try:
            dates.append(_date.fromtimestamp(os.path.getmtime(p)).isoformat())
        except OSError:
            pass
    return max(dates) if dates else _today

_common=[os.path.join(ROOT,'src','build.py'),os.path.join(ROOT,'src','page.body.html'),
         os.path.join(ROOT,'src','page.css'),os.path.join(ROOT,'src','page.js'),
         os.path.join(ROOT,'content','settings.json'),os.path.join(ROOT,'content','home.json'),
         os.path.join(ROOT,'content','cards.json'),os.path.join(ROOT,'content','stock.json')]
_home_last=_lastmod(*_common, os.path.join(ROOT,'content','faq.json'), os.path.join(ROOT,'content','perks.json'),
                    os.path.join(ROOT,'src','gifts.body.html'))
_url_dates=[('https://star-comp.ru', _home_last)]
for s in _SEO_SLUGS:
    _url_dates.append((f'https://star-comp.ru/{s}', _home_last))
for s in _EXTRA_STATIC_PAGES:
    _url_dates.append((f'https://star-comp.ru/{s}', _home_last))
for s in sorted(_slugs):
    _url_dates.append((f'https://star-comp.ru/{s}', _lastmod(os.path.join(ROOT,'content','builds',f'{s}.json'),
                                                             os.path.join(ROOT,'src','inner.css'), os.path.join(ROOT,'src','inner.js'))))
_url_dates.append(('https://star-comp.ru/faq', _lastmod(os.path.join(ROOT,'content','faq.json'),
                                                        os.path.join(ROOT,'src','build.py'))))
open(os.path.join(ROOT,'sitemap.xml'),'w',encoding='utf-8').write(
    '<?xml version="1.0" encoding="UTF-8"?>\n'
    '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
    +'\n'.join(f'  <url><loc>{u}</loc><lastmod>{d}</lastmod></url>' for u,d in _url_dates)
    +'\n</urlset>\n')
print('sitemap:',len(_url_dates),'адресов')

# robots.txt: закрываем служебные папки, указываем карту сайта
open(os.path.join(ROOT,'robots.txt'),'w',encoding='utf-8').write(
    'User-agent: *\n'
    'Disallow: /admin/\n'
    'Disallow: /content/\n'
    '\n'
    'Sitemap: https://star-comp.ru/sitemap.xml\n')
print('robots.txt: готово')

# ---------- feed.xml: товарный фид для Яндекс Директа («Компьютеры в наличии») ----------
# Формат YML по требованиям https://yandex.com/support/direct/feeds/requirements-yml.html
# Источник — content/stock.json: карточки со скрытым флагом «hide» не попадают в фид,
# новые карточки из админки подхватываются автоматически при каждой сборке.
# Ссылка фида для Директа: https://star-comp.ru/feed.xml
from datetime import datetime as _dt

_FEED_URL='https://star-comp.ru'

def _xesc(s):
    """Экранирование для XML (текст и значения атрибутов)."""
    return (str(s or '').replace('&','&amp;').replace('<','&lt;').replace('>','&gt;')
            .replace('"','&quot;').replace("'",'&apos;'))

def _xplain(s,limit=1000):
    """Чистый текст без HTML-тегов, обрезка по границе предложения."""
    t=re.sub(r'<[^>]+>',' ',str(s or ''))
    t=re.sub(r'\s+',' ',t).strip()
    if len(t)<=limit: return t
    cut=t[:limit]
    sp=cut.rfind(' ')
    if sp>limit*0.6: cut=cut[:sp]
    dot=cut.rfind('. ')
    if dot>limit*0.4: cut=cut[:dot+1]
    return cut

def _feed_type_prefix(subtitle):
    """typePrefix из подзаголовка: «игровой компьютер на Ryzen 5…» → «Игровой компьютер»."""
    m=re.search(r'^(.{0,60}?компьютер)\b',str(subtitle or ''),re.I)
    s=m.group(1).strip() if m else 'Компьютер'
    return s[:1].upper()+s[1:]

def _feed_id(slug):
    """id офера: короче полного slug, стабилен между сборками, до 100 знаков."""
    s=str(slug or '')
    s=re.sub(r'^(igrovoj-kompyuter-|rabochij-kompyuter-|kompyuter-|sborka-|sbornyij-|sborka\d+-)','',s)
    return (s[:100] or 'offer')

def _feed_pictures(paths):
    """До 5 ссылок на картинки ≥450px по стороне, в JPG — его принимают и Директ, и ВКонтакте
    (WebP ВК не поддерживает). JPG-нарезка создаётся вместе с WebP при первой сборке."""
    out=[]
    seen=set()
    for p in paths:
        try:
            stem,ws=derive(p,[240,640,1024,1600,2400],4/3)
        except Exception:
            continue
        cand=[w for w in ws if w>=450]
        if not cand: continue
        w=min(max(cand),1600)
        jpg=_asset_path(stem,f'-{w}.jpg')
        if not os.path.exists(jpg):
            _enc(_encode_jpg,os.path.join(ROOT,p.lstrip('/')),stem,w,4/3)
        url=f'{_FEED_URL}/assets/{stem}-{w}.jpg'
        if url not in seen:
            seen.add(url); out.append(url)
        if len(out)==5: break
    return out

_FEED_SPECS=[('cpu','Процессор'),('gpu','Видеокарта'),('motherboard','Материнская плата'),
             ('ram','Оперативная память'),('storage','Накопитель'),('psu','Блок питания'),
             ('cooling','Охлаждение'),('case','Корпус')]

def _feed_about(s,limit=300):
    """Краткий тезис из подробной статьи о сборке: первые одно-два предложения."""
    t=re.sub(r'<[^>]+>',' ',str(s or ''))
    t=re.sub(r'\s+',' ',t).strip()
    if len(t)<=limit: return t
    cut=t[:limit]
    ends=[m.end() for m in re.finditer(r'[.!?](?=\s)',cut)]
    if ends and ends[-1]>limit*0.4:
        return cut[:ends[-1]].strip()
    sp=cut.rfind(' ')
    return (cut[:sp].rstrip(' ,.-')+'…' if sp>limit*0.5 else cut+'…')

def _feed_offer(card,name_counts):
    """Один <offer> по карточке «Компьютеров в наличии» (None — карточку пропускаем).
    name_counts — счётчик названий сборок: id офера = название сборки, а при
    повторяющихся названиях (копии) — короткий id из ссылки."""
    slug=(card.get('page') or '').replace('.html','').strip('/')
    if not slug: return None
    b=load_content(f'builds/{slug}.json',{})
    price=card.get('price_from')
    if price is None:
        price=b.get('price') if isinstance(b,dict) else None
    try:
        price=float(price)
    except (TypeError,ValueError):
        return None
    if price<=0: return None
    name=str(b.get('name') or card.get('name') or '').strip() if isinstance(b,dict) else str(card.get('name') or '').strip()
    if not name: return None
    subtitle=str(b.get('subtitle') or '').strip() if isinstance(b,dict) else ''
    model=name
    # артикул = название сборки (VERCEL V1); id офера — то же самое, если названия уникальны
    offer_id=name if name_counts.get(name,0)==1 else _feed_id(slug)
    # картинки: фото галереи сборки, если их нет — картинка карточки
    if isinstance(b,dict) and b.get('photos'):
        pics=_feed_pictures([p.get('image') for p in b['photos'] if isinstance(p,dict) and p.get('image')])
    else:
        img=card.get('image')
        pics=_feed_pictures([img.get('path') if isinstance(img,dict) else img])
    if not pics: return None
    # описание: лид со страницы товара (абзац) + конфигурация построчно +
    # краткий тезис из подробной статьи о сборке; переносы строк сохраняются
    specs=b.get('specs') if isinstance(b,dict) else None
    specs=specs if isinstance(specs,dict) else (card.get('specs') or {})
    desc=[]
    lead=_xplain(b.get('lead') if isinstance(b,dict) else '',420)
    if lead: desc.append(lead)
    _cfg=[f'{label}: {str(specs.get(key) or "").strip()}' for key,label in _FEED_SPECS if str(specs.get(key) or '').strip()]
    if _cfg: desc.append('Конфигурация:\n'+'\n'.join(_cfg))
    about=_feed_about(b.get('about') if isinstance(b,dict) else '',300)
    if about: desc.append(about)
    desc.append('Гарантия на весь компьютер по договору.')
    desc='\n\n'.join(desc)
    # параметры товара — для фильтров и автогенерации текстов
    params='\n'.join(f'        <param name="{_xesc(label)}">{_xesc(str(specs.get(key) or "").strip())}</param>'
                     for key,label in _FEED_SPECS if str(specs.get(key) or '').strip())
    # характеристики для Товарной галереи (до 10, имя ≤26 символов)
    properties='\n'.join(f'        <property name="{_xesc(label)}">{_xesc(str(specs.get(key) or "").strip())}</property>'
                         for key,label in _FEED_SPECS if str(specs.get(key) or '').strip())
    # oldprice: +20% к текущей цене — Директ покажет в объявлении скидку 20%
    # (Яндекс отражает скидку при разнице от 5%).
    oldprice=f'\n        <oldprice>{price*1.2:.2f}</oldprice>'
    # видео: Директ принимает в фиде только прямые MP4 (5–45 с, до 100 МБ).
    # Поток Kinescope и его оригиналы (200–350 МБ, длиннее 45 с) робот отбрасывает,
    # поэтому берём ссылку из поля «MP4 для рекламного фида» в админке, когда она заполнена.
    video_el=''
    if isinstance(b,dict):
        _v=b.get('video')
        if isinstance(_v,dict):
            _mp4=str(_v.get('mp4') or '').strip()
            if _mp4[:8].lower()=='https://':
                video_el=f'\n        <video>{_xesc(_mp4)}</video>'
    return f'''      <offer id="{_xesc(offer_id)}" available="true">
        <url>{_xesc(f'{_FEED_URL}/{slug}')}</url>
        <price>{price:.2f}</price>{oldprice}
        <count>1</count>
        <currencyId>RUB</currencyId>
        <categoryId>1</categoryId>
{chr(10).join(f'        <picture>{_xesc(p)}</picture>' for p in pics)}
        <typePrefix>{_xesc(_feed_type_prefix(subtitle))}</typePrefix>
        <vendor>STAR-COMP</vendor>
        <model>{_xesc(model)}</model>
        <vendorCode>{_xesc(name)}</vendorCode>
        <name>{_xesc(f'{name} — {subtitle}' if subtitle else name)}</name>
        <description>{_xesc(desc)}</description>
        <sales_notes>Оплата после проверки при получении</sales_notes>
        <store>true</store>
        <pickup>true</pickup>
        <delivery>true</delivery>
        <manufacturer_warranty>true</manufacturer_warranty>{video_el}
{params}
{properties}
      </offer>'''

# Артикул = название сборки: считаем повторы названий (копии) заранее
_feed_name_counts={}
for _card in (_STK.get('cards') or []):
    if _card.get('hide'): continue
    _slug=(_card.get('page') or '').replace('.html','').strip('/')
    _b=load_content(f'builds/{_slug}.json',{}) if _slug else {}
    _n=str((_b.get('name') if isinstance(_b,dict) else '') or _card.get('name') or '').strip()
    if _n: _feed_name_counts[_n]=_feed_name_counts.get(_n,0)+1
_feed_offers=[]
for _card in (_STK.get('cards') or []):
    if _card.get('hide'): continue
    _o=_feed_offer(_card,_feed_name_counts)
    if _o: _feed_offers.append(_o)
_feed_date=_dt.now().strftime('%Y-%m-%d %H:%M')
open(os.path.join(ROOT,'feed.xml'),'w',encoding='utf-8').write(
    '<?xml version="1.0" encoding="UTF-8"?>\n'
    f'<yml_catalog date="{_feed_date}">\n'
    '  <shop>\n'
    '    <name>STAR-COMP</name>\n'
    '    <company>STAR-COMP</company>\n'
    f'    <url>{_FEED_URL}/</url>\n'
    '    <currencies><currency id="RUR" rate="1"/></currencies>\n'
    '    <categories><category id="1">Компьютеры в наличии</category></categories>\n'
    '    <offers>\n'
    +'\n'.join(_feed_offers)+'\n'
    '    </offers>\n'
    '  </shop>\n'
    '</yml_catalog>\n')
print('feed.xml:',len(_feed_offers),'оферов')

# ---------- внешние стили и скрипты в assets/ (кэшируются между страницами) ----------
open(os.path.join(ROOT,'assets','style.css'),'w',encoding='utf-8').write(_css)
open(os.path.join(ROOT,'assets','page.js'),'w',encoding='utf-8').write(_js)
open(os.path.join(ROOT,'assets','inner.css'),'w',encoding='utf-8').write(_inner_css_full)
open(os.path.join(ROOT,'assets','inner.js'),'w',encoding='utf-8').write(_inner_js_full)
open(os.path.join(ROOT,'assets','test.css'),'w',encoding='utf-8').write(_test_css)
print('стили/скрипты: assets/style.css, page.js, inner.css, inner.js, test.css (версии — хэши содержимого)')

# ---------- чистка assets: удаляем файлы, на которые не ссылается ни одна страница ----------
# Сначала дописываем отложенную нарезку фото (пул потоков) — чистка видит готовые файлы.
_run_enc_queue()
# Сюда попадают дубли после переименования фото и нарезки, потерявшие актуальность.
_STATIC={'favicon.svg','icon-192.png','og-home.jpg','gilroy-regular.woff2','gilroy-semibold.woff2',

         'style.css','page.js','inner.css','inner.js','blocktest.css','test.css',
         # фото перенесённых блоков лежат в CSS, поэтому в HTML они не встречаются
         'tilda-blocks/tilda-blocks_1-960.webp','tilda-blocks/tilda-blocks_1-960.avif',
         'tilda-blocks/tilda-blocks_2-380.webp','tilda-blocks/tilda-blocks_2-380.avif',
         # готовые файлы, которые сборщик не создаёт: фото первого экрана и аватарки отзывов
         'hero-600.avif','hero-800.avif','hero-1000.avif','hero-600.webp','hero-800.webp','hero-1000.webp'}
for _ava in ('ava-1','ava-2','ava-3','ava-4','ava-5'):
    _STATIC.add(f'footer/{_ava}.webp')
_build_start=time.time()
_referenced=set()
for _page in glob.glob(os.path.join(ROOT,'*.html'))+glob.glob(os.path.join(ROOT,'.preview','*.html')):
    _referenced.update(re.findall(r'assets/[A-Za-z0-9._\-/]+',open(_page,encoding='utf-8').read()))
_used={p[len('assets/'):].rstrip('\'",) ') for p in _referenced}
_assets_dir=os.path.join(ROOT,'assets')
_removed=0; _freed=0
for _dirpath,_dirs,_files in os.walk(_assets_dir,topdown=False):
    for _fn in _files:
        _rel=os.path.relpath(os.path.join(_dirpath,_fn),_assets_dir).replace('\\','/')
        _p=os.path.join(_dirpath,_fn)
        # страховка от параллельных сборок: не трогаем файлы, обновлённые после старта сборки
        if os.path.getmtime(_p)>_build_start: continue
        # обложки видео лежат для фида и будущих роликов, удалять нельзя
        if _rel.startswith('video-poster/'): continue
        # JPG-нарезки для фида (Директ/ВКонтакте) не трогаем
        if re.search(r'-\d{3,4}\.jpg$',_rel): continue
        if _rel in _STATIC or _rel in _used: continue
        _freed+=os.path.getsize(_p); os.remove(_p); _removed+=1
    if not os.listdir(_dirpath) and _dirpath!=_assets_dir: os.rmdir(_dirpath)
print('чистка assets: удалено',_removed,'файлов,',round(_freed/1048576,1),'МБ')
