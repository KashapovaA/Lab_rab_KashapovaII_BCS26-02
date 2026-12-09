"""Тесты без pytest: только assert и счётчик пройденных.
Запуск: python test_dispatch.py
Отчёт: построчно "ok <имя>" / "FAIL <имя> — <причина>", в конце счёт.
Два замечания по окружению (не баг, а честное описание):
- прогон создаёт/меняет dicts.json в каталоге проекта: тест 4 пополняет
 справочник products значением «Керосин ТС-1». Это штатная работа команды 7;
 убрать значение руками — отдельное задание 5.2 № 1, в базовую схему не входит.
- порядок тестов важен: сводка (тест 10) и персистентность (тест 11) идут
 ДО удаления записи (тест 7), потому что удаление меняет реестр, а сводку
 надо снять по полному демо-набору (5 записей, 4 уникальных пункта).
"""

import json
import os
from models import make_shipment, add_reference, PRODUCTS
from storage import Registry
from search import multi, by_product, by_status, by_destination
from sorting import sort_ids, sort_by_keys, binary_search
from report import summary, export_summary

# --- подготовка: чистый реестр, демо-набор из main.py -------------------
TEST_JSON = "shipments_test.json"
if os.path.exists(TEST_JSON):
    os.remove(TEST_JSON)

reg = Registry(TEST_JSON)
_demo = [
    ("2026-10-05", "АИ-92", 2400, "НПЗ Омск", "жд", "доставлено"),
    ("2026-11-02", "ДТ", 5100, "Станция Войновка", "жд", "в пути"),
    ("2026-11-18", "АИ-95", 1800, "НПЗ Омск", "авто", "погрузка"),
    ("2026-11-20", "мазут М-100", 7300, "Порт Приморск", "вода", "план"),
    ("2026-11-25", "СУГ", 900, "ГНС Челябинск", "авто", "план"),
    ]
for date, product, volume, dest, transport, status in _demo:
    reg.add(make_shipment(reg.next_id(), date, product, volume, dest, transport, status))
results = [] # (имя, пройден, причина провала)

def raises(exc, fn):
    """Ожидалось, что fn() бросит exc. Если нет или не тот тип — AssertionError."""
    try:
        fn()
    except exc:
        return
    except Exception as other:
        raise AssertionError(f"ожидался {exc.__name__}, получен {other.__name__}: {other}") from other
    raise AssertionError(f"{exc.__name__} не поднят")

def check(name, fn):
    try:
        fn()
        results.append((name, True, ""))
    except AssertionError as exc:
        results.append((name, False, f"assert: {exc}"))
    except Exception as exc:
        results.append((name, False, f"{type(exc).__name__}: {exc}"))

# --- тесты ---------------------------------------------------------------

def t01_multi_empty():
 # ни одного критерия: список множеств пуст -> set(), а не None
    ids = multi(reg)
    assert ids == set()
    assert isinstance(ids, set)

def t02_multi_one_criterion():
    # пересечение начинается с None: один критерий возвращается сам, не обнуляется
    ids = multi(reg, status="в пути")
    assert ids == by_status(reg, "в пути") == {2}
    # пустой критерий не участвует: date_from/date_to = None не сужают результат
    assert multi(reg, status="в пути", date_from=None, date_to=None) == ids

def t03_copy_not_link():
    # by_product возвращает копию: порча возвращённого множества не трогает индекс
    ids = by_product(reg, "АИ-92")
    ids.add(999)
    assert 999 not in reg.by_product["АИ-92"]
    assert reg.by_product["АИ-92"] == {1}

def t04_add_reference_twice():
    # первое пополнение — True и значение в справочнике; повторное — False
    assert add_reference("products", "Керосин ТС-1") is True
    assert "Керосин ТС-1" in PRODUCTS
    assert add_reference("products", "Керосин ТС-1") is False
    # неизвестный справочник — KeyError (не тихий False и не падение)
    raises(KeyError, lambda: add_reference("no_such", "x"))

def t05_shipment_after_refill():
    # пополнение работает без перезапуска: make_shipment читает ссылку PRODUCTS
    rec = make_shipment(reg.next_id(), "2026-11-30", "Керосин ТС-1", 1200, "НПЗ Омск",
    "жд", "план")
    assert rec["product"] == "Керосин ТС-1"
    # значение не из справочника — ValueError (проверка идёт по пополненному множеству)
    raises(ValueError, lambda: make_shipment(reg.next_id(), "2026-11-30", "бензин Б-70",
    100, "Омск", "жд", "план"))
    reg.add(rec) # id=6, ссылок на продукт в индексе ещё нет

