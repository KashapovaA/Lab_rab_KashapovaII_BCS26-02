"""Точка входа: обработка числовых рядов (генерация / чтение / сохранение).
Примеры:
 # Генерация + анализ
 python main.py --kind sine --n 20 --window 3 --seed 7
 # Генерация + сохранение в JSON
 python main.py --kind random --n 50 --save data/random.json
 # Загрузка из файла + анализ
 python main.py --load data/random.json --window 5
 python main.py --load data/series.csv --window 5
 # Пайплайн: генерация → сохранение → чтение → анализ
 python main.py --kind sine --n 30 --save data/s.json
 python main.py --load data/s.json --window 3
 # Экспорт результата в CSV
 python main.py --kind trend --n 30 --export out.csv
 # Вариант 6: цена акции (случайное блуждание), просадка, SMA/EMA в CSV
 python main.py --kind walk --n 1000 --window 10
"""
from __future__ import annotations
import argparse
import csv
import random
import sys
from collections import deque
from typing import List, Optional, Tuple
from num_series import (
    random_series, sine_series, trend_series, summarize, load_series_auto, save_series_json,
    simple_moving_average, centered_moving_average, exponential_moving_average,
    benchmark_moving_average,
)

def stock_walk_series(n: int, seed: Optional[int] = None) -> List[float]:
    """Цена акции: p[0]=100; p[i]=p[i-1]*(1+uniform(-0.02, 0.02))."""
    if not isinstance(n, int) or isinstance(n, bool) or n <= 0:
        raise ValueError(
            f"n должно быть положительным целым, получено: {n!r} "
            "(причина: некорректная длина ряда)"
        )
    rng = random.Random(seed)
    prices = [100.0]
    for _ in range(n - 1):
        prices.append(prices[-1] * (1.0 + rng.uniform(-0.02, 0.02)))
    return prices

def max_drawdown(prices: List[float]) -> float:
    """Максимальная просадка: max(локальный максимум - последующий минимум)."""
    if not prices:
        raise ValueError("ряд пуст: просадка не определена")
    peak = prices[0]
    dd = 0.0
    for p in prices:
        if p > peak:
            peak = p
        elif peak - p > dd:
            dd = peak - p
    return dd

def sma_walk(data: List[float], k: int) -> List[float]:
    """SMA на deque с бегущей суммой. Краевой случай: k > n -> пустой список."""
    if not isinstance(k, int) or isinstance(k, bool) or k <= 0:
        raise ValueError(
            f"k должно быть положительным целым, получено: {k!r} "
            "(причина: некорректный размер окна)"
        )
    n = len(data)
    if k > n:
        return []
    result = []
    window = deque(maxlen=k)
    running_sum = 0.0
    for x in data:
        if len(window) == k:
            running_sum -= window[0]
        window.append(x)
        running_sum += x
        if len(window) == k:
            result.append(running_sum / k)
    return result

def write_sma_ema_csv(path: str, prices: List[float], k: int, alpha: float) -> str:
    """Один CSV: столбцы i, price, sma, ema. SMA выровнена по правому краю окна."""
    sma = sma_walk(prices, k)
    ema = exponential_moving_average(prices, alpha)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["i", "price", "sma", "ema"])
        for i, p in enumerate(prices):
            w.writerow([
                i,
                f"{p:.6f}",
                f"{sma[i - k + 1]:.6f}" if i >= k - 1 else "",
                f"{ema[i]:.6f}",
            ])
    return path

# ---------------------
# Источники данных
# ---------------------

def build_series(kind: str, n: int, seed: int) -> List[float]:
    """Генерирует ряд заданного типа.
    kind = "random" — равномерное распределение на [-50, 50];
    kind = "sine"   — синусоида с амплитудой 10, частотой 2 и шумом 1.5;
    kind = "trend"  — линейный тренд с шагом 1.0 и шумом 0.5;
    kind = "walk"   — цена акции: случайное блуждание p[i]=p[i-1]*(1+uniform(-0.02,0.02)).
    """
    if kind == "random":
        return random_series(n, low=-50, high=50, seed=seed)
    if kind == "sine":
        return sine_series(n, amplitude=10, frequency=2, noise=1.5, seed=seed)
    if kind == "trend":
        return trend_series(n, start=0, step=1.0, noise=0.5, seed=seed)
    if kind == "walk":
        return stock_walk_series(n, seed=seed)
    raise ValueError(f"Неизвестный тип ряда: {kind!r}")

def obtain_series(args: argparse.Namespace) -> Tuple[List[float], str]:
    """Возвращает (ряд, описание источника)."""
    if args.load:
        data = load_series_auto(args.load)
        return data, f"файл: {args.load}"

    data = build_series(args.kind, args.n, args.seed)
    return data, f"сгенерирован ({args.kind}, n={args.n}, seed={args.seed})"

# ---------------------
# Экспорт в CSV
# ---------------------

def export_series_csv(path: str, data: List[float]) -> None:
    """Экспорт ряда в CSV: столбцы i, value. Ошибки нормализуются в ValueError."""
    try:
        with open(path, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["i", "value"])
            for i, v in enumerate(data):
                w.writerow([i, v])
    except OSError as err:
        raise ValueError(f"Не удалось записать CSV {path}: {err}") from err

# ---------------------
# Печать
# ---------------------

