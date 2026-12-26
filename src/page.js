(function () {
  // Правило главной: видно не более 8 карточек. «Показать ещё» открывает следующую
  // порцию (до 8); если остались ещё скрытые — рядом видна и кнопка «Скрыть»,
  // которая сворачивает блок обратно к первым 8. Когда открыты все карточки,
  // остаётся только «Скрыть».
  var BATCH = 8;
  var more = document.getElementById('cards-more');
  var hide = document.getElementById('cards-hide');
  var wrap = document.getElementById('cards-more-wrap');
  if (!more || !hide || !wrap) return;
  var initial = document.querySelectorAll('#cards > [hidden]');
  if (!initial.length) { wrap.hidden = true; return; }
  var expanded = false;
  var hidden = function () { return document.querySelectorAll('#cards > [hidden]'); };
  var sync = function () {
    var remaining = hidden().length;
    more.hidden = expanded && !remaining;
    hide.hidden = !expanded;
    more.setAttribute('aria-expanded', String(expanded && !remaining));
  };
  more.addEventListener('click', function () {
    var h = hidden();
    for (var i = 0; i < h.length && i < BATCH; i++) {
      h[i].hidden = false;
      h[i].classList.add('card--in');
    }
    if (h.length) h[0].querySelector('a').focus({ preventScroll: true });
    expanded = true;
    sync();
  });
  hide.addEventListener('click', function () {
    for (var i = 0; i < initial.length; i++) {
      initial[i].hidden = true;
      initial[i].classList.remove('card--in');
    }
    expanded = false;
    sync();
    document.getElementById('konfiguracii').scrollIntoView({ block: 'start' });
  });

  var menu = document.getElementById('menu');
  var open = document.getElementById('menu-open');
  if (!menu || !menu.showModal) return;
  open.addEventListener('click', function () { menu.showModal(); });
  menu.addEventListener('click', function (e) {
    // закрываем по клику на фон, на крестик и на любую ссылку меню
    if (e.target === menu || e.target.closest('a, .menu__close')) menu.close();
  });
})();

// Контакты: на десктопе кнопка «Связаться» открывает попап с выбором канала,
// на мобильной — сразу меню Jivo (там оно работает штатно, без лишней прокладки).
// Пункт «Онлайн-чат» внутри попапа тоже открывает Jivo.
(function () {
  function isMobile() {
    return !!(window.matchMedia && window.matchMedia('(max-width: 63.99rem)').matches);
  }
  function openCP() {
    var dlg = document.getElementById('contact-popup');
    if (!dlg || !dlg.showModal || dlg.open) return;
    var x=window.scrollX,y=window.scrollY; dlg.showModal(); window.scrollTo(x,y); requestAnimationFrame(function(){window.scrollTo(x,y);});
  }
  window.__starCompOpenContactPopup = openCP;

  var waitTimer = null;
  function openJivo() {
    if (!window.jivo_api || typeof window.jivo_api.open !== 'function') return false;
    try { window.jivo_api.open({start: 'menu'}); return true; }
    catch (err) { return false; }
  }
  function openJivoMenu() {
    if (openJivo()) return;
    if (typeof window.jivo_init === 'function') {
      try { window.jivo_init(); } catch (err) {}
    }
    if (waitTimer) clearInterval(waitTimer);
    var tries = 0;
    waitTimer = setInterval(function () {
      if (openJivo() || ++tries >= 100) { // до 10 секунд
        clearInterval(waitTimer);
        waitTimer = null;
        if (tries >= 100) openCP(); // если Jivo не загрузился — запасной попап
      }
    }, 100);
  }

  document.addEventListener('click', function (e) {
    var chat = e.target.closest && e.target.closest('[data-jivo-chat]');
    if (chat) {
      e.preventDefault();
      var dlg = chat.closest('dialog');
      if (dlg && dlg.open) dlg.close(); // иначе чат окажется под модальным меню
      openJivoMenu();
      return;
    }
    var t = e.target.closest && e.target.closest('[data-contact-popup]');
    if (t) {
      e.preventDefault();
      var inDlg = t.closest('dialog');
      if (inDlg && inDlg.open && inDlg.id !== 'contact-popup') inDlg.close();
      if (isMobile()) { openJivoMenu(); return; } // на мобиле — сразу меню Jivo
      openCP(); // на десктопе — попап с выбором канала
      return;
    }
    var cp = document.getElementById('contact-popup');
    if (cp && cp.open && (e.target === cp || e.target.closest('.cp__close'))) cp.close();
  });
})();