def t06_destination_substring(): # 5.2 №3: проход по records
 assert by_destination(reg, "Омск") == {1, 3, 6}
 assert by_destination(reg, "Войновка") == {2}
 assert by_destination(reg, "zzz") == set()

def t08_volume_bounds(): # до t07: не трогает реестр
    raises(ValueError, lambda: make_shipment(99, "2026-11-30", "АИ-92", 0,
            "НПЗ Омск", "жд", "план"))
    raises(ValueError, lambda: make_shipment(99, "2026-11-30", "АИ-92", 100001,
            "НПЗ Омск", "жд", "план"))

def t09_bad_key_before_sort():
    # неизвестный ключ (в т.ч. с пробелом) — ValueError ДО начала сортировки
    snapshot = dict(reg.records)
    raises(ValueError, lambda: sort_by_keys(reg, reg.all_ids(), "product "))
    raises(ValueError, lambda: sort_ids(reg, reg.all_ids(), "date "))
    assert reg.records == snapshot # реестр не изменён, ошибка пришла раньше работы

def t09_summary_full(): # 6 записей, до удаления
    ids = reg.all_ids()
    s = summary(reg, ids)
    assert sum(s["volume_by_product"].values()) == sum(s["volume_by_status"].values()) == 18700
    assert s["unique_destinations"] == 4
    assert export_summary(reg, ids, "summary_test.json") is True
    with open("summary_test.json", encoding="utf-8") as fh:
        assert json.load(fh) == s
    os.remove("summary_test.json")
    empty = Registry("shipments_empty_test.json") # файла нет -> реестр пуст
    assert export_summary(empty, set(), "summary_empty.json") is False
    assert not os.path.exists("summary_empty.json") # пустой файл не создан

def t10_persistence(): # перечит с диска: те же записи и индексы
    r2 = Registry(TEST_JSON)
    assert r2.records == reg.records
    assert r2.by_product["Керосин ТС-1"] == {6}
    assert r2.by_product["АИ-92"] == {1}

def t07_delete_last_id(): # после t09/t10: сводка снята по полному набору
    assert reg.delete(6) is True # последний носитель значения
    assert "Керосин ТС-1" not in reg.by_product # ключ ИСЧЕЗ, не пустое множество
    assert by_product(reg, "Керосин ТС-1") == set()
    assert reg.by_product["АИ-92"] == {1}

def t11_new_ops(): # 5.2 №1–№4, №7: edit, remove_reference, export, binary_search
    assert reg.edit(5, status="погрузка") is True
    assert 5 not in reg.by_status.get("план", set())
    assert 5 in reg.by_status["погрузка"]
    assert reg.records[5]["status"] == "погрузка"
    s = summary(reg, reg.all_ids())
    assert s["volume_by_status"]["погрузка"] == 2700 # 1800 (id=3) + 900 (id=5)
    ok, reason = reg.remove_reference("statuses", "доставлено") # id=1 ссылается
    assert ok is False and "by_status" in reason
    assert add_reference("products", "Тест-маркер") is True # ссылок нет
    ok, reason = reg.remove_reference("products", "Тест-маркер")
    assert ok is True and "Тест-маркер" not in PRODUCTS
    ids_sorted = sort_by_keys(reg, reg.all_ids(), "date")
    assert binary_search(reg, ids_sorted, "date", "2026-11-20") == 4
    assert binary_search(reg, ids_sorted, "date", "2026-12-31") is None

# --- прогон: сводка и roundtrip идут ДО удаления (см. замечание в шапке) ---
for fn in (t01_multi_empty, t02_multi_one_criterion, t03_copy_not_link,
        t04_add_reference_twice, t05_shipment_after_refill, t06_destination_substring,
 t08_volume_bounds, t09_summary_full, t10_persistence,
 t07_delete_last_id, t11_new_ops):
 check(fn.__name__, fn)
for name, ok, why in results:
    print(f"ok {name}" if ok else f"FAIL {name} — {why}")
print(f"пройдено {sum(1 for _, ok, _ in results if ok)} из {len(results)}")

