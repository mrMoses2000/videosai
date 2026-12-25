# Всё чужое, чем пользуется студия

Чужой код в репозитории не лежит. Здесь записаны адреса и точные версии, а `studio/setup.sh` сам берёт их у авторов и кладёт в папку проекта. Так у всех одинаковые версии, и лицензии авторов не нарушены.

| Где записана версия | Что там |
|---|---|
| `studio/vendor.lock` | пять проектов с GitHub: папка, адрес, точный коммит |
| `studio/proekty.json` | полный список: зачем нужен проект, какие наши файлы на него опираются; версии и отпечатки sha256 для Blender, Real-ESRGAN и модели речи |
| `package.json`, `package-lock.json` | пакеты Node |
| `studio/requirements.txt` | библиотеки Python |
| `studio/patches/` | наши исправления поверх чужого кода |
| `studio/resheniya.json` | от каких обновлений отказались и почему |

Проверить, вышло ли новое: `python3 studio/updates.py`. Лицензии ниже прочитаны в самих проектах 26.12.2026. Это памятка, а не юридическая консультация.

## Сначала главное: что может помешать продавать ролики

- **Remotion** (`film-site`) бесплатен для одного человека, некоммерческих организаций и коммерческих компаний до 3 сотрудников. **Если в компании больше людей, нужна платная лицензия.** Остальные инструменты студии работают без него.
- **Lemo-Opuscar** (`film-style`): готовые ролики ваши, в том числе для клиентов. Описания стилей (файлы .md) продавать и публиковать нельзя: на них CC BY-NC 4.0.
- **Музыка Mixkit**: реклама в интернете и соцсети можно, телевидение, радио, игры и диски нельзя. На звуки Mixkit этот запрет не распространяется.
- **video-shotcraft**: у пяти его звуков и одного трека происхождение неизвестно, мы их не берём.
- **Nano Banana через agy**: Google не заявляет прав на созданное, но запрещает выдавать его за сделанное человеком. Пример того, как будет выглядеть работа, подписывать «пример» или «визуализация».
- **GSAP**: коммерческое использование бесплатно, но в лицензии написано про сайты и приложения, прямо про видео ничего нет.

## Проекты с GitHub: `studio/setup.sh`

