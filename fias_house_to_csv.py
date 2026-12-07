#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""AS_HOUSE*.XML (ФИАС) -> CSV быстрым встроенным iterparse.

При запуске спрашивает кодировку:
UTF-8 (по умолчанию) или cp1251. Кодировку можно задать флагом -e.

Файл ищется по началу имени AS_HOUSE в папке запуска и рядом
со скриптом. Если файла нет - скрипт попросит указать путь.

Примеры:
    python fias_house_to_csv.py
    python fias_house_to_csv.py -e cp1251
    python fias_house_to_csv.py -i "D:\\FIAS\\AS_HOUSE_20261201_....XML"
    python fias_house_to_csv.py -o house.csv --bom
"""

from __future__ import annotations

import sys

import fias_iterparse


PREFIX = "AS_HOUSE"
ROOT_TAG = "<Houses"
ROWS_PATH = "/Houses/House"


COLUMNS = [
    ("POSTALCODE", "@POSTALCODE"),
    ("IFNSFL", "@IFNSFL"),
    ("TERRIFNSFL", "@TERRIFNSFL"),
    ("IFNSUL", "@IFNSUL"),
    ("TERRIFNSUL", "@TERRIFNSUL"),
    ("OKATO", "@OKATO"),
    ("OKTMO", "@OKTMO"),
    ("UPDATEDATE", "@UPDATEDATE"),
    ("HOUSENUM", "@HOUSENUM"),
    ("ESTSTATUS", "@ESTSTATUS"),
    ("BUILDNUM", "@BUILDNUM"),
    ("STRUCNUM", "@STRUCNUM"),
    ("STRSTATUS", "@STRSTATUS"),
    ("HOUSEID", "@HOUSEID"),
    ("HOUSEGUID", "@HOUSEGUID"),
    ("AOGUID", "@AOGUID"),
    ("STARTDATE", "@STARTDATE"),
    ("ENDDATE", "@ENDDATE"),
    ("STATSTATUS", "@STATSTATUS"),
    ("COUNTER", "@COUNTER"),
    ("DIVTYPE", "@DIVTYPE"),
]


def main(argv=None) -> int:
    return fias_iterparse.main(
        prefix=PREFIX,
        root_tag=ROOT_TAG,
        rows_path=ROWS_PATH,
        columns=COLUMNS,
        description=(
            "Быстрая конвертация справочника ФИАС AS_HOUSE "
            "(дома) из XML в CSV встроенным iterparse. "
            "Кодировка: UTF-8 или cp1251."
        ),
        argv=argv,
    )


if __name__ == "__main__":
    sys.exit(main())
