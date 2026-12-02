/* Поле «Текст с форматированием» для Sveltia CMS.
 *
 * Панель инструментов над полем: жирный, курсив, подчёркивание, зачёркивание,
 * размер шрифта, цвет, заголовки, списки, цитата, выравнивание, ссылка, фото,
 * таблица, разделитель, отмена/повтор и сброс форматирования.
 *
 * Значение хранится как HTML-строка. Сборщик (src/build.py) пропускает её через
 * безопасный список тегов, а картинки из content/photos сам нарезает в assets/.
 *
 * Технически редактор — обычный contenteditable: так он работает в любом месте
 * админки и не зависит от внутреннего редактора Sveltia. Кнопки используют
 * document.execCommand (его всё ещё поддерживают Chrome/Edge/Safari).
 */
(function () {
  var React = window.CMS && window.CMS.React;
  var html = window.html;

  if (!React || !html) {
    console.error('Sveltia CMS: не найден window.CMS.React или window.html — поле «Текст с форматированием» не зарегистрировано');
    return;
  }

  var useRef = React.useRef;
  var useEffect = React.useEffect;
  var useState = React.useState;

  var FONT_SIZES = [
    { value: '', label: 'Обычный' },
    { value: '14px', label: '14' },
    { value: '16px', label: '16' },
    { value: '18px', label: '18' },
    { value: '20px', label: '20' },
    { value: '24px', label: '24' },
    { value: '28px', label: '28' },
    { value: '32px', label: '32' },
    { value: '40px', label: '40' },
  ];

  /* ---------- маленькие помощники ---------- */

  var escapeHtml = function (s) {
    return String(s == null ? '' : s)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;');
  };

  var escapeAttr = function (s) {
    return escapeHtml(s).replace(/'/g, '&#39;');
  };

  var looksLikeHtml = function (s) {
    return /<(?:p|div|br|h[1-6]|ul|ol|li|blockquote|table|figure|img|strong|b|em|i|u|s|a|span)\b/i.test(String(s || ''));
  };

  /* Старый обычный текст показываем в редакторе как абзацы */
  var toEditorHtml = function (value) {
    var v = String(value == null ? '' : value);
    if (!v) return '';
    if (looksLikeHtml(v)) return v;
    return v.split(/\n{2,}/).map(function (part) {
      return '<p>' + escapeHtml(part).replace(/\n/g, '<br>') + '</p>';
    }).join('');
  };

  var isEditorEmpty = function (el) {
    if (!el) return true;
    if (el.querySelector('img, table, hr, iframe, video')) return false;
    return !String(el.textContent || '').replace(/\u200b/g, '').trim();
  };

  /* ---------- стили админки (один раз на страницу) ---------- */

  if (!document.getElementById('rt-field-style')) {
    var style = document.createElement('style');
    style.id = 'rt-field-style';
    style.textContent = [
      '.rt-wrap{display:flex;flex-direction:column;gap:8px}',
      '.rt-toolbar{display:flex;flex-wrap:wrap;align-items:center;gap:4px;padding:6px;border:1px solid rgba(255,255,255,.18);border-bottom:0;border-radius:9px 9px 0 0;background:#151517}',
      '.rt-btn{display:inline-flex;align-items:center;justify-content:center;min-width:30px;height:30px;padding:0 8px;border:1px solid transparent;border-radius:6px;background:transparent;color:#e6e6e8;font:600 13px/1 system-ui,-apple-system,Segoe UI,sans-serif;cursor:pointer}',
      '.rt-btn:hover{background:#29292e;border-color:rgba(255,255,255,.12)}',
      '.rt-btn:active{background:#34343a}',
      '.rt-btn--wide{font-weight:500;font-size:12px}',
      '.rt-sep{width:1px;height:20px;margin:0 3px;background:rgba(255,255,255,.16)}',
      '.rt-select,.rt-color{height:30px;border:1px solid rgba(255,255,255,.18);border-radius:6px;background:#0d0d0f;color:#e6e6e8;font:500 12px system-ui,-apple-system,Segoe UI,sans-serif}',
      '.rt-select{padding:0 6px}',
      '.rt-color{width:34px;padding:2px}',
      /* Оформление в редакторе = оформление статьи на сайте (.seo-text--rich в src/inner.css):
         базовый текст 18px/1.6 серый, H2 24px, H3 18px, вес 600 — чтобы набранный текст
         без ручных настроек выглядел на любой странице сборки одинаково */
      '.rt-editor{min-height:260px;max-height:70vh;overflow:auto;padding:16px 18px;border:1px solid rgba(255,255,255,.18);border-radius:0 0 9px 9px;background:#0c0c0e;color:#808080;font:400 18px/1.6 system-ui,-apple-system,Segoe UI,sans-serif;outline:none}',
      '.rt-editor:focus{border-color:#00d9ff;box-shadow:0 0 0 1px #00d9ff inset}',
      '.rt-editor:empty:before{content:"Начните печатать…";color:#777}',
      '.rt-editor p,.rt-editor div{margin:0 0 .9em;color:inherit;font-size:inherit;line-height:inherit}',
      '.rt-editor h2{font-size:24px;font-weight:600;line-height:1.25;color:#f2f2f7;margin:1.4em 0 .55em}',
      '.rt-editor h3{font-size:18px;font-weight:600;line-height:1.25;color:#f2f2f7;margin:1.4em 0 .55em}',
      '.rt-editor h4,.rt-editor h5,.rt-editor h6{font-size:16px;font-weight:600;line-height:1.35;color:#f2f2f7;margin:1em 0 .45em}',
      '.rt-editor strong,.rt-editor b{font-weight:600;color:#f2f2f7}',
      '.rt-editor ul,.rt-editor ol{margin:.9em 0 1em;padding-left:1.35em}',
      '.rt-editor ul{list-style:disc}',
      '.rt-editor ol{list-style:decimal}',
      '.rt-editor li{margin:.3em 0;padding-left:.15em}',
      '.rt-editor blockquote{margin:1.25em 0;padding:.75em 1.1em;border-left:3px solid #00d9ff;background:#101014;color:#808080}',
      '.rt-editor a{color:#00d9ff;text-decoration:underline;text-underline-offset:.2em}',
      '.rt-editor img{display:block;max-width:100%;height:auto;margin:1.5rem auto;border:1px solid rgba(242,242,247,.1);border-radius:.875rem;background:#0a0a0c}',
      '.rt-editor table{width:100%;border-collapse:collapse;margin:1.5rem 0;font-size:16px;line-height:1.4}',
      '.rt-editor th,.rt-editor td{border:1px solid rgba(242,242,247,.1);padding:.55rem .75rem;text-align:left;vertical-align:top}',
      '.rt-editor th{background:#151517;color:#f2f2f7;font-weight:600}',
      '.rt-editor hr{border:0;border-top:1px solid rgba(242,242,247,.1);margin:1.75rem 0}',
      '.rt-editor code{padding:.1em .35em;border-radius:.25rem;background:#151517;color:#f2f2f7;font-size:.92em}',
      '.rt-hint{margin:0;font-size:12px;line-height:1.45;opacity:.7}',
    ].join('\n');
    document.head.appendChild(style);
  }

  /* ---------- поле ---------- */

  var RichTextControl = function (props) {
    var editorRef = useRef(null);
    var savedRangeRef = useRef(null);
    var lastValueRef = useRef(null);
    var lastEmittedRef = useRef(null);
    var sizeRef = useRef('');
    var sizeState = useState('');
    var size = sizeState[0];
    var setSize = sizeState[1];
    var colorState = useState('#808080');
    var color = colorState[0];
    var setColor = colorState[1];

    var editable = props.disabled !== true && props.readonly !== true;

    /* Картинка из content/photos в медиатеке получает адрес через GitHub API,
       а не через сайт. Показываем его в редакторе, а в JSON сохраняем исходный
       путь: сборщик сам нарежет фото в assets/ и подставит правильные ссылки. */
    var LOCAL_PHOTO = /^\/?content\/photos\//i;

    var previewSrc = function (path) {
      var p = String(path || '');
      if (!LOCAL_PHOTO.test(p)) return p;
      try {
        var asset = props.getAsset ? props.getAsset(p.replace(/^\//, '')) : null;
        if (asset && asset.url) return asset.url;
      } catch (e) {}
      return p;
    };

    var hydrate = function (root) {
      if (!root) return;
      var imgs = root.querySelectorAll('img[src]');
      for (var i = 0; i < imgs.length; i++) {
        var img = imgs[i];
        var original = img.getAttribute('data-rt-src') || img.getAttribute('src');
        if (!LOCAL_PHOTO.test(original)) continue;
        img.setAttribute('data-rt-src', original);
        img.setAttribute('src', previewSrc(original));
      }
    };

    var dehydrate = function () {
      var el = editorRef.current;
      if (!el) return '';
      var clone = el.cloneNode(true);
      var imgs = clone.querySelectorAll('img[data-rt-src]');
      for (var i = 0; i < imgs.length; i++) {
        imgs[i].setAttribute('src', imgs[i].getAttribute('data-rt-src'));
        imgs[i].removeAttribute('data-rt-src');
      }
      return isEditorEmpty(clone) ? '' : clone.innerHTML;
    };

    useEffect(function () {
      var el = editorRef.current;
      if (!el) return;
      var value = String(props.value == null ? '' : props.value);
      if (value === lastEmittedRef.current) return;
      var display = toEditorHtml(value);
      if (display !== lastValueRef.current) {
        el.innerHTML = display;
        hydrate(el);
        lastValueRef.current = display;
      }
    }, [props.value]);

    var getRange = function () {
      var sel = window.getSelection();
      if (!sel || !sel.rangeCount) return null;
      var range = sel.getRangeAt(0);
      var el = editorRef.current;
      if (!el || !el.contains(range.commonAncestorContainer)) return null;
      return range.cloneRange();
    };

    var saveRange = function () {
      var range = getRange();
      if (range) savedRangeRef.current = range;
    };

    var restoreRange = function () {
      var el = editorRef.current;
      if (!el) return;
      var sel = window.getSelection();
      sel.removeAllRanges();
      var range = savedRangeRef.current;
      if (range && el.contains(range.commonAncestorContainer)) {
        sel.addRange(range);
      } else {
        var end = document.createRange();
        end.selectNodeContents(el);
        end.collapse(false);
        sel.addRange(end);
      }
    };

    var emit = function () {
      var el = editorRef.current;
      if (!el) return;
      var value = dehydrate();
      lastValueRef.current = value;
      lastEmittedRef.current = value;
      props.onChange(value);
    };

    /* Превращаем <font size="7"> в <span style="font-size:..."> */
    var normalizeFonts = function (px, clear) {
      var el = editorRef.current;
      if (!el) return;
      var fonts = el.querySelectorAll('font[size]');
      for (var i = 0; i < fonts.length; i++) {
        var font = fonts[i];
        var code = font.getAttribute('size');
        var target = '';
        if (clear) {
          if (code === '3') target = 'clear';
        } else if (code === '7') {
          target = px || '1rem';
        }
        if (!target) continue;

        if (target === 'clear') {
          var withSize = font.querySelectorAll('[style*="font-size"]');
          for (var j = 0; j < withSize.length; j++) withSize[j].style.fontSize = '';
          var nestedFonts = font.querySelectorAll('font[size]');
          for (var k = 0; k < nestedFonts.length; k++) nestedFonts[k].removeAttribute('size');
        } else {
          var span = document.createElement('span');
          span.style.fontSize = target;
          while (font.firstChild) span.appendChild(font.firstChild);
          font.parentNode.replaceChild(span, font);
          continue;
        }

        var holder = document.createElement('span');
        while (font.firstChild) holder.appendChild(font.firstChild);
        font.parentNode.replaceChild(holder, font);
        while (holder.firstChild) holder.parentNode.insertBefore(holder.firstChild, holder);
        holder.remove();
      }
    };

    var run = function (command, value, css) {
      var el = editorRef.current;
      if (!el || !editable) return;
      el.focus();
      restoreRange();
      try { document.execCommand('styleWithCSS', false, !!css); } catch (e) {}
      try { document.execCommand(command, false, value == null ? null : value); } catch (e) {}
      saveRange();
      emit();
    };

    var applySize = function (value) {
      var el = editorRef.current;
      if (!el || !editable) return;
      el.focus();
      restoreRange();
      var sel = window.getSelection();
      var collapsed = !sel || !sel.rangeCount || sel.isCollapsed;
      sizeRef.current = value;
      try { document.execCommand('styleWithCSS', false, false); } catch (e) {}
      if (value) {
        try { document.execCommand('fontSize', false, '7'); } catch (e) {}
        normalizeFonts(value, false);
      } else if (!collapsed) {
        /* «Обычный» для выделенного текста: 1rem перекрывает прежний размер */
        try { document.execCommand('fontSize', false, '7'); } catch (e) {}
        normalizeFonts('1rem', false);
      } else {
        /* курсор без выделения: возвращаем обычный размер для дальнейшего набора */
        try { document.execCommand('fontSize', false, '3'); } catch (e) {}
        normalizeFonts('', true);
      }
      saveRange();
      emit();
    };

    var insertHtml = function (markup) {
      var el = editorRef.current;
      if (!el || !editable) return;
      el.focus();
      restoreRange();
      try { document.execCommand('insertHTML', false, markup); } catch (e) {}
      hydrate(el);
      saveRange();
      emit();
    };

    var pickImage = function () {
      if (!editable) return;
      saveRange();
      var done = function (picked) {
        if (!picked || !picked.value) return;
        var alt = '';
        try { alt = window.prompt('Короткое описание фото (для поисковиков и незрячих)', '') || ''; } catch (e) {}
        insertHtml('<img src="' + escapeAttr(picked.value) + '" alt="' + escapeAttr(alt) + '">');
      };
      if (typeof props.pickFile === 'function') {
        Promise.resolve(props.pickFile({ kind: 'image' })).then(done).catch(function () {});
      } else {
        var url = '';
        try { url = window.prompt('Адрес картинки', 'https://') || ''; } catch (e) {}
        if (url) done({ value: url });
      }
    };

    var addLink = function () {
      var url = '';
      try { url = window.prompt('Адрес ссылки', 'https://') || ''; } catch (e) {}
      if (!url) return;
      if (!/^(https?:|mailto:|tel:|\/|#)/i.test(url)) url = 'https://' + url;
      run('createLink', url);
      var el = editorRef.current;
      if (!el) return;
      var links = el.querySelectorAll('a[href]');
      for (var i = 0; i < links.length; i++) {
        if (/^https?:/i.test(links[i].getAttribute('href') || '')) {
          links[i].setAttribute('target', '_blank');
          links[i].setAttribute('rel', 'noopener noreferrer');
        }
      }
      emit();
    };

    var addTable = function () {
      insertHtml(
        '<table><thead><tr><th>Заголовок</th><th>Заголовок</th></tr></thead>' +
        '<tbody><tr><td>Текст</td><td>Текст</td></tr><tr><td>Текст</td><td>Текст</td></tr></tbody></table><p><br></p>'
      );
    };

    var onInput = function () {
      emit();
    };

    var onBlur = function () {
      normalizeFonts(sizeRef.current, false);
      emit();
    };

    var onPaste = function (event) {
      var items = event.clipboardData && event.clipboardData.items;
      if (!items) return;
      for (var i = 0; i < items.length; i++) {
        if (items[i].type && items[i].type.indexOf('image/') === 0) {
          event.preventDefault();
          window.alert('Чтобы вставить фото, нажмите кнопку «Фото» на панели — оно загрузится в медиатеку.');
          return;
        }
      }
    };

    var keepSelection = function (event) { event.preventDefault(); };
    var saveBeforeMenu = function () { saveRange(); };

    var btn = function (title, label, onClick, extraClass, style) {
      return html`<button
        type="button"
        className=${'rt-btn' + (extraClass ? ' ' + extraClass : '')}
        title=${title}
        style=${style || null}
        onMouseDown=${keepSelection}
        onClick=${onClick}
      >${label}</button>`;
    };

    var sep = function () { return html`<span className="rt-sep" aria-hidden="true"></span>`; };

    return html`
      <div className=${props.classNameWrapper} style=${{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
        <div className="rt-toolbar" role="toolbar" aria-label="Форматирование текста">
          <select
            className="rt-select"
            title="Размер шрифта"
            value=${size}
            onMouseDown=${saveBeforeMenu}
            onChange=${function (e) { var v = e.currentTarget.value; setSize(v); applySize(v); }}
          >
            ${FONT_SIZES.map(function (item) {
              return html`<option value=${item.value}>${item.label}</option>`;
            })}
          </select>
          <input
            className="rt-color"
            type="color"
            title="Цвет текста"
            value=${color}
            onMouseDown=${saveBeforeMenu}
            onChange=${function (e) { var v = e.currentTarget.value; setColor(v); run('foreColor', v, true); }}
          />
          ${sep()}
          ${btn('Жирный (Ctrl+B)', 'B', function () { run('bold'); }, '', { fontWeight: '700' })}
          ${btn('Курсив (Ctrl+I)', 'I', function () { run('italic'); }, '', { fontStyle: 'italic' })}
          ${btn('Подчёркнутый (Ctrl+U)', 'U', function () { run('underline'); }, '', { textDecoration: 'underline' })}
          ${btn('Зачёркнутый', 'S', function () { run('strikeThrough'); }, '', { textDecoration: 'line-through' })}
          ${sep()}
          ${btn('Заголовок 2', 'H2', function () { run('formatBlock', 'h2'); })}
          ${btn('Заголовок 3', 'H3', function () { run('formatBlock', 'h3'); })}
          ${btn('Обычный абзац', '¶', function () { run('formatBlock', 'p'); })}
          ${sep()}
          ${btn('Маркированный список', '• Список', function () { run('insertUnorderedList'); }, 'rt-btn--wide')}
          ${btn('Нумерованный список', '1. Список', function () { run('insertOrderedList'); }, 'rt-btn--wide')}
          ${btn('Цитата', 'Цитата', function () { run('formatBlock', 'blockquote'); }, 'rt-btn--wide')}
          ${sep()}
          ${btn('Выровнять по левому краю', '⟸', function () { run('justifyLeft', null, true); })}
          ${btn('Выровнять по центру', '↔', function () { run('justifyCenter', null, true); })}
          ${btn('Выровнять по правому краю', '⟹', function () { run('justifyRight', null, true); })}
          ${sep()}
          ${btn('Вставить ссылку', 'Ссылка', addLink, 'rt-btn--wide')}
          ${btn('Вставить фото из медиатеки', 'Фото', pickImage, 'rt-btn--wide')}
          ${btn('Вставить таблицу', 'Таблица', addTable, 'rt-btn--wide')}
          ${btn('Разделитель', '—', function () { run('insertHorizontalRule'); })}
          ${sep()}
          ${btn('Отменить (Ctrl+Z)', '↶', function () { run('undo'); })}
          ${btn('Повторить (Ctrl+Y)', '↷', function () { run('redo'); })}
          ${btn('Убрать форматирование', 'Сброс', function () { run('removeFormat'); }, 'rt-btn--wide')}
        </div>
        <div
          ref=${editorRef}
          className="rt-editor"
          contentEditable=${editable}
          suppressContentEditableWarning
          role="textbox"
          aria-multiline="true"
          aria-label="Текст о сборке"
          onInput=${onInput}
          onBlur=${onBlur}
          onPaste=${onPaste}
          onKeyUp=${saveRange}
          onMouseUp=${saveRange}
          onFocus=${saveRange}
        ></div>
        <p className="rt-hint">
          Обычный текст уже оформлен как на сайте: 18px, заголовки H2/H3, серый цвет — так статья будет выглядеть одинаково на любой сборке. Выделяйте текст и жмите кнопки только там, где нужен особый акцент. Фото — кнопка «Фото», оно загрузится в медиатеку и оптимизируется при сборке.
        </p>
      </div>
    `;
  };

  CMS.registerFieldType({
    name: 'richText',
    controlComponent: RichTextControl,
  });
})();