| Проект | Зачем нам | Версия | Лицензия | Где лежит |
|---|---|---|---|---|
| `cinetic` [Cinetic Studio](https://github.com/Leonxlnx/cinetic) | буквы, переходы, смаз и сборка рисованных роликов | `3f7836b6` | MIT | `vendor/cinetic`, 8 МБ |
| `ghost-editor` [ghost-editor](https://github.com/kurbaitaev/ghost-editor) | монтаж говорящего человека: паузы, субтитры, приближения | `daff16f6` | MIT; внутри шрифты OFL и части Lemo-Opuscar со своими файлами лицензий | `vendor/ghost-editor`, 62 МБ |
| `video-shotcraft` [video-shotcraft](https://github.com/Vincentwei1021/video-shotcraft) | приёмы движения камеры по страницам сайта | `ab34074c` | Apache-2.0 | `vendor/video-shotcraft`, 94 МБ |
| `lemo-opuscar` [Lemo-Opuscar](https://github.com/lemomo-ai/lemo-opuscar) | 99 графических стилей | `439b98af` | код MIT; описания CC BY-NC 4.0; демо-ролики CC BY 4.0; сделанные вами ролики ваши | `vendor/lemo-opuscar`, 295 МБ |
| `tabretake` [tabretake](https://github.com/gnawbit/tabretake) | запись действий на экране | `42b59c24` | MIT | `vendor/tabretake`, 133 МБ |

Из video-shotcraft взяты за основу два наших файла: `studio/site/capture.mjs` и `studio/site/kit.tsx`. Об этом написано в их начале, текст лицензии рядом: `studio/site/LICENSE-Apache-2.0.txt`.

## По желанию: отдельные команды

| Проект | Зачем нам | Версия | Лицензия | Как поставить и где лежит |
|---|---|---|---|---|
| `blender` [Blender](https://www.blender.org) | настоящее стекло, свет и движение в 3D | 5.3.1 | GPL-3.0 или новее; касается программы, а не ваших картинок | `studio/setup.sh blender`, `vendor/blender/Blender.app`, 1 ГБ |
| `realesrgan` [Real-ESRGAN](https://github.com/xinntao/Real-ESRGAN), сборка ncnn | чёткость мелких и старых снимков, на компьютере, без отправки в сеть | v0.2.5.0 | проект BSD-3-Clause, программа ncnn MIT | `studio/setup.sh chetko`, `vendor/realesrgan`, 120 МБ |
| `whisper.cpp` [whisper.cpp](https://github.com/ggml-org/whisper.cpp) | достаёт слова из живой речи | проверено с v1.8.4 | MIT | `brew install whisper.cpp`, ставится на весь компьютер |
| `whisper-model` [Whisper large-v3-turbo](https://huggingface.co/ggerganov/whisper.cpp) | сама модель речи | `5359861c` | MIT | `studio/setup.sh speech`, папка `models/`, 574 МБ |

`setup.sh` сверяет отпечаток sha256 каждого скачанного файла и не берёт его, если отпечаток другой.

## Пакеты Node: `studio/setup.sh`, папка `node_modules/`

| Пакет | Зачем нам | Версия | Лицензия |
|---|---|---|---|
| `remotion` [Remotion](https://github.com/remotion-dev/remotion) и `@remotion/cli` | собирает ролик из страниц сайта | 4.0.484 | [своя](https://github.com/remotion-dev/remotion/blob/main/LICENSE.md): платная для компаний больше 3 человек; в версии 5.0 условия изменятся |
| `hyperframes` [HyperFrames](https://github.com/heygen-com/hyperframes) | собирает ролик с говорящим человеком | 0.8.159 | Apache-2.0 |
| `gsap` [GSAP](https://gsap.com/community/standard-license/) | движение субтитров в `film-reel` | 3.14.2 | своя, бесплатная, в том числе для коммерции; нельзя делать на нём визуальный редактор анимации, который соперничает с Webflow |
| `puppeteer-core` [Puppeteer](https://github.com/puppeteer/puppeteer) | управляет Chrome: снимает страницы и 3D-кадры | 26.3.0 | Apache-2.0 |
| `react` [React](https://github.com/facebook/react) и `react-dom` | нужны Remotion | 19.2.7 | MIT |

## Библиотеки Python: `studio/setup.sh`, папка `.venv/`

| Библиотека | Зачем нам | Версия | Лицензия |
|---|---|---|---|
| `skia-python` [Skia](https://skia.org) для [Python](https://github.com/skia-python/skia-python) | рисует слои, буквы и переходы | 144.1 | BSD-3-Clause, и сама Skia тоже |
| `opencv-python-headless` | читает и пишет картинки, размытие | 5.1.0.95 | Apache-2.0 |
| `numpy` | расчёты кадров и звука | 2.5.5 | BSD-3-Clause |
| `scipy` | расчёты внутри Cinetic | 1.18.1 | BSD |
| `uharfbuzz` | правильная расстановка букв | 0.57.0 | Apache-2.0 |
| `fonttools` | чтение шрифтов, нужна скриптам ghost-editor | 4.69.1 | MIT |
| `pillow` | листы кадров в чужих скриптах | 13.0.0 | MIT-CMU |
| `soundfile` | чтение и запись звука | 0.14.0 | BSD-3-Clause |
| `soxr` | частота звука, нужна звуковым скриптам Lemo-Opuscar | 1.2.0 | LGPL-2.1 или новее |

## Программы на компьютере

| Программа | Зачем нам | Проверено с версией | Лицензия |
|---|---|---|---|
| ffmpeg и ffprobe | сборка, звук, проверка готового файла | 8.1.2 | GPL-3.0 или новее у сборки из Homebrew |
| Node.js | запуск инструментов на JavaScript | 24.7.0 | MIT |
| Python | запуск студии | 3.12 | PSF |
| Google Chrome | снимает страницы и рисует 3D на видеокарте | установленный | закрытая, бесплатная |

## Материалы и службы

| Что | Зачем нам | Условия |
|---|---|---|
| Шрифт [Golos Text](https://github.com/googlefonts/golos-text) 2.005 | все надписи: есть русские и казахские буквы и ₸ | OFL 1.1, лежит в `studio/fonts/` вместе с текстом лицензии `studio/fonts/OFL.txt` |
| [Poly Haven](https://polyhaven.com) | фактуры, свет и предметы для 3D | материалы CC0: можно всё, автора указывать не нужно. У [их API](https://github.com/Poly-Haven/Public-API/blob/master/ToS.md) свои правила: называть свою программу в запросе, а если встраивать их каталог в продукт, указать источник |
| [Mixkit](https://mixkit.co/license/) | готовая музыка и звуки | бесплатно, ограничения выше. Звуки нельзя передавать отдельными файлами и вместе с исходниками, поэтому в git их нет |
| agy (Antigravity CLI) и Nano Banana | фотореалистичные кадры | [условия Google](https://antigravity.google/terms). У каждого свой вход: делиться доступом запрещено. Запросы могут читать сотрудники Google, поэтому фото клиентов и людей не отправлять. Лимит зависит от тарифа |
| Canva | обложки и шаблоны для клиента | условия Canva; подключается к Claude коннектором |

## Проверяли и не взяли

- video-talkcraft и anything2explainer: лицензия не подходит для заработка.
- Real-ESRGAN v0.3.0: в выпуске нет готовой сборки для Mac.
