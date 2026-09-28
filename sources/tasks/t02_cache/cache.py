"""Задача 2. Справочник товаров: LRU-кэш на хэш-таблице с открытой адресацией."""

import argparse
import sys
import time

LOAD_FACTOR = 0.7
_EMPTY, _USED, _DELETED = 0, 1, 2


class OpenHashMap:
    """Хэш-таблица с открытой адресацией (линейное пробирование).

    Удалённые ячейки помечаются 'надгробиями', чтобы не разрывать цепочки
    пробирования; при росте заполнения таблица удваивается и перестраивается.
    """

    def __init__(self, capacity=16):
        self._keys = [None] * capacity
        self._values = [None] * capacity
        self._states = [_EMPTY] * capacity
        self._count = 0
        self._occupied = 0  # занятые + надгробия

    def __len__(self):
        return self._count

    def _find_slot(self, key):
        """Индекс ячейки для ключа: (индекс, True), если ключ есть, иначе (индекс для вставки, False)."""
        size = len(self._keys)
        index = hash(key) % size
        first_deleted = -1
        while True:
            state = self._states[index]
            if state == _EMPTY:
                return (first_deleted if first_deleted >= 0 else index), False
            if state == _DELETED:
                if first_deleted < 0:
                    first_deleted = index
            elif self._keys[index] == key:
                return index, True
            index = (index + 1) % size

    def get(self, key, default=None):
        index, found = self._find_slot(key)
        return self._values[index] if found else default

    def put(self, key, value):
        if (self._occupied + 1) > len(self._keys) * LOAD_FACTOR:
            self._grow()
        index, found = self._find_slot(key)
        if found:
            self._values[index] = value
            return
        if self._states[index] == _EMPTY:
            self._occupied += 1
        self._states[index] = _USED
        self._keys[index] = key
        self._values[index] = value
        self._count += 1

    def remove(self, key):
        index, found = self._find_slot(key)
        if not found:
            return None
        value = self._values[index]
        self._states[index] = _DELETED
        self._keys[index] = None
        self._values[index] = None
        self._count -= 1
        return value

    def _grow(self):
        old_keys, old_values, old_states = self._keys, self._values, self._states
        size = len(old_keys) * 2
        self._keys = [None] * size
        self._values = [None] * size
        self._states = [_EMPTY] * size
        self._count = 0
        self._occupied = 0
        for index in range(len(old_keys)):
            if old_states[index] == _USED:
                self.put(old_keys[index], old_values[index])


class Node:
    """Узел двусвязного списка порядка использования (голова - самый свежий)."""

    __slots__ = ("key", "value", "prev", "next")

    def __init__(self, key, value):
        self.key = key
        self.value = value
        self.prev = None
        self.next = None


class LruCache:
    """LRU-кэш: индекс на хэш-таблице + двусвязный список свежести."""

    def __init__(self, limit):
        self._limit = limit
        self._index = OpenHashMap()
        self._head = None
        self._tail = None
        self._count = 0

    def __len__(self):
        return self._count

    def _detach(self, node):
        if node.prev is not None:
            node.prev.next = node.next
        else:
            self._head = node.next
        if node.next is not None:
            node.next.prev = node.prev
        else:
            self._tail = node.prev
        node.prev = None
        node.next = None

    def _push_front(self, node):
        node.next = self._head
        node.prev = None
        if self._head is not None:
            self._head.prev = node
        self._head = node
        if self._tail is None:
            self._tail = node

    def get(self, key):
        """Вернуть товар из кэша (или None) и сделать запись самой свежей."""
        node = self._index.get(key)
        if node is None:
            return None
        self._detach(node)
        self._push_front(node)
        return node.value

    def put(self, key, value):
        """Записать товар в кэш; при переполнении вытеснить самую давнюю запись."""
        node = self._index.get(key)
        if node is not None:
            node.value = value
            self._detach(node)
            self._push_front(node)
            return
        node = Node(key, value)
        self._index.put(key, node)
        self._push_front(node)
        self._count += 1
        if self._count > self._limit:
            oldest = self._tail
            self._index.remove(oldest.key)
            self._detach(oldest)
            self._count -= 1

    def delete(self, key):
        """Удалить запись из кэша; вернуть True, если запись была."""
        node = self._index.remove(key)
        if node is None:
            return False
        self._detach(node)
        self._count -= 1
        return True

    def keys_newest_first(self):
        """Артикулы от самого свежего к самому давнему."""
        keys = []
        node = self._head
        while node is not None:
            keys.append(node.key)
            node = node.next
        return keys


