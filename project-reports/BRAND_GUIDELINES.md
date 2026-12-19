# BRAND_GUIDELINES — «Open_Ru_bot» (Open_Ru_bot)

Статус названия: рабочее, до проверки товарных знаков (Роспатент и международные базы). Дата: 2026-12-19.

## 1. Название и написание

| Контекст | Написание |
|---|---|
| Русский интерфейс, пользовательские тексты | «Open_Ru_bot» (с заглавной, в кавычках только в тексте при необходимости) |
| Латинское имя в метаданных, PWA `short_name`, английские строки | `Open_Ru_bot` |
| Технический идентификатор (пакет, appId, протокол) | `openrubot` |
| appId / desktopName | `com.openrubot.app` / `com.openrubot.app.desktop` |
| Протокол глубоких ссылок | `openrubot://` (legacy-алиас `openmausbot://` принимается) |
| Каталог данных сервера | `~/.openrubot` (legacy: `~/.openmausbot`, `~/.opengrokbot`) |
| userData Electron | `Open_Ru_bot` (legacy: `OpenMausBot`) |
| Companion | `~/.openrubot-companion` (legacy fallback: `~/.openmausbot-companion`) |
| Имя бота по умолчанию | `Open_Ru_bot` |

Не использовать: OpenMausBot, MausBot, OpenGrokBot, SupaMaus, SupaMaus Software, курсор-маскот upstream, логотип/иконки upstream. Исключения — только обязательная атрибуция в `LICENSE`, `NOTICE`, `third_party/`, `LICENSING.md` и исторические технические идентификаторы, перечисленные в `STAGE_04_REBRANDING.md` (раздел 8).

## 2. Единственный источник бренда

- `shared/brand.json` — поля `name`, `latinName`, `id`, `appId`, `desktopName`, `protocol`, `legacyProtocols`, `dataDir`, `legacyDataDirs`, `userDataDir`, `legacyUserDataDirs`, `repository`, `updateChannel`.
- `shared/brand.ts` — типизированный `BRAND`, `BRAND_REPOSITORY_URL` (импорт JSON через `with { type: "json" }`).
- `electron/brand.mjs` — чтение `shared/brand.json` через `fs` для Electron.
- `src/lib/brand.ts`, `server/brand.ts` — `DEFAULT_BRAND`, `PRODUCT_NAME` из `BRAND`.
- Иконки и знак: `build/icon.svg` → `build/icon.{png,ico,icns}`, `build/icon.iconset/*`; веб: `public/app-icon.svg` → `app-icon-192.png`, `app-icon-512.png`, `apple-touch-icon.png`. Исходник — `build/icon.svg` и `public/app-icon.svg` (один и тот же знак; в `build/` — с сеткой macOS `translate(100 100) scale(0.8046875)`, в `public/` — полный тайл `rx=224`).
- DMG-фон: `build/dmg/background.svg` → `node build/dmg/render.mjs` → `build/background*.png`.
- Локали: `Open_Ru_bot` в английских ключах, «Open_Ru_bot» в русских (и согласованные формы в других языках — по существующей практике каталога).

### Как заменить бренд в будущем

1. Изменить значения в `shared/brand.json` (имя, id, appId, протокол, каталоги, репозиторий).
2. Обновить `electron-builder.yml` (productName, artifactName, shortcutName, лицензии, publish) и `package.json` (`name`, `desktopName`, `author`, `homepage`, `repository`).
3. Заменить иконки в `build/` и `public/` (SVG → PNG/ICO/ICNS/иконсет).
4. Пройти по локалям поиском `Open_Ru_bot|Open_Ru_bot` и обновить `source-hashes.json` (`pnpm i18n:check` подскажет устаревшие хеши).
5. Обновить `README.md`, `NOTICE` (свой copyright и уведомление об изменениях), отчёты.
6. Запустить `pnpm i18n:check`, тесты локализации/бренда, `pnpm lint`, `pnpm typecheck`, `pnpm build`, `pnpm build:server`, `pnpm check:electron`.

