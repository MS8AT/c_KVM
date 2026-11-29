# OSKVM

Этот стенд переносит программные наработки NanoKVM на обычный Windows-ПК до покупки устройства.

Сохраняются:

- официальный PicoClaw в Docker;
- MCP-инструменты `kvm_screenshot` и `kvm_actions`;
- нормализованные координаты мыши `[0,1]`;
- цикл «снимок → действие → проверочный снимок»;
- адаптированный профиль `AGENT.md` с правилами NanoKVM и 1С 7.7.

Временно заменяются:

- HDMI/libkvm → снимок интерактивного рабочего стола Windows;
- `/dev/hidg0..2` → Windows `SendInput`.

## Ограничения

Это проверяет поведение AI в Windows и 1С, но не проверяет BIOS/UEFI, аппаратный HDMI-захват, USB HID, работу при заблокированном Windows и независимость от ОС. Скрипт не может управлять UAC Secure Desktop.

## Запуск

Установите единственную Python-зависимость и выполните локальную проверку:

```powershell
python -m pip install -r requirements.txt
.\scripts\Test-OSKVM.ps1
python .\scripts\test_streamable_http_contract.py
```

The focused Python check verifies that Streamable HTTP JSON-RPC requests return
`200` with a response body while accepted notifications return `202` with no
body. It does not start a listener, capture the screen, or send desktop input.

Откройте первое окно PowerShell от обычного пользователя:

```powershell
cd Z:\MS8AT\MS8AT_Soft\OSKVM
.\Start-DesktopBridge.ps1
```

Runtime, токен моста и данные PicoClaw сохраняются локально в `%LOCALAPPDATA%\OSKVM`, а не на сетевом диске `Z:`. По умолчанию ввод заблокирован, но снимки экрана доступны. Во втором окне проверьте мост:

```powershell
.\Test-DesktopBridge.ps1
```

Настройте официальный PicoClaw и запустите Launcher:

```powershell
.\Configure-PicoClaw.ps1
.\Start-PicoClaw.ps1
```

`Configure-PicoClaw.ps1` imports `A1-Smart`, `A1-Balanced`, and `A1-Fast`
from the AI_NEW model registry. `A1-Balanced` is the current default;
`A1-Smart` remains disabled while its endpoint is unavailable. The present
VLLM services do not support automatic tool calling, so these entries use
chat-only mode (`tool_choice=none`). Enable desktop tools for them only after
the VLLM launch profiles are updated with the appropriate Qwen tool parser.

Codex CLI authentication is not copied into PicoClaw. A Codex/API model can be
added only through a separate OpenAI-compatible endpoint and API credential;
never copy `.codex/auth.json` into the container.

Откройте `http://localhost:18800`, создайте пароль Launcher и настройте LLM-провайдер. Ключи не записываются подготовительными скриптами.

Проверьте в чате безопасный запрос: `Сделай снимок рабочего стола и опиши открытые окна. Ничего не нажимай.`

После успешной проверки остановите мост клавишами `Ctrl+C` и запустите его с разрешённым вводом:

```powershell
.\Start-DesktopBridge.ps1 -AllowInput
```

Начинайте с безвредной команды: `Открой меню Пуск, затем сделай проверочный снимок. Больше ничего не нажимай.`

Остановка контейнера:

```powershell
$env:OSKVM_DATA_DIR = (Join-Path $env:LOCALAPPDATA 'OSKVM\picoclaw-data').Replace('\', '/')
docker compose down
```

## Безопасность

- Мост по умолчанию слушает только `127.0.0.1` и требует случайный токен.
- Токен и данные PicoClaw находятся в `%LOCALAPPDATA%\OSKVM` и не должны публиковаться.
- Не используйте `-ListenOnLan`, если удалённый доступ действительно не нужен.
- Не запускайте мост от администратора: иначе AI получит более высокие права.
- Перед работой с реальной базой 1С сначала используйте учебную или резервную копию.
