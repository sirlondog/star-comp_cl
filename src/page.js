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
(function () {
  function openCP() {
    var dlg = document.getElementById('contact-popup');
    if (!dlg || !dlg.showModal || dlg.open) return;
    var x=window.scrollX,y=window.scrollY; dlg.showModal(); window.scrollTo(x,y); requestAnimationFrame(function(){window.scrollTo(x,y);});
  }
  document.addEventListener('click', function (e) {
    var t = e.target.closest && e.target.closest('[data-contact-popup]');
    if (t) { e.preventDefault(); var inDlg=t.closest('dialog'); if (inDlg && inDlg.open && inDlg.id!=='contact-popup') inDlg.close(); openCP(); return; }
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

// «Компьютеры, которые хочется рассматривать»: по нажатию на обложку
// вместо неё встаёт плеер Kinescope и сразу запускает ролик.
(function () {
  var list = document.querySelector('.sc__list');
  if (!list) return;
  list.addEventListener('click', function (e) {
    var btn = e.target.closest('.sc__video');
    if (!btn) return;
    var f = document.createElement('iframe');
    f.src = 'https://kinescope.io/embed/' + btn.dataset.kinescope + '?autoplay=1&playsinline=1';
    f.allow = 'autoplay; fullscreen; picture-in-picture; encrypted-media';
    f.allowFullscreen = true;
    f.title = btn.getAttribute('aria-label') || 'Видео';
    f.className = 'sc__frame';
    btn.replaceWith(f);
  });
})();