// Бейджи-фильтры «AMD/INTEL» над карточками на главной: нажатие показывает только
// сборки на выбранном процессоре, повторное нажатие (или клик по другому бейджу)
// сбрасывает фильтр. После сброса список возвращается к виду «как при заходе»:
// видны первые 8 карточек, остальные под кнопкой «Показать ещё».
(function () {
  var wrap = document.getElementById('cpu-filters');
  if (!wrap) return;
  var buttons = wrap.querySelectorAll('.filters__btn');
  var cards = document.querySelectorAll('#cards > li');
  var moreWrap = document.getElementById('cards-more-wrap');
  var reset = function () {
    for (var i = 0; i < cards.length; i++) cards[i].hidden = cards[i].classList.contains('card--extra');
    if (moreWrap) moreWrap.hidden = false;
  };
  wrap.addEventListener('click', function (e) {
    var b = e.target.closest('.filters__btn');
    if (!b) return;
    var wasOn = b.getAttribute('aria-pressed') === 'true';
    for (var i = 0; i < buttons.length; i++) buttons[i].setAttribute('aria-pressed', 'false');
    if (wasOn) { reset(); return; }
    b.setAttribute('aria-pressed', 'true');
    var cpu = (b.dataset.cpu || '').toUpperCase();
    for (var j = 0; j < cards.length; j++) {
      var c = cards[j];
      c.hidden = (c.dataset.cpu || '').toUpperCase() !== cpu;
    }
    if (moreWrap) moreWrap.hidden = true;
  });
})();

// Блок FAQ: открываем/закрываем ответ по нажатию на вопрос.
// Вопросы можно открывать независимо друг от друга.
(function () {
  var list = document.querySelector('.faq__list');
  if (!list) return;
  list.addEventListener('click', function (e) {
    var btn = e.target.closest('.faq__q');
    if (!btn) return;
    var item = btn.closest('.faq__item');
    var open = item.classList.toggle('is-open');
    btn.setAttribute('aria-expanded', String(open));
  });
})();

// «Компьютеры, которые хочется рассматривать»: по нажатию плеер Kinescope
// создаётся через их API ПОД обложкой, а обложка уходит только когда видео
// реально играет (+ небольшая задержка: новый плеер рапортует о старте раньше,
// чем рисует кадр) — так нет белого экрана, как и в видео на страницах сборок.
(function () {
  var list = document.querySelector('.sc__list');
  if (!list) return;
  var ios = /iPad|iPhone|iPod/.test(navigator.userAgent) || (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1);
  var factoryReady = null, players = [], n = 0;
  function api() {
    if (!factoryReady) factoryReady = new Promise(function (resolve) {
      window.onKinescopeIframeAPIReady = resolve;
      var s = document.createElement('script');
      s.src = 'https://player.kinescope.io/latest/iframe.player.js';
      document.head.appendChild(s);
    });
    return factoryReady;
  }
  function pauseOthers(me) {
    players.forEach(function (p) { if (p !== me) try { p.pause(); } catch (e) {} });
  }
  list.addEventListener('click', function (e) {
    var btn = e.target.closest('.sc__video');
    if (!btn) return;
    var item = btn.closest('.sc__item');
    if (item.classList.contains('is-loading') || item.classList.contains('is-playing')) return;
    item.classList.add('is-loading');
    var slot = document.createElement('div');
    slot.className = 'sc__slot';
    slot.id = 'sc-slot-' + (++n);
    item.insertBefore(slot, btn);
    var shown = false;
    function reveal() {
      if (shown) return;
      shown = true;
      item.classList.remove('is-loading');
      item.classList.add('is-playing');
    }
    // страховка: если плеер так и не сообщил о старте — открываем его как есть,
    // дальше можно нажать кнопку в самом плеере
    var fallback = setTimeout(reveal, 6000);
    api().then(function (factory) {
      return factory.create(slot.id, {
        url: 'https://kinescope.io/' + item.dataset.kinescope,
        behavior: { autoPlay: true, muted: ios, playsInline: true, loop: false }
      });
    }).then(function (p) {
      players.push(p);
      var f = item.querySelector('iframe');
      if (f) f.allow = 'autoplay; fullscreen; picture-in-picture; encrypted-media';
      p.on(p.Events.Playing, function () {
        pauseOthers(p);
        clearTimeout(fallback);
        setTimeout(reveal, 1200);
      });
    }).catch(function () {
      clearTimeout(fallback);
      slot.remove();
      var f = document.createElement('iframe');
      f.src = 'https://kinescope.io/embed/' + item.dataset.kinescope + '?autoplay=1&playsinline=1';
      f.allow = 'autoplay; fullscreen; picture-in-picture; encrypted-media';
      f.allowFullscreen = true;
      item.insertBefore(f, btn);
      setTimeout(reveal, 2500);
    });
  });
})();