def print_series(title: str, values: List[float], fmt: str = "{:>10.3f}") -> None:
    print(f"\n{title} (n={len(values)}):")
    print("  " + " ".join(fmt.format(v) for v in values))
def print_header(source: str) -> None:
    print("=" * 60)
    print(f"Источник данных: {source}")
    print("-" * 60)
def print_stats(stats: dict) -> None:
    print(f"Среднее арифметическое : {stats['mean']:>10.4f}")
    print(f"Медиана                : {stats['median']:>10.4f}")
    print(f"Размах (max - min)     : {stats['spread']:>10.4f}")
    print(f"min / max              : {stats['min']:>10.4f} / {stats['max']:.4f}")
def print_footer() -> None:
    print("=" * 60)
# ---------------------
# CLI
# ---------------------

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Алгоритмическая обработка числовых рядов",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
        epilog="Пример: python main.py --kind sine --n 20 --save data/s.json",
    )
    # источники
    parser.add_argument("--kind", choices=["random", "sine", "trend", "walk"], default="sine",
                        help="тип генерируемого ряда")
    parser.add_argument("--n", type=int, default=1000,
                        help="количество точек в ряде")
    parser.add_argument("--seed", type=int, default=42,
                        help="зерно ГПСЧ для воспроизводимости")
    parser.add_argument("--load", metavar="PATH",
                        help="загрузить ряд из файла (.json/.txt/.csv); "
                             "отменяет --kind/--n/--seed")
    # экспорт
    parser.add_argument("--save", metavar="PATH",
                        help="сохранить ряд в JSON-файл")
    parser.add_argument("--export", metavar="FILE",
                        help="экспортировать ряд в CSV (i, value)")
    # анализ
    parser.add_argument("--window", type=int, default=10,
                        help="размер окна (k) для скользящей средней")
    parser.add_argument("--alpha", type=float, default=0.3,
                        help="коэффициент сглаживания для EMA, 0 < alpha <= 1")
    # вариант 6: SMA и EMA в одном CSV
    parser.add_argument("--csv", metavar="PATH", default="out.csv",
                        help="файл CSV со столбцами i, price, sma, ema (для kind=walk)")
    # бенчмарк
    parser.add_argument(
        "--benchmark",
        action="store_true",
        help="замерить время выполнения SMA для list и deque",
    )
    return parser

def main(argv: Optional[List[str]] = None) -> int:
    """Точка входа. Возвращает код выхода (0 — успех, 1 — ошибка)."""
    args = build_parser().parse_args(argv)

    # --- 1. Получаем ряд ---
    try:
        data, source = obtain_series(args)
    except ValueError as err:
        print(f"Ошибка получения ряда: {err}", file=sys.stderr)
        return 1

    # --- 2. Сохраняем (до анализа — данные на диске даже при ошибке анализа) ---
    if args.save:
        meta = {"source": source}
        if not args.load:
            meta.update({"kind": args.kind, "seed": args.seed})
        try:
            save_series_json(data, args.save, meta=meta)
            print(f"[сохранено] {args.save} ({len(data)} точек)")
        except ValueError as err:
            print(f"Ошибка сохранения: {err}", file=sys.stderr)
            return 1

    if args.export:
        try:
            export_series_csv(args.export, data)
            print(f"[экспортировано] {args.export} ({len(data)} точек)")
        except ValueError as err:
            print(f"Ошибка экспорта: {err}", file=sys.stderr)
            return 1

    # --- 3. Анализ ---
    try:
        stats = summarize(data)
        if args.kind == "walk":
            sma = sma_walk(data, args.window)   # k > n -> пустой список
        else:
            sma = simple_moving_average(data, args.window)
        ema = exponential_moving_average(data, args.alpha)
        cma = (
            centered_moving_average(data, args.window)
            if args.window % 2 == 1 else None
        )
    except ValueError as err:
        print(f"Ошибка анализа: {err}", file=sys.stderr)
        return 1

    # --- 4. Вывод ---
    print_header(source)
    print_stats(stats)
    print_series("Исходный ряд", data)
    if args.kind == "walk":
        print(f"Максимальная просадка (max drawdown) : {max_drawdown(data):>10.4f}")
        if not sma:
            print(f"Предупреждение: окно k={args.window} больше длины ряда "
                  f"n={len(data)} — SMA вернула пустой список")
    print_series(f"SMA (window={args.window})", sma)
    print_series(f"EMA (alpha={args.alpha})", ema)
    if cma is not None:
        print_series(f"Центрированное MA (window={args.window})", cma)

    # --- Вариант 6: SMA и EMA в одном CSV ---
    if args.kind == "walk":
        try:
            write_sma_ema_csv(args.csv, data, args.window, args.alpha)
            print(f"[csv] {args.csv}: столбцы i, price, sma, ema")
        except (ValueError, OSError) as err:
            print(f"Ошибка записи CSV: {err}", file=sys.stderr)
            return 1

    # --- 5. Бенчмарк (перед print_footer()) ---
    if args.benchmark:
        print("-" * 60)
        print("Замер времени выполнения SMA (среднее за 1000 повторов):")
        timings = benchmark_moving_average(data, args.window, repeats=1000)
        print(f" list : {timings['list']:.8f} с")
        print(f" deque : {timings['deque']:.8f} с")
        print(f" отношение (list/deque): {timings['list']/timings['deque']:.2f}")
    print_footer()
    return 0

if __name__ == "__main__":
    raise SystemExit(main())