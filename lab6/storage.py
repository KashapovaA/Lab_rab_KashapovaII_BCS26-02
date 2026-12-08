"""Реестр отгрузок: словарь записей + словари-индексы."""
import json
import os
from models import PRODUCTS, STATUSES, TRANSPORT

class Registry:
   EDITABLE_FIELDS = ("date", "product", "volume", "destination",
                       "transport", "status")
   def __init__(self, path="shipments.json"):
      self.path = path
      self.records = {} # id -> запись (dict)
      self.by_product = {} # значение -> set[int]
      self.by_destination = {}
      self.by_status = {}
      self.load()
 # --- индексы ---------------------------------------------------------
   def _index_add(self, rec):
      for index, field in ((self.by_product, "product"),
                           (self.by_destination, "destination"),
                           (self.by_status, "status")):
         index.setdefault(rec[field], set()).add(rec["id"])
         
   def _index_remove(self, rec):
      for index, field in ((self.by_product, "product"),
                           (self.by_destination, "destination"),
                           (self.by_status, "status")):
         ids = index.get(rec[field])
         if ids is not None:
               ids.discard(rec["id"])
               if not ids:
                  del index[rec[field]]

   def _rebuild_indexes(self):
      self.by_product.clear()
      self.by_destination.clear()
      self.by_status.clear()
      for rec in self.records.values():
         self._index_add(rec)
   # --- персистентность -------------------------------------------------
   def load(self):
      if not os.path.exists(self.path):
         return
      with open(self.path, encoding="utf-8") as fh:
         raw = json.load(fh)
      self.records = {int(k): v for k, v in raw.items()}
      self._rebuild_indexes()

   def save(self):
      with open(self.path, "w", encoding="utf-8") as fh:
         json.dump(self.records, fh, ensure_ascii=False, indent=2)
   # --- операции --------------------------------------------------------
   def next_id(self):
      return max(self.records, default=0) + 1
   
   def add(self, rec):
      self.records[rec["id"]] = rec
      self._index_add(rec)
      self.save()

   def delete(self, shipment_id):
      rec = self.records.pop(shipment_id, None)
      if rec is not None:
         self._index_remove(rec)
         self.save()
      return rec is not None
   
   def get(self, shipment_id):
      return self.records.get(shipment_id)
   
   def all_ids(self):
      return set(self.records)

      def edit(self, shipment_id, **fields):
         """Правка записи (задание 5.2 № 2).
         Смена индексированного поля — _index_remove по старым значениям и
         _index_add по новым, затем save. Обновить records и забыть индексы
         нельзя: сводка врала бы при формально верном реестре."""
         unknown = set(fields) - set(self.EDITABLE_FIELDS)
         if unknown:
               raise KeyError(f"нельзя менять поля: {', '.join(sorted(unknown))}")
         rec = self.records.get(shipment_id)
         if rec is None:
               return False
         new = dict(rec)
         for key, value in fields.items():
               if key == "volume":
                  new[key] = float(value)
               elif key == "destination":
                  new[key] = value.strip()
               else:
                  new[key] = value
         if new["product"] not in PRODUCTS:
               raise ValueError(f"нефтепродукт не из справочника: {new['product']!r}")
         if new["status"] not in STATUSES:
               raise ValueError(f"статус не из справочника: {new['status']!r}")
         if new["transport"] not in TRANSPORT:
               raise ValueError(f"транспорт не из справочника: {new['transport']!r}")
         if not (0 < new["volume"] <= 100_000):
               raise ValueError(f"объём вне диапазона (0; 100000]: {new['volume']}")
         self._index_remove(rec)
         self.records[shipment_id] = new
         self._index_add(new)
         self.save()
         return True