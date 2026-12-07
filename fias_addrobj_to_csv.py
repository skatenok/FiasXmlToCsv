#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""AS_ADDROBJ*.XML (ФИАС) -> CSV быстрым встроенным iterparse.

При запуске спрашивает кодировку:
UTF-8 (по умолчанию) или cp1251. Кодировку можно задать флагом -e.

Файл ищется по началу имени AS_ADDROBJ в папке запуска и рядом
со скриптом. Если файла нет - скрипт попросит указать путь.

Примеры:
    python fias_addrobj_to_csv.py
    python fias_addrobj_to_csv.py -e cp1251
    python fias_addrobj_to_csv.py -i "D:\\FIAS\\AS_ADDROBJ_20261201_....XML"
    python fias_addrobj_to_csv.py -o addrobj.csv --bom
"""

from __future__ import annotations

import sys

import fias_iterparse


PREFIX = "AS_ADDROBJ"
ROOT_TAG = "<AddressObjects"
ROWS_PATH = "/AddressObjects/Object"


COLUMNS = [
    ("AOGUID", "@AOGUID"),
    ("FORMALNAME", "@FORMALNAME"),
    ("REGIONCODE", "@REGIONCODE"),
    ("AUTOCODE", "@AUTOCODE"),
    ("AREACODE", "@AREACODE"),
    ("CITYCODE", "@CITYCODE"),
    ("CTARCODE", "@CTARCODE"),
    ("PLACECODE", "@PLACECODE"),
    ("PLANCODE", "@PLANCODE"),
    ("STREETCODE", "@STREETCODE"),
    ("EXTRCODE", "@EXTRCODE"),
    ("SEXTCODE", "@SEXTCODE"),
    ("OFFNAME", "@OFFNAME"),
    ("IFNSFL", "@IFNSFL"),
    ("IFNSUL", "@IFNSUL"),
    ("OKATO", "@OKATO"),
    ("OKTMO", "@OKTMO"),
    ("UPDATEDATE", "@UPDATEDATE"),
    ("SHORTNAME", "@SHORTNAME"),
    ("AOLEVEL", "@AOLEVEL"),
    ("PARENTGUID", "@PARENTGUID"),
    ("AOID", "@AOID"),
    ("NEXTID", "@NEXTID"),
    ("CODE", "@CODE"),
    ("ACTSTATUS", "@ACTSTATUS"),
    ("OPERSTATUS", "@OPERSTATUS"),
    ("CURRSTATUS", "@CURRSTATUS"),
    ("STARTDATE", "@STARTDATE"),
    ("ENDDATE", "@ENDDATE"),
    ("LIVESTATUS", "@LIVESTATUS"),
    ("DIVTYPE", "@DIVTYPE"),
]


def main(argv=None) -> int:
    return fias_iterparse.main(
        prefix=PREFIX,
        root_tag=ROOT_TAG,
        rows_path=ROWS_PATH,
        columns=COLUMNS,
        description=(
            "Быстрая конвертация справочника ФИАС AS_ADDROBJ "
            "(адресные объекты) из XML в CSV встроенным iterparse. "
            "Кодировка: UTF-8 или cp1251."
        ),
        argv=argv,
    )


if __name__ == "__main__":
    sys.exit(main())
