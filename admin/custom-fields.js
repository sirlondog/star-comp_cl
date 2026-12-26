/* Поле «фото с точкой фокуса и увеличением» для Sveltia CMS.
 *
 * Как пользоваться: выбрать файл кнопкой ниже, затем кликнуть по большому превью —
 * там поставится точка фокуса (кружок), ползунком «Увеличение» приблизить фото.
 * Переключателем «Точка: Десктоп / Телефон» можно задать отдельную точку
 * центрирования для мобильной версии: голубая рамка — кадр десктопа,
 * розовая — кадр телефона. Сборщик (focal_derive в src/build.py) вырезает ровно эти области.
 *
 * Зарегистрированы два типа поля:
 *   imageFocal     — десктоп и телефон: вертикальный кадр 3/4 (карточки сборок);
 *   imageFocalWide — десктоп: горизонтальный кадр 16/9, телефон: вертикальный 3/4
 *                    («Рабочее место под ключ»);
 *   imageFocalHero — вертикальный кадр 9/16 на всех экранах (обложка видео в «Главном блоке»).
 *
 * Значение хранится как объект: { "path": "…", "x": 50, "y": 50, "zoom": 1,
 * "mx": null, "my": null }, где x/y — точка десктопа, mx/my — телефона
 * (в процентах от исходного фото, 50/50 — центр; если mx/my не заданы,
 * телефон использует точку десктопа), zoom — увеличение (1 — без увеличения,
 * 2 — видна половина ширины фото, максимум 4).
 * Старые форматы (строка-путь или объект без zoom) тоже читаются.
 */
