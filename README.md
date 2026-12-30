# Caucasus3Summer · Кавказ для Condor 3

**[Скачать 0.12](https://github.com/steweeee/Caucasus3Summer/releases/tag/v0.12)** · [Обновить 0.1.1 одним архивом](https://github.com/steweeee/Caucasus3Summer/releases/download/v0.12/Caucasus3Summer-0.12-from-0.1.1.7z) · [Сравнить 15 видов в HTML](https://github.com/steweeee/Caucasus3Summer/releases/download/v0.12/compare.html) · [История версий](CHANGELOG.md)

[![Заставка версии 0.12. Фишт, вид на северо-восточную сторону массива](media/0.12/cover.jpg)](media/0.12/cover.jpg)

Летний ландшафт от Чёрного моря до Каспия. На площади 737 × 346 км расположены 81 стартовая площадка и 786 точек CUP. В комплекте обзорный маршрут из Гизели через Пастбищный и Фетхуз. Заставка создана по высотам и текстурам этой версии.

## Установка

**Если уже стоит опубликованная 0.1.1**, в Condor у неё номер 0.11. Закройте симулятор, сохраните копию своей карты и распакуйте [обновление 0.1.1 → 0.12](https://github.com/steweeee/Caucasus3Summer/releases/download/v0.12/Caucasus3Summer-0.12-from-0.1.1.7z) в корень Condor 3 с заменой совпадающих файлов. В обновлении 327 файлов. План полёта не изменялся. [Контрольная сумма обновления](UPDATE-SHA256.txt).

**Для новой установки** скачайте все части `Caucasus3Summer-0.12.7z.00…` из [выпуска 0.12](https://github.com/steweeee/Caucasus3Summer/releases/tag/v0.12) в одну папку. Откройте в 7-Zip только `.001` и распакуйте архив в корень Condor 3. После этого должны появиться `Landscapes/Caucasus3Summer` и `FlightPlans/Caucasus3Summer Gizel.fpl`. Для файлов самой карты требуется 27,51 ГБ свободного места. Обновление уже входит в полную версию.

| [Том 001](https://github.com/steweeee/Caucasus3Summer/releases/download/v0.12/Caucasus3Summer-0.12.7z.001) | [Том 002](https://github.com/steweeee/Caucasus3Summer/releases/download/v0.12/Caucasus3Summer-0.12.7z.002) | [Том 003](https://github.com/steweeee/Caucasus3Summer/releases/download/v0.12/Caucasus3Summer-0.12.7z.003) | [Том 004](https://github.com/steweeee/Caucasus3Summer/releases/download/v0.12/Caucasus3Summer-0.12.7z.004) | [Том 005](https://github.com/steweeee/Caucasus3Summer/releases/download/v0.12/Caucasus3Summer-0.12.7z.005) | [Том 006](https://github.com/steweeee/Caucasus3Summer/releases/download/v0.12/Caucasus3Summer-0.12.7z.006) |
|---|---|---|---|---|---|
| 2047 МиБ | 2047 МиБ | 2047 МиБ | 2047 МиБ | 2047 МиБ | 1361,3 МиБ |

Для автоматической загрузки томов из локальной копии репозитория запустите в PowerShell 7 команду `./tools/Download.ps1`. Ключ `-VerifyOnly` позволяет проверить ранее скачанные файлы без сети. Сверка выполняется по [SHA-256](SHA256SUMS.txt).

## Полёт и планировщик

В **Free Flight → Load** выберите **Caucasus3Summer Gizel.fpl**. Круг длиной 42 км проходит через село Гизель, Верхний Тагузбарз, Пастбищный, Сакинбарз, Фетхуз и Лысую. Для осмотра Тбау и Кариохоха нужно отклониться от круга.

В Flight Planner нажмите правой кнопкой на карте и откройте **Maps**. Выберите `Caucasus3Summer_Roads` для дорог или `Caucasus3Summer_Relief` для высот. Фотоландшафт остаётся доступен под именем `Caucasus3Summer`. [Руководство Condor 3, с. 31](https://downloads3.condorsoaring.com/manuals/Condor%203%20manual_en.pdf#page=31).

| Дороги и населённые пункты | Рельеф и отроги |
|---|---|
| ![Дорожная карта у Владикавказа](media/0.12/roads-after.jpg) | ![Высотная карта того же района](media/0.12/relief-after.jpg) |

## 0.1.1 → 0.12 в фотографиях

[Скачайте автономное сравнение](https://github.com/steweeee/Caucasus3Summer/releases/download/v0.12/compare.html) и откройте его в браузере. Потяните разделитель или используйте кнопки «До» и «После». Колесо меняет масштаб. Внутри 15 видов, подключение к интернету не требуется.

| 0.1.1 | 0.12 |
|---|---|
| **Фишт** · Тень на стене и леднике | Восстановлены детали в тени. Четыре участка увеличены до 4096 × 4096 |
| ![Фишт до](media/0.12/shade-before.jpg) | ![Фишт после](media/0.12/shade-after.jpg) |
| **Кариохох** · Облака на гребне | Открытые склоны и скалы по августовской съёмке |
| ![Кариохох до](media/0.12/kar-before.jpg) | ![Кариохох после](media/0.12/kar-after.jpg) |
| **Эльбрус** · Северо-запад и восток | Раскрыты участки отрогов, защищена снеговая шапка |
| ![Эльбрус до](media/0.12/el-before.jpg) | ![Эльбрус после](media/0.12/el-after.jpg) |
| **Эльбрусский** · Насыщенная зелень | Более спокойная гамма склонов |
| ![Эльбрусский до](media/0.12/v-before.jpg) | ![Эльбрусский после](media/0.12/v-after.jpg) |
| **Сочи** · Переход к глубокой воде | Цвет меняется с расстоянием до берега |
| ![Сочи до](media/0.12/sea-before.jpg) | ![Сочи после](media/0.12/sea-after.jpg) |
| **Остров Чечень** · Срез восточной оконечности | Восстановленный контур. Аэродром не добавлялся |
| ![Чечень до](media/0.12/island-before.jpg) | ![Чечень после](media/0.12/island-after.jpg) |
| **Дербент** · Типовая застройка | Нарын-Кала с воротами, башнями и постройками двора |
| ![Цитадель до](media/0.12/fort-before.jpg) | ![Цитадель после](media/0.12/fort-after.jpg) |

Пары показывают файлы поверхности в одной проекции. Для крепости использована одинаковая камера в техническом рендере C3D на рельефе Condor. Кадры в симуляторе будут зависеть от освещения, погоды и настроек.

## Проект и источники

[Процесс сборки и проверки 0.12](docs/release-0.12.md) · [Исходная сборка](docs/build.md) · [Все инструменты](tools) · [Описание и иллюстрации версии 0.1.1](https://github.com/steweeee/Caucasus3Summer/tree/v0.1.1) · [Ведомость изменённых файлов](docs/changes-0.12.json)

Фотопокрытие основано на материалах проекта Caucasus3, CaucasusUltra, Esri World Imagery и поставщиков снимков. Использованы изменённые данные Copernicus Sentinel-2 за 2025 год. Векторная картография и контуры © [участники OpenStreetMap](https://www.openstreetmap.org/copyright), ODbL. Подробности и ссылки приведены в описании сборки.

Проверены файлы, архивы, маршрут и автономный просмотр. Полёт в Condor 3 и VR не проверялся. Вне обработанных зон возможны облака, тени и различия сезонов. Крепость реконструирована приближённо. В комплекте нет воздушного пространства. Карта предназначена для симулятора.