(function () {
  // Видео в первом экране (id="video"): как на страницах сборок.
  // Десктоп — горизонтальный автоплей без звука после загрузки страницы;
  // телефон — вертикальная версия, запуск по тапу (один тап включает видео).
  // Элементы управления плеера скрыты (ui.controls=false).
  var v = document.getElementById('video');
  if (!v || !v.dataset.h && !v.dataset.v) return;
  var mobile = window.matchMedia('(max-width:63.99rem)').matches;
  var id = (mobile ? (v.dataset.v || v.dataset.h) : (v.dataset.h || v.dataset.v) || '').trim();
  if (!id) return;

  var slot = document.createElement('div');
  slot.id = 'kinescope-slot';
  v.insertBefore(slot, v.firstChild);

  var player = null, action = null, playing = false;
  function uncover() {
    var b = v.querySelector('.video__play');
    if (b) b.remove();
  }
  function uncoverSmooth() { setTimeout(uncover, 1200); }

  function startByTap() {
    uncover();
    command(function () { player.unmute(); player.play(); });
    setTimeout(function () {
      if (playing) return;
      var f = v.querySelector('iframe');
      if (f) f.src = 'https://kinescope.io/embed/' + id + '?autoplay=1&loop=1&playsinline=1&transparent=1&controls=0';
    }, 1500);
  }
  function command(fn) { if (player) fn(); else action = fn; }

  function boot() {
    window.onKinescopeIframeAPIReady = function (factory) {
      factory.create('kinescope-slot', {
        url: 'https://kinescope.io/' + id,
        behavior: mobile
          ? { autoPlay: false, loop: true, muted: true, playsInline: true, preload: 'metadata' }
          : { autoPlay: true, loop: true, muted: true, playsInline: true, preload: 'metadata' },
        ui: { controls: false, mainPlayButton: false }
      }).then(function (p) {
        player = p;
        var f = v.querySelector('iframe');
        if (f) f.allow = 'autoplay; fullscreen; picture-in-picture; encrypted-media';
        p.on(p.Events.Playing, function () { playing = true; uncoverSmooth(); });
        if (action) { var a = action; action = null; a(); }
      });
    };
    var api = document.createElement('script');
    api.src = 'https://player.kinescope.io/latest/iframe.player.js';
    document.head.appendChild(api);
  }

  /* плеер стартует только после события load страницы: иначе его iframe
     задерживает load, и индикатор загрузки в Chrome висит на середине */
  var near = false, booted = false;
  function maybeBoot() {
    if (booted || !near || document.readyState !== 'complete') return;
    booted = true; boot();
  }
  window.addEventListener('load', maybeBoot);
  if ('IntersectionObserver' in window) {
    var io = new IntersectionObserver(function (es) {
      if (es.some(function (e) { return e.isIntersecting; })) { io.disconnect(); near = true; maybeBoot(); }
    }, { rootMargin: '200px' });
    io.observe(v);
  } else {
    near = true; maybeBoot();
  }

  if (/iPad|iPhone|iPod/.test(navigator.userAgent) || (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1)) {
    v.querySelector('.video__play').addEventListener('click', startByTap);
  } else {
    var tap = document.createElement('div');
    tap.style.cssText = 'position:absolute;inset:0;z-index:2;cursor:pointer';
    v.appendChild(tap);
    tap.addEventListener('click', function () { tap.remove(); startByTap(); });
  }
})();