(function () {
  var React = window.CMS && window.CMS.React;
  var html = window.html;

  if (!React || !html) {
    console.error('Sveltia CMS: не найден window.CMS.React или window.html — поля «фото с фокусом» не зарегистрированы');
    return;
  }

  var clamp = function (n, min, max) { return Math.min(Math.max(n, min), max); };
  var numRatio = function (s) { var p = String(s).split('/'); return p.length === 2 ? (+p[0]) / (+p[1]) : 1; };

  /* Старое значение (строка) приводим к объекту; mx/my — точка телефона */
  var normalize = function (value) {
    if (typeof value === 'string') { return { path: value, x: 50, y: 50, zoom: 1, mx: null, my: null }; }
    if (value && typeof value === 'object' && value.path) {
      return {
        path: value.path,
        x: value.x == null ? 50 : value.x,
        y: value.y == null ? 50 : value.y,
        zoom: Number(value.zoom) || 1,
        mx: value.mx == null ? null : clamp(value.mx, 0, 100),
        my: value.my == null ? null : clamp(value.my, 0, 100),
      };
    }
    return null;
  };

  /* Видимая область в долях фото — та же формула, что в focal_derive (src/build.py) */
  var cropFor = function (size, px, py, zoom, ratio) {
    var cw = Math.min(size.w, size.h * ratio) / zoom;
    var ch = cw / ratio;
    var left = clamp(px / 100 * size.w - cw / 2, 0, size.w - cw);
    var top = clamp(py / 100 * size.h - ch / 2, 0, size.h - ch);
    return { l: left / size.w, t: top / size.h, w: cw / size.w, h: ch / size.h };
  };

  /* ratioDesk/ratioMob — строки вида '3/4' или '16/9': пропорции кадра
     десктопа и телефона; используются и в превью, и в рамке на большом фото */
  var makeFocalControl = function (ratioDeskStr, ratioMobStr) {
    var RD = numRatio(ratioDeskStr);
    var RM = numRatio(ratioMobStr);

    var FocalControl = function (props) {
      var value = normalize(props.value);
      var path = value ? value.path : '';
      var x = value ? clamp(value.x, 0, 100) : 50;
      var y = value ? clamp(value.y, 0, 100) : 50;
      var zoom = value ? clamp(value.zoom, 1, 4) : 1;
      var mx = value ? value.mx : null;
      var my = value ? value.my : null;
      var hasMobile = path && mx != null && my != null;

      /* Какая точка сейчас редактируется */
      var modeState = React.useState('desktop');
      var mode = modeState[0];
      var setMode = modeState[1];
      var px = (mode === 'mobile' && hasMobile) ? mx : x;
      var py = (mode === 'mobile' && hasMobile) ? my : y;

      /* Размер исходного фото в пикселях — нужен, чтобы показать кадр точно как у сборщика */
      var sizeState = React.useState(null);
      var size = sizeState[0];
      var onImgLoad = function (event) {
        var img = event.currentTarget;
        if (img.naturalWidth && (!size || size.src !== img.src)) {
          sizeState[1]({ src: img.src, w: img.naturalWidth, h: img.naturalHeight });
        }
      };

      var crop = size ? cropFor(size, px, py, zoom, mode === 'mobile' ? RM : RD) : null;
      var cropDesk = size ? cropFor(size, x, y, zoom, RD) : null;
      var cropMob = (size && hasMobile) ? cropFor(size, mx, my, zoom, RM) : null;

      var asset = path && props.getAsset ? props.getAsset(path) : null;
      var src = asset && asset.url ? asset.url : path;

      /* Единая отправка значения: mx/my не теряются при правке других полей */
      var emit = function (patch) {
        props.onChange(Object.assign({ path: path, x: x, y: y, zoom: Math.round(clamp(zoom, 1, 4) * 10) / 10, mx: mx, my: my }, patch || {}));
      };

      /* Клик по полному превью: позиция клика = точка фокуса активного режима */
      var onPickFocus = function (event) {
        var rect = event.currentTarget.getBoundingClientRect();
        var nx = clamp(Math.round(((event.clientX - rect.left) / rect.width) * 100), 0, 100);
        var ny = clamp(Math.round(((event.clientY - rect.top) / rect.height) * 100), 0, 100);
        if (mode === 'mobile') { emit({ mx: nx, my: ny }); } else { emit({ x: nx, y: ny }); }
      };

      var pick = function () {
        props.pickFile({ kind: 'image' }).then(function (picked) {
          if (picked) { props.onChange({ path: picked.value, x: 50, y: 50, zoom: 1, mx: null, my: null }); }
        }).catch(function () {});
      };

      var clear = function () { props.onChange(null); };

      var onZoomInput = function (event) { emit({ zoom: parseFloat(event.currentTarget.value) }); };

      var modeBtn = function (m, label) {
        return html`<button type="button" onClick=${function () { setMode(m); }}
          style=${{
            padding: '5px 14px', borderRadius: '999px', cursor: 'pointer', fontSize: '13px',
            border: '1px solid ' + (mode === m ? '#00d9ff' : 'rgba(255,255,255,.3)'),
            color: mode === m ? '#00d9ff' : 'inherit',
            background: mode === m ? 'rgba(0,217,255,.08)' : 'transparent',
          }}>${label}</button>`;
      };

      /* Рамка видимой области на большом фото; всё вокруг затемнено */
      var frame = crop ? {
        position: 'absolute',
        left: crop.l * 100 + '%',
        top: crop.t * 100 + '%',
        width: crop.w * 100 + '%',
        height: crop.h * 100 + '%',
        border: '2px solid ' + (mode === 'mobile' ? '#ff3dae' : '#00d9ff'),
        boxShadow: '0 0 0 9999px rgba(0,0,0,.55)',
        boxSizing: 'border-box',
        pointerEvents: 'none',
      } : null;

      /* Кадр «как на карточке»: фото растянуто и сдвинуто так, чтобы в окне осталась видимая область */
      var previewImg = crop ? {
        position: 'absolute',
        width: 100 / crop.w + '%',
        height: 100 / crop.h + '%',
        left: -crop.l / crop.w * 100 + '%',
        top: -crop.t / crop.h * 100 + '%',
        maxWidth: 'none',
        pointerEvents: 'none',
      } : { width: '100%', height: '100%', objectFit: 'cover', objectPosition: px + '% ' + py + '%', pointerEvents: 'none' };

      var box = {
        position: 'relative',
        maxHeight: '360px',
        border: '1px solid rgba(255,255,255,.25)',
        borderRadius: '8px',
        overflow: 'hidden',
        background: '#141414',
        cursor: 'crosshair',
        display: 'flex',
        justifyContent: 'center',
      };

      var markerFor = function (m, color, strong) {
        return html`<div style=${{
          position: 'absolute',
          left: (m ? mx : x) + '%',
          top: (m ? my : y) + '%',
          transform: 'translate(-50%, -50%)',
          width: strong ? '22px' : '16px',
          height: strong ? '22px' : '16px',
          border: '2px solid ' + color,
          borderRadius: '50%',
          opacity: strong ? 1 : .8,
          boxShadow: '0 0 0 1px rgba(0,0,0,.8)',
          pointerEvents: 'none',
        }}></div>`;
      };

      var button = {
        padding: '6px 14px',
        border: '1px solid rgba(255,255,255,.3)',
        borderRadius: '999px',
        background: 'transparent',
        color: 'inherit',
        fontSize: '13px',
        cursor: 'pointer',
      };

      var miniPreview = function (c, label, color, ratioStr) {
        return html`<div style=${{ display: 'flex', flexDirection: 'column', alignItems: 'center', gap: '4px' }}>
          <div
            style=${{
              flex: 'none',
              width: '110px',
              aspectRatio: ratioStr,
              border: '1px solid ' + color,
              borderRadius: '6px',
              overflow: 'hidden',
              position: 'relative',
              background: '#141414',
            }}
            title=${'Кадр ' + label.toLowerCase()}
          >
            ${src && c ? html`<img src=${src} style=${{
              position: 'absolute',
              width: 100 / c.w + '%',
              height: 100 / c.h + '%',
              left: -c.l / c.w * 100 + '%',
              top: -c.t / c.h * 100 + '%',
              maxWidth: 'none',
              pointerEvents: 'none',
            }} draggable="false" alt="" />` : null}
          </div>
          <span style=${{ fontSize: '11px', color: color, fontWeight: 600 }}>${label}</span>
        </div>`;
      };

      return html`
        <div class=${props.classNameWrapper} style=${{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
          <div style=${{ display: 'flex', alignItems: 'center', gap: '8px', flexWrap: 'wrap' }}>
            ${modeBtn('desktop', 'Точка: десктоп')}
            ${modeBtn('mobile', 'Точка: телефон')}
            ${path && mode === 'mobile' && hasMobile ? html`<button type="button" onClick=${function () { emit({ mx: null, my: null }); }} style=${button} title="Телефон будет использовать точку десктопа">Сбросить точку телефона</button>` : null}
          </div>
          <div
            style=${box}
            title=${'Кликни, чтобы поставить точку фокуса (' + (mode === 'mobile' ? 'телефон' : 'десктоп') + ')'}
            onClick=${path ? null : pick}
          >
            ${src
              ? html`<div style=${{ position: 'relative', display: 'inline-block', lineHeight: 0, overflow: 'hidden' }} onClick=${onPickFocus}>
                  <img
                    src=${src}
                    onLoad=${onImgLoad}
                    style=${{ display: 'block', maxWidth: '100%', maxHeight: '360px', width: 'auto', height: 'auto', userSelect: 'none', pointerEvents: 'none' }}
                    draggable="false"
                    alt=""
                  />
                  ${frame ? html`<div style=${frame}></div>` : null}
                  ${markerFor(false, '#00d9ff', mode === 'desktop')}
                  ${hasMobile ? markerFor(true, '#ff3dae', mode === 'mobile') : null}
                </div>`
              : html`<div style=${{ display: 'flex', alignItems: 'center', justifyContent: 'center', minHeight: '120px', width: '100%', color: '#999' }}>Нажми, чтобы выбрать фото</div>`}
          </div>
          ${path
            ? html`<label style=${{ display: 'flex', alignItems: 'center', gap: '10px', fontSize: '13px' }}>
                <span style=${{ flex: 'none' }}>Увеличение</span>
                <button type="button" onClick=${function () { emit({ zoom: zoom - 0.1 }); }} style=${button} title="Отдалить">−</button>
                <input type="range" min="1" max="4" step="0.1" value=${zoom} onInput=${onZoomInput} onChange=${onZoomInput} style=${{ flex: '1', minWidth: '80px' }} />
                <button type="button" onClick=${function () { emit({ zoom: zoom + 0.1 }); }} style=${button} title="Приблизить">+</button>
                <span style=${{ flex: 'none', width: '3em', textAlign: 'right', fontVariantNumeric: 'tabular-nums' }}>×${zoom.toFixed(1)}</span>
              </label>`
            : null}
          <div style=${{ display: 'flex', alignItems: 'flex-start', gap: '14px', flexWrap: 'wrap' }}>
            ${miniPreview(cropDesk, 'Десктоп', '#00d9ff', ratioDeskStr)}
            ${miniPreview(cropMob || cropDesk, hasMobile ? 'Телефон' : 'Телефон (как десктоп)', '#ff3dae', ratioMobStr)}
            <div style=${{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
              <button type="button" onClick=${pick} style=${button}>${path ? 'Заменить фото' : 'Выбрать фото'}</button>
              ${path ? html`<button type="button" onClick=${clear} style=${button}>Убрать</button>` : null}
            </div>
          </div>
          <p style=${{ margin: '0', fontSize: '12px', opacity: '.7', lineHeight: 1.4 }}>
            Переключись на «Точка: телефон» и кликни по большому фото — так зададится отдельное центрирование для мобильной версии (розовая рамка и превью «Телефон»). Голубая рамка — точка для десктопа. Если точку телефона не задавать, используется точка десктопа.
          </p>
        </div>
      `;
    };

    return FocalControl;
  };

  CMS.registerFieldType({ name: 'imageFocal', controlComponent: makeFocalControl('3/4', '3/4') });
  CMS.registerFieldType({ name: 'imageFocalWide', controlComponent: makeFocalControl('16/9', '3/4') });
  CMS.registerFieldType({ name: 'imageFocalHero', controlComponent: makeFocalControl('9/16', '9/16') });
})();