## 3. Визуальный стиль

### Знак

Сфера («сфера агентов») с меридианами и орбитальным кольцом, на котором расположен спутник; глубокий тёмно-синий тайл. Отражает идею: ядро-агент, орбита инструментов и задач, единая среда.

- SVG: `viewBox="0 0 1024 1024"`.
- Тайл: градиент `#161D45 → #0A0F2A → #05060F`; скругление 230.4 (в сетке macOS) / 224 (веб-тайл).
- Сфера: радиальный градиент `#C6F7FF → #5CE1E6 → #4F7CFF → #7B4DFF → #4B23C9`.
- Орбита: кольцо-эллипс `rx=402 ry=150`, поворот −24°, градиент `#DCE7FF → #9FD8FF`, спутник белый `#FFFFFF` с ореолом `#9FD8FF`.
- Меридианы/параллели внутри сферы: белые с прозрачностью 0.18–0.26; блик — белый 0.30.
- Ореол тайла: `#4F7CFF` с прозрачностью 0.30 → 0.

### Палитра бренда (для внешних материалов; в UI используются токены `src/styles.css`)

| Роль | Цвет |
|---|---|
| Глубокий фон / тайл | `#0A0F2A`, `#05060F` |
| Индиго-акцент | `#4F7CFF` |
| Бирюзовый | `#5CE1E6`, `#9FD8FF` |
| Фиолетовый | `#7B4DFF` |
| Светлый блик | `#C6F7FF`, `#FFFFFF` |
| DMG-фон (средняя яркость) | `#6971C0` → `#6169B6` |

Правила UI-цветов — в `DESIGN.md` (никаких сырых hex в компонентах; только токены).

### Типографика и голос

- UI: системный стек/Geist по `DESIGN.md`; в русских текстах — «вы»/нейтрально-деловой тон, без англицизмов там, где есть устоявшийся русский термин (`docs/localization-ru.md`, `project-reports/RUSSIAN_GLOSSARY.md`).
- Функция сборки навыков: единое название **«Конструктор навыков»** (англ. `Skill Builder`); «Skill Burger» не использовать. Внутренние id/ключи (`skillBurger`, `server/skill-burger`) не переименовываются.

## 4. Иконка установщика и PWA

- Windows `.ico`: 16, 24, 32, 48, 64, 128, 256 px; macOS `.icns` + `icon.iconset` (16…1024); Linux — `build/icon.svg` + PNG.
- PWA: `/app-icon.svg` (favicon), `/app-icon-192.png`, `/app-icon-512.png`, `/apple-touch-icon.png` (180).
- DMG-фон: 720×440 pt и @2x; цвет поля сохраняет относительную яркость около 0.18 для читаемости подписей Finder в светлой и тёмной теме.

## 5. Обязательная атрибуция

- `LICENSE` — Apache License 2.0 (не изменять).
- `NOTICE` — исходный copyright OpenMausBot (Milind Soni and OpenMausBot contributors), новый блок Open_Ru_bot edition (Pavel Novopoltsev) и все сторонние уведомления; не удалять существующие разделы.
- `LICENSING.md`, `third_party/` — сохраняются; товарные знаки OpenMausBot/MausBot/Supamaus принадлежат Supamaus Software Private Limited и в бренде Open_Ru_bot не используются.
- Рабочее название «Open_Ru_bot» требует проверки на товарные знаки перед коммерческим релизом.

## 6. Чего не делать

- Не использовать логотип, иконки, скриншоты с маскотом и название upstream в пользовательских поверхностях, установщике, PWA, рекламе.
- Не удалять/не переписывать атрибуции и лицензии upstream.
- Не возвращать по умолчанию телеметрию, объявления, спонсорские блоки и обращения к закрытому облаку upstream.
- Не публиковать автоматические обновления с upstream-канала; канал — только собственный релиз после проверки.
- Не скрывать отсутствие подписи кода у установщиков.
