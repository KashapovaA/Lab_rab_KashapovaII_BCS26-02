"""Поиск: один критерий — словарь-индекс, несколько — пересечение множеств."""
def _intersect(sets):
    result = None
    for s in sets:
        result = s if result is None else result & s
    return result or set()

def by_product(reg, value):
    return set(reg.by_product.get(value, ()))

def by_destination_exact(reg, value):
    """Точный индекс «значение -> множество id»: один dict.get, O(1)."""
    return set(reg.by_destination.get(value, ()))

def by_destination(reg, value):
 # Подстрока пункта назначения (5.2 №3). Точный индекс не подходит:
 # под каждый запрос пришлось бы строить новый словарь ключей —
 # это перестройка (ротация) словаря, а не индекс. Честный ответ —
 # проход по records с `in`, O(n) на запрос
    needle = value.strip()
    if not needle:
        return set()
    return {sid for sid, rec in reg.records.items()
            if needle in rec["destination"]}

def by_status(reg, value):
    return set(reg.by_status.get(value, ()))

def by_date_range(reg, date_from, date_to):
    ids = set()
    for sid, rec in reg.records.items():
        if date_from <= rec["date"] <= date_to:
            ids.add(sid)
    return ids

def by_volume_range(reg, lo, hi):
    ids = set()
    for sid, rec in reg.records.items():
        if lo <= rec["volume"] <= hi:
            ids.add(sid)
        return ids

def multi(reg, *, product=None, destination=None, status=None,
        date_from=None, date_to=None, volume_lo=None, volume_hi=None):
    """Составной поиск: каждый критерий даёт множество, итог — их пересечение."""
    sets = []
    if product:
        sets.append(by_product(reg, product))
    if destination:
        sets.append(by_destination(reg, destination)) # подстрока, O(n)
    if status:
        sets.append(by_status(reg, status))
    if date_from is not None or date_to is not None:
        sets.append(by_date_range(reg, date_from or "", date_to or "9999-12-31"))
    if volume_lo is not None or volume_hi is not None:
        sets.append(by_volume_range(reg, volume_lo or 0, volume_hi or 1e18))
    return _intersect(sets)
    
def by_destination_substring(reg, value):
    """Поиск по подстроке пункта назначения (задание 5.2 № 3).
    Точный индекс «значение -> множество id» для подстроки не работает:
    под каждое значение пришлось бы строить отдельный индекс, это уже не
    индекс. Платим O(n) на запрос против O(1) у точного совпадения."""
    value = value.strip()
    if not value:
        return set()
    return {sid for sid, rec in reg.records.items()
            if value.lower() in rec["destination"].lower()}

