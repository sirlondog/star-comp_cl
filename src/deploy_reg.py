# Выгрузка готового сайта на боевой хостинг reg.ru по SFTP.
#
# Запускается в GitHub Actions после публикации на GitHub Pages:
#   python src/deploy_reg.py _reg
#
# Правила (по просьбе владельца):
# - заливаем только содержимое _reg/ (готовый сайт, без admin/ и .preview/);
# - старые файлы на сервере НЕ удаляем — только перезаписываем изменившиеся;
# - чтобы не гонять 240 МБ каждый раз, рядом с сайтом хранится маленький
#   файл .deploy-manifest.json с хэшами файлов. Сравниваем хэши и грузим
#   только то, что реально поменялось;
# - reg.ru периодически не отвечает или обрывает SFTP-сессию: при сбое
#   переподключаемся заново (до MAX_ATTEMPTS раз) и продолжаем с того,
#   что ещё не загрузили. На каждую операцию SFTP стоит таймаут SFTP_TIMEOUT,
#   чтобы зависшая передача падала через минуту, а не висела 15 минут.
# - самый первый запуск: манифеста ещё нет, поэтому файлы, которые уже
#   лежат на сервере с таким же размером, считаем загруженными и просто
#   запоминаем их хэш. Так первая выгрузка не копирует весь сайт заново.
#
# Параметры подключения берутся из GitHub Secrets:
#   REG_SFTP_SERVER, REG_SFTP_PORT, REG_SFTP_USERNAME,
#   REG_SFTP_PASSWORD, REG_SFTP_DIR
import hashlib
import json
import os
import posixpath
import stat
import sys
import time

import paramiko

MANIFEST = '.deploy-manifest.json'
# маленькие служебные файлы грузим всегда, даже если хэш совпал с манифестом:
# так на сервере гарантированно лежит актуальная версия
ALWAYS_UPLOAD = {'.htaccess'}

CONNECT_TIMEOUT = 30      # сек на TCP-подключение
BANNER_TIMEOUT = 30       # сек на ответ SSH-сервера при рукопожатии
AUTH_TIMEOUT = 30         # сек на вход по паролю
SFTP_TIMEOUT = 60         # сек ожидания ответа сервера на операцию SFTP
KEEPALIVE_SEC = 30        # как часто слать keepalive-пакеты, чтобы сессия не простаивала
MAX_ATTEMPTS = 4          # сколько раз пробуем выполнить выгрузку целиком
RETRY_PAUSE = 20          # пауза между попытками, сек

# Ошибки сети/сессии SFTP, при которых есть смысл переподключиться и повторить.
# OSError включает TimeoutError, socket.timeout и ConnectionResetError.
NET_ERRORS = (OSError, EOFError, paramiko.SSHException, paramiko.SFTPError)


def secret(name):
    value = os.environ.get(name, '').strip()
    if not value:
        raise SystemExit('Не задан секрет ' + name)
    return value


def sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def ensure_dir(sftp, remote_dir):
    current = ''
    for part in [p for p in remote_dir.split('/') if p]:
        current = current + '/' + part if current else part
        try:
            info = sftp.stat(current)
            if not stat.S_ISDIR(info.st_mode):
                raise SystemExit('На сервере файл вместо папки: ' + current)
        except IOError:
            sftp.mkdir(current)


def connect_client(server, port, username, password):
    """Новое SSH/SFTP-подключение с таймаутами и keepalive.

    После любого сбоя передачи старое соединение выбрасывается и открывается новое:
    в сессии, где сработал таймаут чтения/записи, нумерация запросов SFTP уже
    может быть сбита, и переиспользовать её нельзя.
    """
    client = paramiko.SSHClient()
    client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    try:
        client.connect(server, port=port, username=username, password=password,
                       timeout=CONNECT_TIMEOUT, banner_timeout=BANNER_TIMEOUT,
                       auth_timeout=AUTH_TIMEOUT, allow_agent=False, look_for_keys=False)
    except Exception:
        try:
            client.close()
        except Exception:
            pass
        raise
    transport = client.get_transport()
    if transport is not None:
        transport.set_keepalive(KEEPALIVE_SEC)
    sftp = client.open_sftp()
    # timeout в client.connect() действует только на этап подключения.
    sftp.get_channel().settimeout(SFTP_TIMEOUT)
    return client, sftp


