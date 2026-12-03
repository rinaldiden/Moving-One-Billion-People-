@echo off
REM Flash ESP32 via WiFi (OTA) da Windows - nessun cavo USB.
REM Requisiti: arduino-cli + core esp32 + Python, stessa rete WiFi dell'ESP32, esp32_wifi\secrets.h (locale, fuori da git).
REM Uso:  set OTA_PASS=...  poi  flash_ota.bat [IP]     (default: esp32.local, come flash_ota.sh)
REM Sicurezza (repo pubblico): nessun IP e nessuna password qui; la password OTA e' nel Portachiavi del Mac (asmile-esp32-ota).

setlocal
set IP=%1
if "%IP%"=="" set IP=esp32.local
if "%OTA_PASS%"=="" ( echo manca OTA_PASS: set OTA_PASS=... prima di lanciare & exit /b 1 )
set FQBN=esp32:esp32:esp32
set SKETCH=%~dp0esp32_wifi

echo >> compilo %SKETCH%
arduino-cli compile --fqbn %FQBN% "%SKETCH%"
if errorlevel 1 ( echo COMPILAZIONE FALLITA & exit /b 1 )

echo >> flash OTA su %IP%
arduino-cli upload -p %IP% --fqbn %FQBN% --upload-field password=%OTA_PASS% "%SKETCH%"
if errorlevel 1 ( echo FLASH FALLITO & exit /b 1 )

echo >> fatto. Apri nel browser:  http://%IP%/
endlocal
