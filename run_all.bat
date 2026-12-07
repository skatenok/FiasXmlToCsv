@echo off
rem run_all.bat is saved in OEM cp866 for the Russian Windows console.
rem If you edit this file, keep the cp866 encoding.
setlocal EnableExtensions
title FIAS XML to CSV - run both scripts

set "ROOT=%~dp0"
set "SCRIPT_DIR=%ROOT%"

where py >nul 2>&1
if not errorlevel 1 (
    set "PY=py"
) else (
    set "PY=python"
)

"%PY%" --version >nul 2>&1
if errorlevel 1 (
    echo.
    echo Не найден Python. Установите Python 3.8+ или добавьте его в PATH.
    pause
    exit /b 1
)

echo ============================================================
echo   ФИАС: XML -^> CSV, запуск обоих справочников
echo ============================================================
echo.

echo Папка с XML. Enter - искать автоматически в папке запуска
echo и рядом со скриптами. Можно перетащить папку в это окно.
set "INPUT_ARGS="
set "INPUT_DIR="
set /p "INPUT_DIR=Папка: "
if not defined INPUT_DIR goto input_ready
set "INPUT_DIR=%INPUT_DIR:"=%"
if not defined INPUT_DIR goto input_ready
if not exist "%INPUT_DIR%\." goto input_missing
set "INPUT_ARGS=-i "%INPUT_DIR%""
goto input_ready

:input_missing
echo Папка не найдена: "%INPUT_DIR%"
echo Будет выполнен автоматический поиск XML.

:input_ready
echo.

set "ENC=utf-8"
echo Кодировка CSV:
echo   1. UTF-8  [по умолчанию]
echo   2. cp1251
set "ENC_CHOICE="
set /p "ENC_CHOICE=Выбор [1]: "
set "ENC_CHOICE=%ENC_CHOICE: =%"
if "%ENC_CHOICE%"=="2" set "ENC=cp1251"
echo.

set "HDR=yes"
echo Заголовки столбцов:
echo   1. Оставить  [по умолчанию]
echo   2. Не писать
set "HDR_CHOICE="
set /p "HDR_CHOICE=Выбор [1]: "
set "HDR_CHOICE=%HDR_CHOICE: =%"
if "%HDR_CHOICE%"=="2" set "HDR=no"
echo.

set "DELIM=;"
echo Разделитель CSV:
echo   1. ;  [по умолчанию]
echo   2. ,
set "DELIM_CHOICE="
set /p "DELIM_CHOICE=Выбор [1]: "
set "DELIM_CHOICE=%DELIM_CHOICE: =%"
if "%DELIM_CHOICE%"=="2" set "DELIM=,"
echo.

set "BOM=no"
echo BOM:
echo   1. Нет  [по умолчанию]
echo   2. Да, для Excel
set "BOM_CHOICE="
set /p "BOM_CHOICE=Выбор [1]: "
set "BOM_CHOICE=%BOM_CHOICE: =%"
if "%BOM_CHOICE%"=="2" set "BOM=yes"
echo.

set "OVER=no"
echo Существующий CSV:
echo   1. Спросить у скрипта  [по умолчанию]
echo   2. Перезаписать без вопроса
set "OVER_CHOICE="
set /p "OVER_CHOICE=Выбор [1]: "
set "OVER_CHOICE=%OVER_CHOICE: =%"
if "%OVER_CHOICE%"=="2" set "OVER=yes"
echo.

set "ARGS="
if "%ENC%"=="cp1251" set "ARGS=%ARGS% -e cp1251"
if "%HDR%"=="no" set "ARGS=%ARGS% --no-header"
if "%DELIM%"=="," set "ARGS=%ARGS% -d ,"
if "%BOM%"=="yes" set "ARGS=%ARGS% -b"
if "%OVER%"=="yes" set "ARGS=%ARGS% -y"
if defined INPUT_ARGS set "ARGS=%ARGS% %INPUT_ARGS%"

echo ============================================================
echo   Параметры
echo ============================================================
if defined INPUT_DIR echo Папка XML  : "%INPUT_DIR%"
if not defined INPUT_DIR echo Папка XML  : автопоиск
echo Кодировка  : %ENC%
if "%HDR%"=="yes" echo Заголовки  : да
if "%HDR%"=="no" echo Заголовки  : нет
echo Разделитель: %DELIM%
echo BOM        : %BOM%
if "%OVER%"=="yes" echo Перезапись : да
if "%OVER%"=="no" echo Перезапись : спросить у скрипта
echo ============================================================
echo.

echo === AS_ADDROBJ ===
"%PY%" "%SCRIPT_DIR%fias_addrobj_to_csv.py" %ARGS%
set "RC1=%ERRORLEVEL%"

echo.
echo === AS_HOUSE ===
"%PY%" "%SCRIPT_DIR%fias_house_to_csv.py" %ARGS%
set "RC2=%ERRORLEVEL%"

echo.
echo ============================================================
if "%RC1%"=="0" (echo AS_ADDROBJ: OK) else (echo AS_ADDROBJ: ошибка %RC1%)
if "%RC2%"=="0" (echo AS_HOUSE: OK) else (echo AS_HOUSE: ошибка %RC2%)
echo ============================================================
echo.

pause
if not "%RC1%"=="0" exit /b %RC1%
if not "%RC2%"=="0" exit /b %RC2%
exit /b 0