def format_number(number):
    """Число с пробелами между разрядами: 12345 -> '12 345'."""
    return f"{number:,}".replace(",", " ")


def load_catalog(path):
    """Загрузить каталог 'артикул; товар' в хэш-таблицу."""
    catalog = OpenHashMap()
    with open(path, encoding="utf-8") as file:
        for line in file:
            line = line.strip()
            if not line or ";" not in line:
                continue
            key, _, value = line.partition(";")
            catalog.put(key.strip(), value.strip())
    return catalog


class ArgumentParser(argparse.ArgumentParser):
    """Парсер аргументов: ошибки печатаются по-русски с кодом выхода 2."""

    def error(self, message):
        self.print_usage(sys.stderr)
        self.exit(2, f"Ошибка: {message}\n")


def parse_args(argv):
    parser = ArgumentParser(prog="cache.py",
                            description="Быстрый справочник товаров с LRU-кэшем")
    parser.add_argument("catalog", help="файл внешнего источника 'артикул; товар'")
    parser.add_argument("--size", type=int, default=1000, help="лимит записей кэша (по умолчанию 1000)")
    parser.add_argument("--delay", type=float, default=0.0,
                        help="задержка источника в секундах (по умолчанию 0)")
    args = parser.parse_args(argv)
    if args.size <= 0:
        parser.error("--size должен быть целым числом больше 0")
    if args.delay < 0:
        parser.error("--delay не может быть отрицательным")
    return args


def main():
    args = parse_args(sys.argv[1:])
    catalog = load_catalog(args.catalog)
    cache = LruCache(args.size)
    out = sys.stdout

    for raw in sys.stdin:
        line = raw.strip()
        if not line:
            continue
        parts = line.split(None, 1)
        command = parts[0]
        rest = parts[1].strip() if len(parts) > 1 else ""

        if command == "get":
            if not rest:
                out.write("ОШИБКА: пустой артикул\n")
                continue
            value = cache.get(rest)
            if value is None:
                time.sleep(args.delay)  # источник «думает»
                value = catalog.get(rest)
                if value is None:
                    out.write(f"{rest}: [товар не найден]\n")
                    continue
                cache.put(rest, value)
            out.write(f'{rest}: "{value}"\n')
        elif command == "put":
            key, sep, value = rest.partition(";")
            key, value = key.strip(), value.strip()
            if not sep or not key or not value:
                out.write("ОШИБКА: команда put требует 'артикул; товар'\n")
                continue
            cache.put(key, value)
            out.write(f"{key}: сохранено\n")
        elif command == "del":
            if not rest:
                out.write("ОШИБКА: пустой артикул\n")
                continue
            if cache.delete(rest):
                out.write(f"{rest}: удалено\n")
            else:
                out.write(f"{rest}: не найден в кэше\n")
        elif command == "list":
            keys = cache.keys_newest_first()
            if keys:
                out.write(f"Список ({format_number(len(keys))} из {format_number(args.size)}): "
                          + ", ".join(keys) + "\n")
            else:
                out.write(f"Список (0 из {format_number(args.size)}): пусто\n")
        else:
            out.write(f"ОШИБКА: неизвестная команда '{command}'\n")


if __name__ == "__main__":
    if hasattr(sys.stdin, "reconfigure"):
        sys.stdin.reconfigure(encoding="utf-8")
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    main()
