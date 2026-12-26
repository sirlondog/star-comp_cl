"""Однократная генерация локальных обложек видео из Kinescope.

Скачивает poster.jpg (4K, ~700 КБ) для каждого ролика из контента,
уменьшает и сохраняет в assets/video-poster/ в avif + webp.
Повторный запуск пропускает уже готовые файлы.
"""
import glob
import json
import os
import re
import time
import urllib.request

from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'assets', 'video-poster')
os.makedirs(OUT, exist_ok=True)

MAX_W, MAX_H = 960, 1440


def collect_ids():
    ids = set()
    for f in glob.glob(os.path.join(ROOT, 'content', 'builds', '*.json')):
        v = (json.load(open(f, encoding='utf-8')).get('video') or {})
        for key in ('horizontal', 'vertical'):
            m = re.search(r'([A-Za-z0-9]{20,})', str(v.get(key) or ''))
            if m:
                ids.add(m.group(1))
    sc = json.load(open(os.path.join(ROOT, 'content', 'showcase.json'), encoding='utf-8'))
    for row in sc.get('videos') or []:
        m = re.search(r'([A-Za-z0-9]{20,})', str(row.get('video') or ''))
        if m:
            ids.add(m.group(1))
    # первый экран (content/hero.json): коды роликов главного блока
    try:
        he = json.load(open(os.path.join(ROOT, 'content', 'hero.json'), encoding='utf-8'))
        hv = he.get('video') or {}
        for key in ('horizontal', 'vertical'):
            m = re.search(r'([A-Za-z0-9]{20,})', str(hv.get(key) or ''))
            if m:
                ids.add(m.group(1))
    except (OSError, ValueError):
        pass
    return sorted(ids)


def main():
    ids = collect_ids()
    print('posters:', len(ids))
    total = 0
    for vid in ids:
        webp = os.path.join(OUT, vid + '.webp')
        avif = os.path.join(OUT, vid + '.avif')
        if os.path.exists(webp) and os.path.exists(avif):
            continue
        url = f'https://kinescope.io/{vid}/poster.jpg'
        raw = None
        for attempt in range(5):
            try:
                req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
                with urllib.request.urlopen(req, timeout=30) as r:
                    raw = r.read()
                break
            except Exception as e:
                if attempt == 4:
                    print('FAIL', vid, e, flush=True)
                    break
                time.sleep(2 * (attempt + 1))
        if raw is None:
            continue
        time.sleep(0.7)  # Kinescope режет слишком частые запросы
        tmp = os.path.join(OUT, vid + '.source.jpg')
        with open(tmp, 'wb') as f:
            f.write(raw)
        with Image.open(tmp) as im:
            im = im.convert('RGB')
            im.thumbnail((MAX_W, MAX_H), Image.Resampling.LANCZOS)
            im.save(webp, 'WEBP', quality=72, method=6)
            im.save(avif, 'AVIF', quality=52)
        os.remove(tmp)
        size = os.path.getsize(webp) + os.path.getsize(avif)
        total += size
        print(vid, im.size, round(size / 1024), 'KB')
    print('generated KB:', round(total / 1024))


if __name__ == '__main__':
    main()