def read_manifest(sftp, manifest_path):
    try:
        with sftp.open(manifest_path, 'r') as f:
            old = json.loads(f.read().decode('utf-8'))
        if not isinstance(old, dict):
            old = {}
        return old, True
    except (IOError, ValueError):
        # манифеста ещё нет (первый запуск) или он повреждён
        return {}, False


def remote_size(sftp, server_dir, rel):
    try:
        return sftp.stat(posixpath.join(server_dir, rel)).st_size
    except IOError:
        return None


def main():
    local_root = sys.argv[1] if len(sys.argv) > 1 else '_reg'
    if not os.path.isdir(local_root):
        raise SystemExit('Нет папки ' + local_root)

    server = secret('REG_SFTP_SERVER')
    port = int(secret('REG_SFTP_PORT'))
    username = secret('REG_SFTP_USERNAME')
    password = secret('REG_SFTP_PASSWORD')
    server_dir = secret('REG_SFTP_DIR').strip().strip('/')

    local = {}
    sizes = {}
    for dirpath, dirnames, filenames in os.walk(local_root):
        dirnames.sort()
        filenames.sort()
        for name in filenames:
            full = os.path.join(dirpath, name)
            rel = os.path.relpath(full, local_root).replace(os.sep, '/')
            local[rel] = sha256(full)
            sizes[rel] = os.path.getsize(full)

    manifest_path = posixpath.join(server_dir, MANIFEST)
    done = set()          # файлы, которые уже целиком загрузили в этом запуске
    changed = []

    for attempt in range(1, MAX_ATTEMPTS + 1):
        client = None
        sftp = None
        try:
            client, sftp = connect_client(server, port, username, password)
            ensure_dir(sftp, server_dir)
            old, have_manifest = read_manifest(sftp, manifest_path)

            changed = []
            for rel, digest in sorted(local.items()):
                if rel in ALWAYS_UPLOAD:
                    changed.append(rel)
                    continue
                if old.get(rel) == digest:
                    continue
                if not have_manifest and remote_size(sftp, server_dir, rel) == sizes[rel]:
                    # файл уже есть на сервере и того же размера — не трогаем
                    continue
                changed.append(rel)

            if attempt == 1:
                print('Файлов в сборке: {}'.format(len(local)), flush=True)
                print('К загрузке: {}'.format(len(changed)), flush=True)

            for rel in [r for r in changed if r not in done]:
                remote = posixpath.join(server_dir, rel)
                parent = posixpath.dirname(remote)
                if parent and parent != server_dir:
                    ensure_dir(sftp, parent)
                sftp.put(os.path.join(local_root, rel.replace('/', os.sep)), remote)
                done.add(rel)
                n_done = len(done)
                if n_done % 25 == 0 or n_done == len(changed):
                    print('  загружено {}/{}'.format(n_done, len(changed)), flush=True)

            # манифест пишем последним: если заливка прервётся, следующий запуск
            # (или следующая попытка ниже) повторит незагруженные файлы
            data = json.dumps(local, sort_keys=True).encode('utf-8')
            with sftp.open(manifest_path, 'w') as f:
                f.write(data)
            break
        except NET_ERRORS as e:
            if attempt == MAX_ATTEMPTS:
                raise SystemExit('Не удалось загрузить сайт на reg.ru за {} попыток: {}: {}'.format(
                    MAX_ATTEMPTS, type(e).__name__, e))
            print('Сбой SFTP (попытка {}/{}): {}: {}. Переподключение через {} с...'.format(
                attempt, MAX_ATTEMPTS, type(e).__name__, e, RETRY_PAUSE), flush=True)
            time.sleep(RETRY_PAUSE)
        finally:
            for obj in (sftp, client):
                if obj is not None:
                    try:
                        obj.close()
                    except Exception:
                        pass

    print('Загружено всего: {}'.format(len(changed)), flush=True)
    for rel in changed[:30]:
        print('  + ' + rel, flush=True)
    if len(changed) > 30:
        print('  ... и ещё {}'.format(len(changed) - 30), flush=True)
    print('Старые файлы на сервере не удалялись.', flush=True)


if __name__ == '__main__':
    main()
