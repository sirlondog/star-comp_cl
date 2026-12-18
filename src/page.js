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

// Попап контактов: вариант 4 (action-карточки), без логотипа.
// Оставляем как запасной канал: если Jivosite не загрузился, кнопки «Связаться»
// откроют этот попап вместо ошибки.
(function () {
  function openCP() {
    var dlg = document.getElementById('contact-popup');
    if (!dlg || !dlg.showModal || dlg.open) return;
    var x=window.scrollX,y=window.scrollY; dlg.showModal(); window.scrollTo(x,y); requestAnimationFrame(function(){window.scrollTo(x,y);});
  }
  window.__starCompOpenContactPopup = openCP;
  document.addEventListener('click', function (e) {
    var t = e.target.closest && e.target.closest('[data-contact-popup]');
    if (t) { e.preventDefault(); var inDlg=t.closest('dialog'); if (inDlg && inDlg.open && inDlg.id!=='contact-popup') inDlg.close(); openCP(); return; }
    var cp = document.getElementById('contact-popup');
    if (cp && cp.open && (e.target === cp || e.target.closest('.cp__close'))) cp.close();
  });
})();

// Кнопки «Связаться» на всех страницах открывают чат Jivosite.
// В href записана ссылка, которую дала Jivo: javascript:jivo_api.open({start:'menu'}).
// jivo_api появляется только после загрузки бандла виджета (у виджета включён
// enable_bundle_wait), поэтому клик перехватываем: если API ещё нет, форсируем
// загрузку через jivo_init() и ждём появления jivo_api до 10 секунд.
(function () {
  var SELECTOR = 'a[href^="javascript:jivo_api.open"]';
  var waitTimer = null;

  function openJivo() {
    if (!window.jivo_api || typeof window.jivo_api.open !== 'function') return false;
    try { window.jivo_api.open({start: 'menu'}); return true; }
    catch (err) { return false; }
  }

  function fallback() {
    if (typeof window.__starCompOpenContactPopup === 'function') window.__starCompOpenContactPopup();
  }

  document.addEventListener('click', function (e) {
    var a = e.target.closest && e.target.closest(SELECTOR);
    if (!a) return;
    e.preventDefault(); // не выполняем javascript: до загрузки API виджета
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
        if (tries >= 100) fallback();
      }
    }, 100);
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