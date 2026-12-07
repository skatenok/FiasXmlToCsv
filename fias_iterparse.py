#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Общая часть быстрых конвертеров ФИАС XML -> CSV (встроенный iterparse).

Скрипты этой папки не используют xml2csv.exe.
При запуске спрашивают кодировку CSV: UTF-8 или cp1251.

Модуль сам не запускается. Его используют:
    fias_addrobj_to_csv.py  (AS_ADDROBJ)
    fias_house_to_csv.py    (AS_HOUSE)
"""

from __future__ import annotations

import argparse
import codecs
import csv
import os
import re
import sys
import time
import traceback
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Optional, Sequence, Tuple


DEFAULT_DELIMITER = ";"
ENCODING_UTF8 = "utf-8"
ENCODING_CP1251 = "cp1251"
CP1251_ERROR_HANDLER = "fias_cp1251_replace"

# GUID в имени выгрузки: AS_ADDROBJ_20261201_5e6bbf60-c29b-...XML
UUID_RE = re.compile(
    r"_[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}",
    re.IGNORECASE,
)


def eprint(*args, **kwargs) -> None:
    print(*args, file=sys.stderr, **kwargs)


def human_size(num_bytes: float) -> str:
    num = float(num_bytes)
    for unit in ("Б", "КБ", "МБ", "ГБ", "ТБ"):
        if num < 1024 or unit == "ТБ":
            if unit == "Б":
                return f"{int(num)} {unit}"
            return f"{num:.1f} {unit}"
        num /= 1024.0
    return f"{num:.1f} ТБ"


def format_duration(seconds: float) -> str:
    seconds = int(seconds)
    hours, remainder = divmod(seconds, 3600)
    minutes, secs = divmod(remainder, 60)
    if hours:
        return f"{hours} ч {minutes:02d} мин {secs:02d} с"
    if minutes:
        return f"{minutes} мин {secs:02d} с"
    return f"{secs} с"


def encoding_title(encoding: str) -> str:
    return "UTF-8" if encoding == ENCODING_UTF8 else "cp1251"


def _file_size(path: Path) -> int:
    try:
        return path.stat().st_size
    except OSError:
        return 0


def _mtime(path: Path) -> float:
    try:
        return path.stat().st_mtime
    except OSError:
        return 0.0


def _sort_key(path: Path) -> Tuple[float, str]:
    # Если время изменения одинаковое (например, файлы распакованы разом),
    # более новая выгрузка обычно выше по имени: AS_ADDROBJ_20261201_...
    return (_mtime(path), path.name.lower())


def _match_name(name: str, prefix: str) -> bool:
    """AS_HOUSE_20261201_xxx.XML -> True, AS_HOUSEINT_xxx.XML -> False."""
    upper = name.upper()
    if not upper.endswith(".XML"):
        return False
    if not upper.startswith(prefix.upper()):
        return False
    rest = upper[len(prefix):]
    return rest == ".XML" or rest.startswith("_")


def default_output_path(xml_path: Path) -> Path:
    """AS_ADDROBJ_20261201_<guid>.XML -> AS_ADDROBJ_20261201.csv."""
    stem = UUID_RE.sub("", xml_path.stem)
    stem = re.sub(r"_+", "_", stem).strip("_")
    if not stem:
        stem = xml_path.stem
    return xml_path.with_name(stem + ".csv")


def find_files(directory: Path, prefix: str) -> list[Path]:
    found: list[Path] = []
    try:
        entries = list(directory.iterdir())
    except OSError:
        return found

    for entry in entries:
        try:
            if entry.is_file() and _match_name(entry.name, prefix):
                found.append(entry)
        except OSError:
            continue

    found.sort(key=_sort_key, reverse=True)
    return found


def search_dirs() -> list[Path]:
    """Папка запуска + папка, где лежит скрипт."""
    dirs: list[Path] = [Path.cwd()]

    script_dir = Path(__file__).resolve().parent
    if script_dir != Path.cwd():
        dirs.append(script_dir)

    unique: list[Path] = []
    seen: set[str] = set()
    for directory in dirs:
        key = str(directory).lower()
        if key not in seen:
            seen.add(key)
            unique.append(directory)
    return unique


def choose_file(files: Sequence[Path], prefix: str) -> Path:
    if len(files) == 1:
        return files[0]

    print(f"Найдено несколько файлов {prefix}*.XML:")
    for index, path in enumerate(files, 1):
        newest = " (самый новый)" if index == 1 else ""
        print(f"  {index}. {path.name} - {human_size(_file_size(path))}{newest}")

    if not sys.stdin.isatty():
        eprint(f"Нет консоли для выбора, беру самый новый: {files[0].name}")
        return files[0]

    while True:
        try:
            raw = input(f"Выберите номер 1-{len(files)} [1]: ").strip()
        except EOFError:
            eprint(f"Нет ввода для выбора, беру самый новый: {files[0].name}")
            return files[0]
        if not raw:
            return files[0]
        if raw.isdigit() and 1 <= int(raw) <= len(files):
            return files[int(raw) - 1]
        print("Введите номер из списка.")


def prompt_for_file(prefix: str) -> Optional[Path]:
    print()
    print(f"Файл {prefix}*.XML не найден.")
    print("Укажите путь к XML-файлу или к папке, в которой он лежит.")
    print("Можно перетащить файл или папку в это окно. Пустая строка - выход.")

    for _ in range(3):
        try:
            raw = input("Путь: ").strip()
        except EOFError:
            return None

        raw = raw.strip('"').strip("'").strip()
        if not raw:
            return None

        path = Path(raw).expanduser()
        if path.is_dir():
            found = find_files(path, prefix)
            if found:
                return choose_file(found, prefix)
            print(f"В папке {path} нет файлов, начинающихся с {prefix}_.")
            continue

        if path.is_file():
            if not _match_name(path.name, prefix):
                print(f"Внимание: имя файла не похоже на {prefix}_*.XML, но продолжаю.")
            return path

        print(f"Путь не найден: {path}")

    return None


def resolve_input(input_arg: Optional[str], prefix: str) -> Path:
    if input_arg:
        path = Path(input_arg).expanduser()
        if path.is_dir():
            found = find_files(path, prefix)
            if not found:
                raise SystemExit(f"В папке {path} нет файлов {prefix}*.XML.")
            return choose_file(found, prefix)
        if not path.is_file():
            raise SystemExit(f"Файл не найден: {path}")
        return path

    candidates: list[Path] = []
    seen: set[str] = set()
    for directory in search_dirs():
        for path in find_files(directory, prefix):
            key = str(path).lower()
            if key not in seen:
                seen.add(key)
                candidates.append(path)

    candidates.sort(key=_sort_key, reverse=True)
    if candidates:
        return choose_file(candidates, prefix)

    print(
        f"В папке запуска ({Path.cwd()}) и рядом со скриптом "
        f"файл {prefix}*.XML не найден."
    )
    found = prompt_for_file(prefix)
    if found is None:
        raise SystemExit("Файл не выбран. Выход.")
    return found


def choose_encoding(requested: Optional[str], quiet: bool) -> str:
    if requested:
        return requested

    if quiet or not sys.stdin.isatty():
        return ENCODING_UTF8

    print()
    print("Кодировка CSV:")
    print("  1. UTF-8  (по умолчанию; для PostgreSQL/MySQL)")
    print("  2. cp1251 (Windows-1251; для старых систем и Excel)")

    while True:
        try:
            raw = input("Выберите 1 или 2 [1]: ").strip().lower()
        except EOFError:
            return ENCODING_UTF8

        if raw in ("", "1", "utf-8", "utf8", "utf"):
            return ENCODING_UTF8
        if raw in ("2", "cp1251", "windows-1251", "win1251", "1251"):
            return ENCODING_CP1251
        print("Введите 1 или 2.")


def check_content(path: Path, root_tag: str) -> None:
    try:
        with path.open("rb") as stream:
            head = stream.read(65536).decode("utf-8", "ignore")
    except OSError:
        return

    if root_tag not in head:
        eprint(
            f"Внимание: в начале файла не найден {root_tag}. "
            "Возможно, выбран другой справочник."
        )


def check_xml_end(path: Path, root_tag: str) -> Optional[str]:
    """Проверяет, что файл заканчивается закрывающим тегом корня.

    Возвращает описание проблемы или None, если конец выглядит нормально.
    """
    closing_tag = "</" + root_tag.lstrip("<") + ">"
    try:
        with path.open("rb") as stream:
            stream.seek(0, os.SEEK_END)
            size = stream.tell()
            stream.seek(max(0, size - 4096))
            tail = stream.read().decode("utf-8", "ignore")
    except OSError:
        return None

    if closing_tag in tail:
        return None

    return (
        f"файл не заканчивается тегом {closing_tag}. "
        "Похоже, XML обрезан или скачан не полностью."
    )


def confirm_overwrite(output: Path, overwrite: bool) -> None:
    if overwrite or not output.exists():
        return

    if not sys.stdin.isatty():
        raise SystemExit(
            f"Файл уже существует: {output}\n"
            "Укажите другой путь через -o или добавьте --overwrite."
        )

    answer = input(f"Файл {output} уже существует. Перезаписать? [y/N]: ").strip().lower()
    if answer not in ("y", "yes", "д", "да"):
        raise SystemExit("Отменено.")


def _decode_delimiter(value: str) -> str:
    if value == r"\t":
        return "\t"
    if len(value) != 1:
        raise SystemExit(
            "Разделитель должен быть одним символом. "
            'Для табуляции используйте -d "\\t".'
        )
    return value


class _EncodingStats:
    __slots__ = ("replaced", "samples")

    def __init__(self) -> None:
        self.replaced = 0
        self.samples: list[str] = []


def _install_cp1251_handler(stats: _EncodingStats) -> None:
    """Заменяет символы, которых нет в cp1251, на '?' и считает их."""

    def handler(exc):
        if not isinstance(exc, UnicodeEncodeError):
            raise exc

        text = exc.object[exc.start:exc.end]
        stats.replaced += len(text)
        for char in text:
            if char not in stats.samples and len(stats.samples) < 10:
                stats.samples.append(char)
        return ("?" * len(text), exc.end)

    codecs.register_error(CP1251_ERROR_HANDLER, handler)


class _CountingReader:
    def __init__(self, raw) -> None:
        self._raw = raw
        self.bytes_read = 0

    def read(self, size: int = -1) -> bytes:
        chunk = self._raw.read(size)
        self.bytes_read += len(chunk)
        return chunk


def error_log_path(output_path: Path) -> Path:
    return output_path.with_name(output_path.name + ".error.log")


def _short_attrs(elem) -> str:
    try:
        parts = [f'{key}="{value}"' for key, value in elem.attrib.items()]
    except Exception:
        return "<не удалось прочитать атрибуты>"

    text = " ".join(parts)
    if len(text) > 2000:
        return text[:2000] + "..."
    return text


def report_error(
    *,
    log_path: Path,
    xml_path: Path,
    output_path: Path,
    rows: int,
    exc: BaseException,
    context: str = "",
) -> None:
    position = getattr(exc, "position", None)

    lines = [
        "=" * 72,
        "ОШИБКА КОНВЕРТАЦИИ",
        "=" * 72,
        f"Дата        : {time.strftime('%Y-%m-%d %H:%M:%S')}",
        f"XML         : {xml_path}",
        f"CSV         : {output_path}",
        f"Строк в CSV : {rows}",
        f"Тип ошибки  : {type(exc).__name__}",
        f"Сообщение   : {exc}",
    ]

    if context:
        lines.append(f"Контекст    : {context}")
    if position:
        lines.append(f"Строка XML  : {position[0]}")
        lines.append(f"Позиция XML : {position[1]}")
    if isinstance(exc, OSError):
        if exc.filename is not None:
            lines.append(f"Файл ошибки : {exc.filename}")
        if exc.errno is not None:
            lines.append(f"errno       : {exc.errno}")
        winerror = getattr(exc, "winerror", None)
        if winerror is not None:
            lines.append(f"winerror    : {winerror}")
        if exc.strerror:
            lines.append(f"Причина     : {exc.strerror}")
    if isinstance(exc, ET.ParseError):
        lines.append("")
        lines.append(
            "Подсказка: XML-файл может быть обрезан или повреждён. "
            "Проверьте, что он скачан полностью."
        )

    lines.append("")
    lines.append("Трассировка:")
    lines.append(traceback.format_exc())

    log_written = False
    try:
        log_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        log_written = True
    except OSError:
        pass

    eprint("")
    eprint("=" * 72)
    eprint("ОШИБКА КОНВЕРТАЦИИ")
    eprint("=" * 72)
    eprint(f"XML        : {xml_path}")
    eprint(f"CSV        : {output_path}")
    eprint(f"Строк в CSV: {rows}")
    eprint(f"Ошибка     : {type(exc).__name__}: {exc}")
    if context:
        eprint(f"Контекст   : {context}")
    if position:
        eprint(f"Строка XML : {position[0]}, позиция: {position[1]}")
    if isinstance(exc, OSError):
        if exc.filename is not None:
            eprint(f"Файл ошибки: {exc.filename}")
        if exc.strerror:
            eprint(f"Причина    : {exc.strerror}")
    if isinstance(exc, ET.ParseError):
        eprint(
            "Подсказка  : XML-файл может быть обрезан или повреждён. "
            "Проверьте, что он скачан полностью."
        )
    if log_written:
        eprint(f"Подробности: {log_path}")
    eprint("=" * 72)


def run_conversion(
    xml_path: Path,
    output_path: Path,
    rows_path: str,
    columns: Sequence[Tuple[str, str]],
    encoding: str,
    write_header: bool,
    delimiter: str,
    bom: bool,
    quiet: bool,
) -> int:
    element_name = rows_path.rstrip("/").rsplit("/", 1)[-1]
    attr_names: list[str] = []

    for header, value_path in columns:
        if not value_path.startswith("@"):
            raise SystemExit(
                f"Колонка {header}: поддерживаются только атрибуты (@ИМЯ), "
                f"а задан путь {value_path}."
            )
        attr_names.append(value_path[1:])

    delimiter_char = _decode_delimiter(delimiter)

    if bom and encoding == ENCODING_CP1251:
        eprint("BOM не используется для cp1251 - флаг --bom игнорируется.")
        bom = False

    open_encoding = "utf-8-sig" if bom else encoding
    stats: Optional[_EncodingStats] = None
    error_mode = "strict"
    if encoding == ENCODING_CP1251:
        stats = _EncodingStats()
        _install_cp1251_handler(stats)
        error_mode = CP1251_ERROR_HANDLER

    show_progress = (not quiet) and sys.stderr.isatty()
    started = time.monotonic()
    last_update = started
    rows = 0
    raw_stream = None
    counting = None
    log_path = error_log_path(output_path)

    # Убираем лог предыдущего запуска: при успешной конвертации он не нужен.
    try:
        log_path.unlink()
    except FileNotFoundError:
        pass
    except OSError:
        pass

    try:
        raw_stream = xml_path.open("rb")
        counting = _CountingReader(raw_stream)

        with output_path.open(
            "w", encoding=open_encoding, errors=error_mode, newline=""
        ) as out:
            writer = csv.writer(out, delimiter=delimiter_char)
            if write_header:
                writer.writerow([header for header, _ in columns])

            context = ET.iterparse(counting, events=("end",))
            root = None

            for _event, elem in context:
                if elem.tag != element_name:
                    continue

                try:
                    writer.writerow(
                        [elem.attrib.get(name, "") for name in attr_names]
                    )
                except Exception as exc:
                    report_error(
                        log_path=log_path,
                        xml_path=xml_path,
                        output_path=output_path,
                        rows=rows,
                        exc=exc,
                        context=(
                            f"строка {rows + 1}, элемент <{element_name}>, "
                            f"атрибуты: {_short_attrs(elem)}"
                        ),
                    )
                    return 1

                elem.clear()
                rows += 1

                # Периодически отпускаем накопленные пустые элементы,
                # иначе на больших файлах память всё равно растёт.
                if rows % 100_000 == 0:
                    if root is None:
                        root = context.root
                    if root is not None:
                        root.clear()

                now = time.monotonic()
                if show_progress and now - last_update >= 2.0:
                    last_update = now
                    elapsed = max(now - started, 0.001)
                    sys.stderr.write(
                        f"\rПрочитано: {human_size(counting.bytes_read)}  "
                        f"(строк: {rows}, "
                        f"{human_size(counting.bytes_read / elapsed)}/с)"
                    )
                    sys.stderr.flush()

    except ET.ParseError as exc:
        report_error(
            log_path=log_path,
            xml_path=xml_path,
            output_path=output_path,
            rows=rows,
            exc=exc,
            context="разбор XML",
        )
        return 1
    except OSError as exc:
        report_error(
            log_path=log_path,
            xml_path=xml_path,
            output_path=output_path,
            rows=rows,
            exc=exc,
            context="чтение XML или запись CSV",
        )
        return 1
    except KeyboardInterrupt:
        eprint("\nПрервано пользователем.")
        return 130
    except Exception as exc:
        report_error(
            log_path=log_path,
            xml_path=xml_path,
            output_path=output_path,
            rows=rows,
            exc=exc,
            context="непредвиденная ошибка",
        )
        return 1
    finally:
        if raw_stream is not None:
            raw_stream.close()
        if show_progress:
            sys.stderr.write("\r" + " " * 70 + "\r")
            sys.stderr.flush()

    if rows == 0:
        eprint(f"Внимание: в файле не найдено записей <{element_name}>.")

    if stats is not None and stats.replaced:
        eprint(
            f"Внимание: символов, отсутствующих в cp1251: {stats.replaced}. "
            "Они заменены на '?'."
        )
        if stats.samples:
            samples = ", ".join(
                char.encode("unicode_escape").decode("ascii")
                for char in stats.samples
            )
            eprint("Примеры: " + samples)

    if not quiet:
        print(f"Строк в CSV: {rows}")

    return 0


def _encoding_arg(value: str) -> str:
    key = value.strip().lower().replace("_", "-")
    aliases = {
        "utf-8": ENCODING_UTF8,
        "utf8": ENCODING_UTF8,
        "utf": ENCODING_UTF8,
        "cp1251": ENCODING_CP1251,
        "windows-1251": ENCODING_CP1251,
        "win1251": ENCODING_CP1251,
        "1251": ENCODING_CP1251,
    }
    if key not in aliases:
        raise argparse.ArgumentTypeError("допустимые значения: utf-8 или cp1251")
    return aliases[key]


def build_parser(prefix: str, description: str) -> argparse.ArgumentParser:
    script_name = Path(sys.argv[0]).name
    parser = argparse.ArgumentParser(
        description=description,
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Примеры:\n"
            f"  python {script_name}\n"
            f"  python {script_name} -e cp1251\n"
            f'  python {script_name} -i "D:\\FIAS\\{prefix}_20261201_....XML"\n'
            f"  python {script_name} -o result.csv -d ,\n"
        ),
    )
    parser.add_argument(
        "-i",
        "--input",
        help=(
            "XML-файл или папка с ним. По умолчанию файл ищется по началу "
            f"имени {prefix} в папке запуска и рядом со скриптом."
        ),
    )
    parser.add_argument(
        "-o",
        "--output",
        help="CSV-файл. По умолчанию рядом с XML; GUID из имени убирается.",
    )
    parser.add_argument(
        "--no-header",
        action="store_true",
        help="Не записывать строку заголовков в CSV (по умолчанию заголовки есть).",
    )
    parser.add_argument(
        "-e",
        "--encoding",
        type=_encoding_arg,
        help=(
            "Кодировка CSV: utf-8 или cp1251. "
            "Если не указана, скрипт спросит при запуске (по умолчанию UTF-8)."
        ),
    )
    parser.add_argument(
        "-d",
        "--delimiter",
        default=DEFAULT_DELIMITER,
        help=f"Разделитель CSV (по умолчанию {DEFAULT_DELIMITER!r}).",
    )
    parser.add_argument(
        "-b",
        "--bom",
        action="store_true",
        help="Добавить BOM для UTF-8 (пригодится для Excel). Для cp1251 игнорируется.",
    )
    parser.add_argument(
        "-y",
        "--overwrite",
        action="store_true",
        help="Перезаписать существующий CSV без вопроса.",
    )
    parser.add_argument(
        "-q",
        "--quiet",
        action="store_true",
        help="Не показывать баннер, прогресс и вопрос о кодировке (UTF-8).",
    )
    return parser


def main(
    *,
    prefix: str,
    root_tag: str,
    rows_path: str,
    columns: Sequence[Tuple[str, str]],
    description: str,
    argv: Optional[Sequence[str]] = None,
) -> int:
    parser = build_parser(prefix, description)
    args = parser.parse_args(argv)

    encoding = choose_encoding(args.encoding, args.quiet)
    xml_path = resolve_input(args.input, prefix)

    output_path = (
        Path(args.output).expanduser()
        if args.output
        else default_output_path(xml_path)
    )

    try:
        if output_path.resolve() == xml_path.resolve():
            raise SystemExit("Путь CSV совпадает с путём XML. Укажите другой файл через -o.")
    except OSError:
        pass

    check_content(xml_path, root_tag)

    end_problem = check_xml_end(xml_path, root_tag)
    if end_problem:
        eprint("=" * 72)
        eprint("ОШИБКА: XML-файл повреждён или обрезан")
        eprint("=" * 72)
        eprint(f"Файл       : {xml_path}")
        eprint(f"Размер     : {human_size(_file_size(xml_path))}")
        eprint(f"Причина    : {end_problem}")
        eprint("Конвертация не запущена. Скачайте XML-файл заново.")
        eprint("=" * 72)
        return 1

    confirm_overwrite(output_path, args.overwrite)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    if not args.quiet:
        print("=" * 72)
        print(f"Справочник : {prefix}")
        print(f"XML        : {xml_path}")
        print(f"Размер XML : {human_size(_file_size(xml_path))}")
        print(f"CSV        : {output_path}")
        print(f"Кодировка  : {encoding_title(encoding)}")
        print(f"Заголовки  : {'нет' if args.no_header else 'да'}")
        print(f"Разделитель: {args.delimiter}")
        print("Движок     : Python iterparse")
        print("=" * 72)

    started = time.monotonic()
    exit_code = run_conversion(
        xml_path,
        output_path,
        rows_path,
        columns,
        encoding,
        not args.no_header,
        args.delimiter,
        args.bom,
        args.quiet,
    )
    elapsed = time.monotonic() - started

    if exit_code != 0:
        if exit_code == 130:
            eprint("Конвертация прервана.")
        else:
            eprint(f"Ошибка: конвертация завершилась с кодом {exit_code}.")
        eprint(f"Незавершённый CSV: {output_path}")
        return exit_code

    size = _file_size(output_path)
    if not args.quiet:
        print(f"Готово за {format_duration(elapsed)}.")
        print(f"CSV: {output_path} ({human_size(size)})")
        if elapsed > 0:
            print(f"Средняя скорость записи: {human_size(size / elapsed)}/с")

    return 0
