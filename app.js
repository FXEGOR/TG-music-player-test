var vmpSections = [
    { id: 'recent', name: 'Недавние треки', sub: 'История прослушивания', icon: '🕒', bg: 'linear-gradient(135deg, #1b4332, #081c15)' },
    { id: 'playlists', name: 'Плейлисты', sub: 'Мои подборки', icon: '📂', bg: 'linear-gradient(135deg, #590d22, #2b0912)' }
];

var defaultCover = 'data:image/svg+xml;base64,PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHdpZHRoPSIxMDAiIGhlaWdodD0iMTAwIj48cmVjdCB3aWR0aD0iMTAwIiBoZWlnaHQ9IjEwMCIgZmlsbD0iIzI4MjgyOCIvPjx0ZXh0IHg9IjUwIiB5PSI2NSIgZm9udC1zaXplPSI0MCIgdGV4dC1hbmNob3I9Im1pZGRsZSI+8J+OtTwvdGV4dD48L3N2Zz4=';
var vkPrefix = atob('aHR0cHM6Ly92ay5jb20vdmlkZW9fZXh0LnBocD9vaWQ9');
var savedTracks = [];
var fxHapticsEnabled = localStorage.getItem('fx_haptics') !== '0';
var fxShowTrackInfo = localStorage.getItem('fx_show_track_info') !== '0';
var FX_MEDIA_SORT_STORAGE_KEY = 'fx_media_sort_v2';
var fxMediaSortMode = localStorage.getItem(FX_MEDIA_SORT_STORAGE_KEY) || 'default';
if (['default','date','title','artist','year','video'].indexOf(fxMediaSortMode) === -1) {
    fxMediaSortMode = 'default';
}
var myMusic = (typeof customMusic !== 'undefined') ? customMusic : [];
var tracks = myMusic.slice();
// Загружаем плейлисты
var rawPlaylists = JSON.parse(localStorage.getItem('fx_playlists') || '[]');
// Оставляем только те, у которых есть имя и оно не равно "undefined"
var userPlaylists = rawPlaylists.filter(function(pl) {
    return pl.name && pl.name !== 'undefined' && pl.name !== '';
});
// Перезаписываем очищенный список обратно в память
localStorage.setItem('fx_playlists', JSON.stringify(userPlaylists));
// Загружаем историю прослушиваний
var recentTracks = JSON.parse(localStorage.getItem('fx_recent') || '[]');

var FX_EN_TRANSLATIONS = {
    "Музыканты FX":"FX Artists","Опубликованные карточки":"Published cards","Найти музыканта в каталоге":"Find an artist in the catalog","Обновить список музыкантов":"Refresh artist list","Карточка появляется здесь сразу после подтверждения музыканта — ждать завершения всей индексации не нужно.":"A card appears here as soon as an artist is confirmed; there is no need to wait for the full indexing run.",
    "Друзья":"Friends","Записи профиля":"Profile posts","Мои плейлисты":"My playlists","Публичные плейлисты":"Public playlists","Юзернейм Telegram: не указан":"Telegram username: not set","ID профиля FX":"FX profile ID","Копировать":"Copy","Поделиться профилем":"Share profile","Добавить":"Add","Добавить друга":"Add friend","Моя лента":"My wall","О чём хочешь рассказать?":"What would you like to share?","Опубликовать":"Post","Запись не найдена":"Post not found","Лента":"Feed","Новости FX":"FX news",
    "Микс":"Mix","Запустить Микс":"Play Mix","Перемешать и запустить Микс":"Shuffle and play Mix","Слушать Микс":"Listen to Mix","Треки из общего архива и каталога FX":"Tracks from the shared archive and FX catalog","Загружаем треки…":"Loading tracks…","Сейчас играет Микс":"Your Mix is playing now","Общая музыкальная лента":"Shared music feed","Загружаем новые треки…":"Loading new tracks…","Пока нет доступных треков":"No playable tracks yet","Добавить в Моё Медиа":"Add to My Media","В Моём Медиа":"In My Media","Не удалось загрузить музыкальную ленту":"Could not load music feed",
    "Новые видео":"New videos","FX советует":"FX recommends","Подборка видео от FX":"Video picks from FX","＋ Видео":"＋ Video","Ссылка на видео YouTube":"YouTube video link","Комментарий FX (необязательно)":"FX note (optional)","Добавить в FX советует":"Add to FX recommends","Показать ещё видео":"Load more videos","Все видео канала":"All channel videos","Видео загружаются…":"Loading videos…","Загружаем ещё видео…":"Loading more videos…","Пока нет рекомендаций":"No recommendations yet","Здесь будут видео, которые рекомендует FX.":"Videos selected by FX will appear here.","Удалить из FX советует":"Remove from FX recommends","Аккаунт":"Account","Профиль":"Profile","Настройки аккаунта":"Account settings","Назад к профилю":"Back to profile","Медиатека":"Library","Карточки Коллекции":"Collection cards","Активность в Коллекции":"Collection activity","Аудиозаписей":"Audio tracks","Карточек":"Cards","Плейлистов":"Playlists","План":"Planned","Слушаю":"Listening","Любимое":"Favorites","Прослушано":"Played","Брошено":"Dropped","В планах":"Planned","Брошено":"Dropped","аудиозаписей":"audio tracks","личных карточек":"personal cards","мои подборки":"my playlists","Личная медиатека":"Personal library","Считаются только личные карточки Коллекции. Общие карточки каталога не учитываются.":"Only personal Collection cards are counted. Public catalog cards are not included.","Все каналы →":"All channels →","Все каналы":"All channels","Авторы музыкальных миксов":"Music mix channels","Добавляй каналы, чтобы видеть их новые видео":"Follow channels to see their new videos","Назад":"Back","Добавить канал":"Add channel","Микс-каналы":"Mix channels","Добавить из списка":"Choose from directory","Описание FX":"FX description","Последние видео":"Latest videos","Редактировать описание":"Edit description","Сохранить":"Save","Отмена":"Cancel","Добавить в Коллекцию":"Add to Collection","✓ В Коллекции":"✓ In Collection","▶ YouTube-каналы":"▶ YouTube channels","Сохранённые видео":"Saved videos","＋ В Коллекцию":"＋ Add to Collection","✓ В Коллекции":"✓ In Collection","Открыть на YouTube":"Open on YouTube",
    "Из отслеживаемых YouTube-каналов":"From followed YouTube channels","Предыдущие видео":"Previous videos","Следующие видео":"Next videos","YouTube-каналы":"YouTube channels",
    "YouTube-канал":"YouTube channel","Найти канал и загрузить аватарку":"Find channel and load avatar",
    "Ссылка на YouTube-канал или @handle":"YouTube channel link or @handle",
    "Главная":"Home","Плейлисты":"Playlists","Все треки":"All tracks","🔀 Перемешать":"🔀 Shuffle",
    "Все":"All","📋 В планах":"📋 Planned","🎧 Слушаю":"🎧 Listening","▶ Смотрю":"▶ Watching","⭐ Любимое":"⭐ Favorites","✅ Прослушано":"✅ Played","✅ Просмотрено":"✅ Watched","🗑 Брошено":"🗑 Dropped",
    "Пользователь":"User","Подключение аккаунта VK":"Connect VK account","Оформление интерфейса":"Appearance",
    "🌑 Стандартная":"🌑 Standard","🖤 Тёмная (AMOLED)":"🖤 Dark (AMOLED)","Стартовый экран при запуске":"Startup screen",
    "▶️ Медиа":"▶️ Media","📝 Заметки":"📝 Collection","Быстрый переход 🔗 в заметках":"Quick links in Collection",
    "VK Музыка":"VK Music","Яндекс":"Yandex Music","Из поиска":"From search","Крестик закрытия мини-плеера":"Mini-player close button","Информация о треке в системном плеере":"Track information in system player","Название, исполнитель и обложка отображаются в системном медиаплеере телефона.":"The title, artist and artwork appear in your phone's system media player.",
    "Показывать":"Show","Скрывать":"Hide","Тактильная отдача":"Haptic feedback","Включена":"Enabled","Выключена":"Disabled","Короткая вибрация только для важных действий: воспроизведение, добавление и удаление.":"A short vibration only for important actions: playback, adding and deleting.","Картинка в картинке":"Picture-in-picture","Облачная синхронизация":"Cloud sync","📤 Сохранить в облако":"📤 Save to cloud",
    "📥 Загрузить из облака":"📥 Restore from cloud","Обратная связь":"Feedback","Автор проекта в Telegram":"Project creator on Telegram",
    "Администрирование":"Administration","🎚 Управление каталогом FX":"🎚 FX Catalog Admin",
    "Заметки":"Collection","Медиа":"Media","Настройки":"Settings","Выберите трек":"Choose a track","СЕЙЧАС ИГРАЕТ":"NOW PLAYING",
    "Медиатека":"Library","Название":"Title","Артист":"Artist","Сейчас играет":"Now playing","ИНФОРМАЦИЯ О РЕЛИЗЕ":"RELEASE INFO",
    "Альбом":"Album","Жанр":"Genre","ОЦЕНКА":"RATING","СТАТУС":"STATUS","В планах":"Planned","СЛУШАТЬ НА:":"LISTEN ON:",
    "ВАША РЕЦЕНЗИЯ:":"YOUR REVIEW:","Вы еще не написали рецензию...":"You haven't written a review yet…",
    "✏️ Редактировать":"✏️ Edit","🗑 Удалить":"🗑 Delete","Добавить видео ВК":"Add VK video","Отмена":"Cancel","Добавить":"Add",
    "Новая карточка":"New card","Без оценки":"Not rated","🔔 Яндекс":"🔔 Yandex","🌐 Оригинал":"🌐 Original link",
    "Сохранить":"Save","Удалить":"Delete","Добавить в плейлист":"Add to playlist","Перейти к артисту":"Go to artist",
    "Удалить трек":"Remove track","Новый плейлист":"New playlist","Создать":"Create","Готово":"Done",
    "Недавние треки":"Recently played","История прослушивания":"Listening history","Мои подборки":"My playlists",
    "В этом списке нет композиций для воспроизведения.":"There are no tracks in this list to play.",
    "Треков не найдено.":"No tracks found.","Вы пока ничего не слушали.":"You haven't listened to anything yet.",
    "Можно закрепить не более двух плейлистов. Сначала открепите один из закреплённых.":"You can pin up to two playlists. Unpin one first.",
    "0 мин.":"0 min.","рассчитывается":"calculating","Плейлистов не найдено.":"No playlists found.",
    "Без названия":"Untitled","Закреплённый плейлист":"Pinned playlist","Плейлист":"Playlist",
    "Обложка плейлиста":"Playlist cover","Перемешать плейлист":"Shuffle playlist","Воспроизвести плейлист":"Play playlist",
    "Настройки плейлиста":"Playlist settings","В этом плейлисте пока нет треков.":"This playlist is empty.",
    "Действия с треком":"Track actions","Открепить от начала раздела":"Unpin from top","Закрепить в начале раздела":"Pin to top",
    "Трек находится в плейлистах:":"Track is in playlists:","Трек пока не добавлен ни в один плейлист":"This track is not in a playlist yet",
    "Очередь пуста.":"Queue is empty.","Исполнитель":"Artist","Пользователь Telegram":"Telegram user",
    "Ошибка: Скрипт TG не загружен":"Error: Telegram script not loaded","Данные не получены":"User data unavailable",
    "Жанр не указан":"Genre not specified","Введи имя артиста или название!":"Enter an artist or title!",
    "Точно удалить?":"Are you sure you want to delete this?","Неподдерживаемый формат резервной копии":"Unsupported backup format",
    "Сервер не подключен в настройках (config.js)":"Server is not configured in config.js",
    "Ошибка: открой через кнопку Menu в боте":"Error: open the app using the bot Menu button",
    "Сохранение в тестовое облако...":"Saving to test cloud…","✅ Тестовая база сохранена!":"✅ Test backup saved!",
    "Успех! Тестовая база сохранена на сервере.":"Success! Test backup saved to the server.",
    "❌ Ошибка сохранения":"❌ Save failed","❌ Ошибка сети":"❌ Network error",
    "Загрузка из тестового облака...":"Loading from test cloud…","✅ Тестовая база загружена!":"✅ Test backup restored!",
    "Успех! Треки и плейлисты загружены из облака.":"Success! Tracks and playlists restored from cloud.",
    "❌ В тестовом облаке пока пусто":"❌ The test cloud is empty","В тестовом облаке пока нет сохранений.":"There are no backups in the test cloud yet.",
    "Перемешать плейлист":"Shuffle playlist","Воспроизвести плейлист":"Play playlist","Закреплённый плейлист":"Pinned playlist",
    "Язык интерфейса":"Interface language","Настроение плейлиста":"Playlist mood","Исполнитель":"Artist","Сингл":"Single",
    "Настроение":"Mood","Заметка или описание плейлиста (необязательно)":"Playlist note or description (optional)",
    "Ссылка на обложку (необязательно)":"Cover image URL (optional)","Название плейлиста":"Playlist name",
    "Поиск плейлиста...":"Search playlists…","Поиск по названию, артисту или тегу...":"Search by title, artist or tag…",
    "Введи артиста или альбом для поиска...":"Enter an artist or album to search…",
    "Жанр или тег (пост-панк, мейдкор...)":"Genre or tag (post-punk, metalcore…)","Ссылка на ВК, ТГ или YouTube":"VK, Telegram or YouTube link",
    "Напиши свою рецензию на этот релиз...":"Write your review of this release…","Ссылка вида https://vk.com...":"Link, e.g. https://vk.com…",
    "Название микса или клипа":"Mix or video title","Закрыть плеер":"Close player","Громкость":"Volume","Открыть очередь":"Open queue",
    "Удалить текущий трек":"Remove current track","Поиск":"Search","Создать плейлист":"Create playlist",
    "Настроение плейлиста":"Playlist mood","Заметка или описание плейлиста (необязательно)":"Playlist note or description (optional)",
    "Карточки":"Cards","Плейлисты":"Playlists","Альбом":"Album","Сингл":"Single","Коллекция":"Collection",
    "Главная":"Home","Артист":"Artist","Сейчас играет":"Now playing","0 треков":"0 tracks","✓ Уже в Коллекции":"✓ In Collection","Связать с моей карточкой":"Link my Collection card","＋ Добавить в Коллекцию":"＋ Add to Collection",
    "Заметок: 0 • Плейлистов: 0":"Cards: 0 • Playlists: 0","Версия интерфейса: v=2.2":"Interface version: v=2.2",
    "ИНФОРМАЦИЯ О РЕЛИЗЕ":"RELEASE INFO","Жанр":"Genre","ОЦЕНКА":"RATING","СТАТУС":"STATUS",
    "В планах":"Planned","СЛУШАТЬ НА:":"LISTEN ON:","ВАША РЕЦЕНЗИЯ:":"YOUR REVIEW:",
    "Треков не найдено.":"No tracks found.","Плейлистов не найдено.":"No playlists found.",
    "У вас пока нет плейлистов. Создайте его в разделе «Медиа».":"You don't have any playlists yet. Create one in Media.",
    "Плейлисты не найдены.":"No playlists found.","Трек находится в плейлистах:":"Track is in playlists:",
    "Трек пока не добавлен ни в один плейлист":"This track is not in a playlist yet",
    "Запустить во второй очереди":"Play in second queue","Редактировать плейлист":"Edit playlist",
    "Открепить от начала раздела":"Unpin from top","Закрепить в начале раздела":"Pin to top",
    "Удалить плейлист":"Delete playlist","Закреплённый плейлист":"Pinned playlist",
    "В этом плейлисте пока нет треков.":"This playlist is empty.",
    "Настроение плейлиста":"Playlist mood","Заметка или описание плейлиста":"Playlist note or description",
    "Ссылка на обложку":"Cover image URL","Название плейлиста":"Playlist name",
    "Изменить ссылку на обложку":"Edit cover image URL","Изменить название":"Edit playlist name",
    "Move track up":"Move track up","Move track down":"Move track down","Select track":"Select track",
    "Настроение 1 / 5":"Mood 1 / 5","Mood 1 of 5":"Mood 1 of 5",
    "Готово":"Done","Удалить выбранное":"Remove selected","Трек":"Track",
    "Добавить плейлист":"Add playlist","Поиск плейлиста...":"Search playlists…",
    "Без названия":"Untitled","Плейлист":"Playlist","Медиа":"Media","Коллекция":"Collection",
    "В этом плейлисте пока нет треков.":"This playlist is empty.",
    "Обложка плейлиста":"Playlist cover","Настройки плейлиста":"Playlist settings",
    "Не удалось восстановить локальные очереди:":"Could not restore local queues:",
    "Воспроизвести плейлист":"Play playlist","Перемешать плейлист":"Shuffle playlist",
    "Закрепить в начале раздела":"Pin to top","Удалить плейлист «":"Delete playlist “",
    "Удалить плейлист «":"Delete playlist “","Плейлистов не найдено.":"No playlists found.",
    "Можно закрепить не более двух плейлистов. Сначала открепите один из закреплённых.":"You can pin up to two playlists. Unpin one first.",
    "Введите название!":"Enter a name!","Название плейлиста не может быть пустым.":"Playlist name cannot be empty.",
    "Сервер не подключен в настройках (config.js)":"Server is not configured in config.js",
    "Ошибка: открой через кнопку Menu в боте":"Error: open the app using the bot Menu button",
    "Время плейлиста:":"Playlist time:","рассчитывается":"calculating","0 мин.":"0 min.",
    "Добавить следующим":"Play next",
    "Сортировка":"Sort","По умолчанию":"Default","По дате добавления":"Date added","По названию":"Title","По исполнителю":"Artist","По году":"Year","Видео":"Videos",
    "Главное":"Home","Исполнители":"Artists","Альбомы":"Albums","Музыка открывается здесь":"Music starts here","Загружаем релизы…":"Loading releases…","Проверяем опубликованные карточки FX.":"Checking published FX cards.","Пока нет опубликованных релизов":"No published releases yet","Здесь появятся проверенные и опубликованные карточки релизов FX.":"Published and verified FX release cards will appear here.","Каталог пока недоступен":"Catalog is not available yet","Не настроен адрес сервера FX.":"FX server URL is not configured.","Не удалось загрузить релизы":"Could not load releases","Повторить":"Try again","Без названия":"Untitled release","Исполнитель не указан":"Unknown artist","Новые релизы":"New releases","Альбомы и синглы":"Albums and singles","Здесь появятся новые релизы":"New releases will appear here","Мои исполнители":"My artists","Из личной Коллекции":"From your Collection","Загружаем исполнителей…":"Loading artists…","Берём их из твоей Коллекции.":"Loading them from your Collection.","Здесь появятся твои исполнители":"Your artists will appear here","Добавь карточку исполнителя в Коллекцию, чтобы видеть его обновления.":"Add an artist card to your Collection to follow their updates.","Карточка FX":"FX artist","Новое у моих исполнителей":"New from my artists","Релизы из каталога FX":"Releases from FX Catalog","Проверяем обновления…":"Checking updates…","Ищем опубликованные релизы твоих исполнителей.":"Looking for published releases from your artists.","Пока нет опубликованных обновлений":"No published updates yet","Новые проверенные релизы появятся здесь после публикации в FX.":"New verified releases will appear here when published in FX.","Альбомы и синглы исполнителей, за которыми вы решите следить.":"Albums and singles from artists you choose to follow.","Новые видео":"New videos","YouTube, VK и другие площадки":"YouTube, VK and other platforms","Обновления авторов будут здесь":"Creator updates will appear here","Новые видео и публикации каналов, которые вы добавите в отслеживание.":"New videos and posts from channels you follow.","Музыкальная лента":"Music feed","Подборки и новости FX":"FX picks and news","Лента пока готовит свою сцену":"The feed is getting ready","Здесь смогут появляться музыкальные новости, подборки и редакционные материалы.":"Music news, playlists and editorial features will appear here.","Моя коллекция":"My Collection","Моё Медиа":"My Media","Коллекция":"Collection","Плейлисты":"Playlists","Аккаунт":"Account",
    "Внешний альбом":"External album","SoundCloud":"SoundCloud","Кнопка громкости в полноразмерном плеере":"Full-player volume button",
    "Свернуть плеер":"Collapse player","Перемешать":"Shuffle","Тема":"Theme","Стандартная":"Standard","AMOLED · чёрный":"AMOLED · true black","Стартовый экран":"Startup screen","Взаимодействие · быстрый переход в заметках":"Interaction · Collection quick links",
    "Результаты поиска":"Search results","Ищем новые поступления…":"Searching incoming tracks…","Поиск поступлений временно недоступен.":"Incoming search is temporarily unavailable.","В плейлисте:":"In playlists:","Поступление":"Incoming","В каталоге FX":"In FX Catalog"
};
FX_EN_TRANSLATIONS["Поиск"] = "Search";
FX_EN_TRANSLATIONS["Добавить карточку"] = "Add card";
FX_EN_TRANSLATIONS["Поиск в коллекции…"] = "Search Collection…";
FX_EN_TRANSLATIONS["Поиск по медиа…"] = "Search Media…";
var fxOriginalTextNodes = new WeakMap();
var fxOriginalAttributes = new WeakMap();
var fxStoredLanguage = localStorage.getItem('fx_language');
var fxHasLegacyLocalData = (Array.isArray(rawPlaylists) && rawPlaylists.length > 0) ||
    (Array.isArray(recentTracks) && recentTracks.length > 0);
try {
    var oldCardsCache = JSON.parse(localStorage.getItem('my_tg_tracks_test') || '[]');
    if (Array.isArray(oldCardsCache) && oldCardsCache.length > 0) fxHasLegacyLocalData = true;
} catch (e) {}
// Existing local profiles keep the Russian interface on first upgrade; clean profiles start in English.
var fxLanguage = fxStoredLanguage === 'ru' || fxStoredLanguage === 'en'
    ? fxStoredLanguage
    : (fxHasLegacyLocalData ? 'ru' : 'en');
var fxLanguageUserChanged = false;
var collectionFilter = 'artist';
var fxLastNavPress = '';
var fxLastNavPressAt = 0;
var playlistEditModeId = null;
var playlistSelectedTrackIndexes = {};
var fxIsCatalogAdmin = false;
var fxCatalogMediaSearch = { query: '', items: [], loading: false, loaded: false, error: '', requestId: 0 };
var fxPublicCatalogSearch = { query: '', items: [], loading: false, loaded: false, error: '', requestId: 0 };
var fxCatalogPage = null;
var fxCatalogPageStack = [];
var fxCatalogEntityCache = Object.create(null);
var fxCatalogReturnSection = null;
var fxCatalogReturnTab = null;
var fxHomeReleases = { items: [], loadedAt: 0, loading: false, error: '' };
var fxHomeMusicFeed = { items: [], loadedAt: 0, loading: false, error: '', playAfterLoad: false, lastMixOrder: '' };
var fxHomeFollowedArtists = { items: [], releases: [], loadedAt: 0, signature: '', loading: false, error: '' };
var fxHomeCatalogArtists = { items: [], loadedAt: 0, loading: false, error: '', query: '', requestId: 0 };
var fxHomeCatalogArtistsSearchTimer = null;
var fxHomeCatalogArtistsPollTimer = null;
var FX_HOME_CATALOG_ARTISTS_POLL_INTERVAL_MS = 15000;
var fxHomeDirectoryView = 'home';
var fxHomeDirectoryReleases = { items: [], loadedAt: 0, loading: false, error: '' };
var fxCatalogReturnHomeView = 'home';
var fxHomeYouTube = { items: [], page: 0, loadedAt: 0, signature: '', loading: false, error: '' };
var fxHomeYouTubeFeatured = { items: [], loadedAt: 0, loading: false, error: '' };
var fxHomeFxRecommendations = { items: [], loadedAt: 0, loading: false, error: '' };
var fxYouTubeDirectory = {
    view: 'list', channelId: '', item: null, videos: [], nextPageToken: '',
    formMode: '', formReturnView: 'list', loading: false, loadingMore: false,
    requestId: 0, pageRequestId: 0, error: ''
};

function applyLanguage(lang) {
    lang = lang === 'ru' ? 'ru' : 'en';
    if (!document.body) return;
    document.documentElement.lang = lang;
    var walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
    var node;
    while ((node = walker.nextNode())) {
        if (!fxOriginalTextNodes.has(node)) fxOriginalTextNodes.set(node, node.nodeValue);
        var original = fxOriginalTextNodes.get(node);
        var translated = (lang === 'en') ? FX_EN_TRANSLATIONS[original.trim()] : null;
        if (translated) {
            var lead = (original.match(/^\s*/) || [''])[0];
            var tail = (original.match(/\s*$/) || [''])[0];
            node.nodeValue = lead + translated + tail;
        } else {
            node.nodeValue = original;
        }
    }
    var attrs = ['placeholder', 'title', 'aria-label'];
    document.querySelectorAll('input, textarea, button, [title], [aria-label]').forEach(function(el) {
        var saved = fxOriginalAttributes.get(el) || {};
        attrs.forEach(function(attr) {
            if (!el.hasAttribute(attr)) return;
            if (saved[attr] === undefined) saved[attr] = el.getAttribute(attr);
            var original = saved[attr];
            el.setAttribute(attr, (lang === 'en' && FX_EN_TRANSLATIONS[original]) ? FX_EN_TRANSLATIONS[original] : original);
        });
        fxOriginalAttributes.set(el, saved);
    });
    var enButton = document.getElementById('lang-en');
    var ruButton = document.getElementById('lang-ru');
    if (enButton) enButton.classList.toggle('active', lang === 'en');
    if (ruButton) ruButton.classList.toggle('active', lang === 'ru');
}

function setLanguage(lang, persist) {
    if (lang !== 'en' && lang !== 'ru') return;
    fxLanguage = lang;
    if (persist !== false) fxLanguageUserChanged = true;
    try { localStorage.setItem('fx_language', lang); } catch (e) {}

    // Rebuild dynamic content in the chosen language before translating static labels.
    if (activeTab === 'notes') {
        renderNotesList();
    } else if (activeTab === 'account') {
        renderProfile();
    } else if (activeTab === 'media') {
        var openedPlaylist = userPlaylists.find(function(pl) { return String(pl.id) === String(currentPl); });
        if (openedPlaylist) openPlaylistDetails(openedPlaylist.id);
        else renderCurrentTab();
    }
    applyLanguage(lang);

    if (persist !== false) {
        try {
            var cloud = window.Telegram && Telegram.WebApp && Telegram.WebApp.CloudStorage;
            if (cloud && Telegram.WebApp.isVersionAtLeast && Telegram.WebApp.isVersionAtLeast('6.9')) {
                cloud.setItem('fx_language', lang, function() {});
            }
        } catch (e) {}
    }
}

function initializeLanguagePreference() {
    var localLanguage = localStorage.getItem('fx_language');
    var fallbackLanguage = localLanguage === 'ru' || localLanguage === 'en' ? localLanguage : fxLanguage;
    setLanguage(fallbackLanguage, false);
    try {
        var cloud = window.Telegram && Telegram.WebApp && Telegram.WebApp.CloudStorage;
        if (cloud && Telegram.WebApp.isVersionAtLeast && Telegram.WebApp.isVersionAtLeast('6.9')) {
            cloud.getItem('fx_language', function(err, value) {
                if (fxLanguageUserChanged || err) return;
                if (value === 'ru' || value === 'en') setLanguage(value, false);
                else setLanguage(fallbackLanguage, true);
            });
        }
    } catch (e) {}
}

function mergeRecordsById(localItems, remoteItems) {
    var result = [];
    var indexes = Object.create(null);
    function add(item, isRemote) {
        if (!item || item.id === undefined || item.id === null) return;
        var key = String(item.id);
        if (!Object.prototype.hasOwnProperty.call(indexes, key)) {
            indexes[key] = result.length;
            result.push(item);
            return;
        }
        var currentIndex = indexes[key];
        var current = result[currentIndex];
        var currentStamp = Number(current.updatedAt) || 0;
        var incomingStamp = Number(item.updatedAt) || 0;
        if (incomingStamp > currentStamp || (isRemote && incomingStamp > 0 && currentStamp === 0)) result[currentIndex] = item;
    }
    (Array.isArray(localItems) ? localItems : []).forEach(function(item) { add(item, false); });
    (Array.isArray(remoteItems) ? remoteItems : []).forEach(function(item) { add(item, true); });
    return result;
}

function persistPlaylistsLocal() {
    var previousById = Object.create(null);
    try {
        var previous = JSON.parse(localStorage.getItem('fx_playlists') || '[]');
        if (Array.isArray(previous)) {
            previous.forEach(function(pl) {
                if (pl && pl.id !== undefined && pl.id !== null) previousById[String(pl.id)] = pl;
            });
        }
    } catch (e) {}

    var stamp = Date.now();
    userPlaylists.forEach(function(pl) {
        if (!pl || pl.id === undefined || pl.id === null) return;
        var previousItem = previousById[String(pl.id)];
        if (!previousItem) {
            pl.updatedAt = Number(pl.updatedAt) || stamp;
            return;
        }

        // Do not advance the timestamp of untouched playlists. This lets
        // mergeRecordsById prefer a genuinely newer change from another device.
        var currentComparable = Object.assign({}, pl);
        var previousComparable = Object.assign({}, previousItem);
        delete currentComparable.updatedAt;
        delete previousComparable.updatedAt;
        if (JSON.stringify(currentComparable) !== JSON.stringify(previousComparable)) {
            pl.updatedAt = stamp;
        } else if (!pl.updatedAt && previousItem.updatedAt) {
            pl.updatedAt = previousItem.updatedAt;
        }
    });

    try { localStorage.setItem('fx_playlists', JSON.stringify(userPlaylists)); } catch (e) {}
    saveFxDeviceCache();
    scheduleServerBackup();
}

var FX_DEVICE_DB_NAME = 'fx_music_device_cache_v1';
var FX_DEVICE_DB_VERSION = 1;

function saveFxDeviceCache() {
    var snapshot = {
        tracks: Array.isArray(savedTracks) ? savedTracks : [],
        playlists: Array.isArray(userPlaylists) ? userPlaylists : [],
        savedAt: Date.now()
    };
    try {
        localStorage.setItem('my_tg_tracks_test', JSON.stringify(snapshot.tracks));
        localStorage.setItem('fx_playlists', JSON.stringify(snapshot.playlists));
    } catch (e) {}

    try {
        if (!window.indexedDB) return;
        var request = window.indexedDB.open(FX_DEVICE_DB_NAME, FX_DEVICE_DB_VERSION);
        request.onupgradeneeded = function() {
            var db = request.result;
            if (!db.objectStoreNames.contains('snapshot')) db.createObjectStore('snapshot');
        };
        request.onsuccess = function() {
            var db = request.result;
            try {
                var tx = db.transaction('snapshot', 'readwrite');
                tx.objectStore('snapshot').put(snapshot, 'current');
                tx.oncomplete = function() { db.close(); };
                tx.onerror = function() { db.close(); };
            } catch (e) { db.close(); }
        };
        request.onerror = function() {};
    } catch (e) {}
}

function loadFxDeviceCache(callback) {
    if (!window.indexedDB) {
        if (typeof callback === 'function') callback(null);
        return;
    }
    try {
        var request = window.indexedDB.open(FX_DEVICE_DB_NAME, FX_DEVICE_DB_VERSION);
        request.onupgradeneeded = function() {
            var db = request.result;
            if (!db.objectStoreNames.contains('snapshot')) db.createObjectStore('snapshot');
        };
        request.onsuccess = function() {
            var db = request.result;
            var result = null;
            try {
                var tx = db.transaction('snapshot', 'readonly');
                var getRequest = tx.objectStore('snapshot').get('current');
                getRequest.onsuccess = function() { result = getRequest.result || null; };
                getRequest.onerror = function() { result = null; };
                tx.oncomplete = function() {
                    db.close();
                    if (typeof callback === 'function') callback(result);
                };
                tx.onerror = function() {
                    db.close();
                    if (typeof callback === 'function') callback(null);
                };
            } catch (e) {
                db.close();
                if (typeof callback === 'function') callback(null);
            }
        };
        request.onerror = function() {
            if (typeof callback === 'function') callback(null);
        };
    } catch (e) {
        if (typeof callback === 'function') callback(null);
    }
}


var fxServerBackupState = {
    ready: false,
    loading: false,
    saving: false,
    pending: false,
    timer: null
};
var tgMediaLoadInFlight = false;
var tgMediaLastLoadedAt = 0;
var FX_COLLECTION_CLOUD_MANIFEST_KEY = 'fx_collection_cloud_manifest_v2';
var FX_COLLECTION_CLOUD_CHUNK_PREFIX = 'fx_collection_v2_';
var fxCollectionCloudWriteSequence = 0;
var fxCollectionCloudWriteTail = Promise.resolve();

var activeTab = 'home', currentPl = 'all', browseList = [], currentList = [], noteFilter = 'all', noteGrid = localStorage.getItem('fx_collection_grid') !== '0', idx = 0, repeatMode = 0;
var DUAL_QUEUE_STORAGE_KEY = 'fx_dual_queues_v1';
var activeQueueSlot = 0;
var queueSlots = loadDualQueueState();
try { var savedDualState = JSON.parse(localStorage.getItem(DUAL_QUEUE_STORAGE_KEY) || 'null'); if (savedDualState && (savedDualState.active === 1 || savedDualState.active === 0)) activeQueueSlot = savedDualState.active; } catch (e) {}
currentList = queueSlots[activeQueueSlot].tracks;
idx = queueSlots[activeQueueSlot].index;
repeatMode = queueSlots[activeQueueSlot].repeatMode;
var audio = document.getElementById('audio'), ytBox = document.getElementById('yt-container'), ytFrame = document.getElementById('yt-frame');
var vkPlayerObj = null;
var currentReleaseId = null;
var fxPlaybackSession = null;
var fxPlaybackSessionId = 0;
var fxNextPreflightController = null;
var fxNextPreflightTimer = null;
var fxPreflightedTracks = {};
var FX_DURATION_CACHE_KEY = 'fx_track_durations_v1';
var fxTrackDurationCache = loadTrackDurationCache();
var fxDurationObserver = null;
var fxDurationProbeQueue = [];
var fxDurationProbeJobs = {};
var fxDurationProbeActive = 0;
var fxDurationProbeFailed = {};

function createEmptyQueue(name) {
    return {
        name: name,
        tracks: [],
        index: 0,
        position: 0,
        repeatMode: 0,
        shuffleOn: false,
        insertCursor: 1,
        source: '',
        isPlaying: false,
        playbackState: 'idle'
    };
}

function loadDualQueueState() {
    var defaults = [createEmptyQueue('Очередь 1'), createEmptyQueue('Очередь 2')];
    try {
        var saved = JSON.parse(localStorage.getItem(DUAL_QUEUE_STORAGE_KEY) || 'null');
        if (!saved || !Array.isArray(saved.queues)) return defaults;
        return defaults.map(function(base, i) {
            var item = saved.queues[i] || {};
            return {
                name: base.name,
                tracks: Array.isArray(item.tracks) ? item.tracks : [],
                index: Math.max(0, Math.min(Number(item.index) || 0, Math.max(0, (item.tracks || []).length - 1))),
                position: Math.max(0, Number(item.position) || 0),
                repeatMode: [0, 1, 2].indexOf(Number(item.repeatMode)) >= 0 ? Number(item.repeatMode) : 0,
                shuffleOn: !!item.shuffleOn,
                insertCursor: Math.max(0, Number(item.insertCursor) || 0),
                source: String(item.source || ''),
                // A restored queue is always paused; playback never resumes automatically.
                isPlaying: false,
                playbackState: 'paused'
            };
        });
    } catch (e) {
        console.warn('Не удалось восстановить локальные очереди:', e.message);
        return defaults;
    }
}

function persistDualQueues() {
    try {
        var safeQueues = queueSlots.map(function(q) {
            var savedTracks = q.tracks.map(function(track) {
                var copy = Object.assign({}, track);
                // Telegram stream URLs are time-limited and are refreshed when a track starts.
                if (((copy.type === 'tg_audio' || copy.type === 'tg_video') && copy.id) || copy.type === 'fx_incoming' || copy.type === 'fx_shared') delete copy.url;
                return copy;
            });
            return {
                tracks: savedTracks,
                index: q.index,
                position: q.position,
                repeatMode: q.repeatMode,
                shuffleOn: q.shuffleOn,
                insertCursor: q.insertCursor,
                source: q.source
            };
        });
        localStorage.setItem(DUAL_QUEUE_STORAGE_KEY, JSON.stringify({ active: activeQueueSlot, queues: safeQueues }));
    } catch (e) {
        console.warn('Не удалось сохранить очереди:', e.message);
    }
}

function syncActiveQueueAliases() {
    var q = queueSlots[activeQueueSlot] || queueSlots[0];
    currentList = q.tracks;
    idx = q.index;
    repeatMode = q.repeatMode;
}

function getActiveQueue() {
    return queueSlots[activeQueueSlot];
}

function trackIdentity(track) {
    if (!track) return '';
    // Shared Mix entries keep a stable source identity even when their
    // personal-library record receives its own namespaced storage ID.
    if (track.type === 'fx_shared') {
        var archiveSourceId = Number(track.archiveDiscoveryId);
        if (Number.isFinite(archiveSourceId) && archiveSourceId > 0) {
            return 'fx_shared:archive:' + String(archiveSourceId);
        }

        // Older saved entries may need to retain their pre-storage identity.
        var persistedSharedIdentity = String(track.sharedSourceIdentity || '').trim();
        if (persistedSharedIdentity) return persistedSharedIdentity;

        var catalogSourceId = track.catalogTrackId || track.sharedPublicId || track.id;
        var normalizedCatalogSourceId = String(catalogSourceId == null ? '' : catalogSourceId).trim();
        if (normalizedCatalogSourceId) {
            return 'fx_shared:catalog:' + normalizedCatalogSourceId;
        }

        // Never let an empty ID collapse every shared track into one record.
        // Metadata is only a fallback for older feed payloads without IDs.
        var titleKey = String(track.title || '').trim().toLowerCase();
        var artistKey = String(track.artist || '').trim().toLowerCase();
        return titleKey || artistKey
            ? 'fx_shared:meta:' + titleKey + '|' + artistKey
            : '';
    }
    if (track.type === 'fx_incoming' || track.type === 'tg_audio') {
        var telegramMediaId = track.incomingMediaId != null
            ? track.incomingMediaId : track.id;
        if (telegramMediaId !== undefined && telegramMediaId !== null) {
            return 'telegram-audio:id:' + String(telegramMediaId);
        }
    }
    if (track.id !== undefined && track.id !== null && String(track.id).trim()) {
        return String(track.type || 'track') + ':id:' + String(track.id).trim();
    }
    if (track.url) return 'url:' + String(track.url);
    return 'meta:' + String(track.title || '') + '|' + String(track.artist || '');
}

function isTrackPlaying(track) {
    var current = currentList && currentList[idx];
    return !!(current && trackIdentity(current) === trackIdentity(track));
}

var fxArtistResolutionCache = Object.create(null);

function fxResolveArtistPublicId(track) {
    if (!track) return Promise.reject(new Error('TRACK_MISSING'));
    var linkedId = String(track.catalogArtistPublicId || '').trim();
    if (linkedId) return Promise.resolve(linkedId);

    var artistName = String(track.artist || '').trim();
    if (!artistName) return Promise.reject(new Error('ARTIST_NAME_MISSING'));
    if (!SYNC_URL) return Promise.reject(new Error('SERVER_NOT_CONFIGURED'));
    if (!window.Telegram || !Telegram.WebApp || !Telegram.WebApp.initData) {
        return Promise.reject(new Error('TELEGRAM_AUTH_REQUIRED'));
    }

    var cacheKey = artistName.toLocaleLowerCase();
    if (fxArtistResolutionCache[cacheKey]) {
        track.catalogArtistPublicId = fxArtistResolutionCache[cacheKey];
        return Promise.resolve(fxArtistResolutionCache[cacheKey]);
    }

    var serverBase = SYNC_URL.charAt(SYNC_URL.length - 1) === '/'
        ? SYNC_URL.slice(0, -1) : SYNC_URL;
    return fetch(serverBase + '/api/catalog/collection-artists', {
        method: 'POST',
        headers: telegramAuthHeaders({ 'Content-Type': 'application/json' }),
        body: JSON.stringify({ names: [artistName], public_ids: [] }),
        cache: 'no-store'
    }).then(function(response) {
        return response.json().catch(function() { return {}; }).then(function(result) {
            if (!response.ok || !result || result.status !== 'ok' || !Array.isArray(result.items)) {
                throw new Error('ARTIST_LOOKUP_FAILED');
            }
            return result.items;
        });
    }).then(function(items) {
        var exact = items.filter(function(item) {
            if (!item || !item.public_id) return false;
            var names = (Array.isArray(item.matched_names) ? item.matched_names : [])
                .concat(item.name ? [item.name] : []);
            return names.some(function(name) {
                return String(name || '').trim().toLocaleLowerCase() === cacheKey;
            });
        });
        var unique = Object.create(null);
        exact.forEach(function(item) { unique[String(item.public_id)] = item; });
        var ids = Object.keys(unique);
        if (ids.length > 1) throw new Error('ARTIST_MATCH_AMBIGUOUS');
        if (ids.length !== 1) throw new Error('ARTIST_CARD_NOT_FOUND');

        var publicId = ids[0];
        fxArtistResolutionCache[cacheKey] = publicId;
        track.catalogArtistPublicId = publicId;
        return publicId;
    });
}

function fxOpenArtistCardForTrack(track) {
    fxResolveArtistPublicId(track).then(function(publicId) {
        openFxCatalogArtist(publicId);
    }).catch(function(error) {
        var code = String(error && error.message || '');
        var message = code === 'ARTIST_CARD_NOT_FOUND'
            ? (fxLanguage === 'en'
                ? 'An FX artist card is not ready yet. FX is still collecting and checking the artist information. Please try again later.'
                : 'Карточка исполнителя FX ещё не готова. FX продолжает собирать и проверять информацию об исполнителе. Попробуй немного позже.')
            : code === 'ARTIST_MATCH_AMBIGUOUS'
                ? (fxLanguage === 'en'
                    ? 'Several artist cards match this name. Automatic navigation was stopped to avoid opening the wrong artist.'
                    : 'Найдено несколько исполнителей с таким именем. Автоматический переход остановлен, чтобы не открыть чужую карточку.')
                : (fxLanguage === 'en'
                    ? 'Could not resolve the artist card. Open FX inside Telegram and check the server connection.'
                    : 'Не удалось найти карточку исполнителя. Открой FX внутри Telegram и проверь подключение сервера.');
        alert(message);
    });
}

function updateFullPlayerArtistLink(track) {
    var artist = document.getElementById('big-artist');
    if (!artist) return;
    var publicId = track && track.catalogArtistPublicId ? String(track.catalogArtistPublicId) : '';
    var hasArtist = !!(publicId || String(track && track.artist || '').trim());
    artist.onclick = null;
    artist.style.cursor = hasArtist ? 'pointer' : '';
    artist.style.textDecoration = hasArtist ? 'underline dotted' : '';
    artist.setAttribute('role', hasArtist ? 'link' : 'text');
    artist.setAttribute('aria-label', hasArtist
        ? (fxLanguage === 'en' ? 'Open artist card' : 'Открыть карточку исполнителя')
        : (fxLanguage === 'en' ? 'Artist' : 'Исполнитель'));
    if (hasArtist) {
        artist.onclick = function(event) {
            if (event) event.stopPropagation();
            fxOpenArtistCardForTrack(track);
        };
    }
}

function updateFullPlayerPrimaryAction(track) {
    var button = document.getElementById('fp-track-primary-action');
    if (!button) return;
    var isIncoming = !!(track && track.type === 'fx_incoming');
    var isSaved = !!(track && !isIncoming && isTrackInPersonalMedia(track));
    var plusIcon = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M12 8v8M8 12h8"/></svg>';
    var checkIcon = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="m8 12 2.5 2.5L16 9"/></svg>';
    button.innerHTML = (isIncoming || isSaved) ? checkIcon : plusIcon;
    // The check is an active remove action, not a disabled status icon.
    button.disabled = false;
    button.style.opacity = '1';
    button.style.cursor = 'pointer';
    button.setAttribute('aria-pressed', isSaved ? 'true' : 'false');
    button.setAttribute('aria-label', isIncoming
        ? (fxLanguage === 'en' ? 'Add to playlist' : 'Добавить в плейлист')
        : isSaved
            ? (fxLanguage === 'en' ? 'Remove from My Media' : 'Убрать из Моего Медиа')
            : (fxLanguage === 'en' ? 'Add to My Media' : 'Добавить в Моё Медиа'));
    button.setAttribute('title', isIncoming
        ? (fxLanguage === 'en' ? 'Add to playlist' : 'Добавить в плейлист')
        : isSaved
            ? (fxLanguage === 'en' ? 'Remove from My Media' : 'Убрать из Моего Медиа')
            : (fxLanguage === 'en' ? 'Add to My Media' : 'Добавить в Моё Медиа'));
    button.style.color = 'var(--accent)';
}

function handleFullPlayerPrimaryAction() {
    var track = currentList && currentList[idx];
    if (!track || track.type === 'note') return;
    if (track.type === 'fx_incoming') {
        openSelectPlaylistModal(track);
        return;
    }
    if (isTrackInPersonalMedia(track)) {
        confirmRemoveTrackFromLibrary(track);
        return;
    }
    if (addTrackToPersonalMedia(track)) {
        updateFullPlayerPrimaryAction(track);
    } else {
        alert(fxLanguage === 'en'
            ? 'The track could not be saved to My Media. Please try again.'
            : 'Не удалось сохранить трек в Моё Медиа. Попробуй ещё раз.');
    }
}

function getLivePlaybackStateForTrack(track) {
    var session = fxPlaybackSession;
    if (!track || !session || session.slot !== activeQueueSlot ||
        session.trackKey !== trackIdentity(track)) return 'paused';

    if (window._fxPlaybackKind === 'tg_video') {
        var video = document.getElementById('tg-video');
        if (video && !video.paused && !video.ended) {
            return video.readyState >= 2 ? 'playing' : 'buffering';
        }
        return 'paused';
    }

    if (window._fxPlaybackKind === 'yt') {
        try {
            var playerState = vkPlayerObj && typeof vkPlayerObj.getState === 'function'
                ? vkPlayerObj.getState() : null;
            if (playerState === 1 || playerState === 'playing') return 'playing';
            if (playerState === 3 || playerState === 'buffering') return 'buffering';
        } catch (e) {}
        return 'paused';
    }

    if (audio && !audio.paused && !audio.ended) {
        var current = audio.currentSrc || audio.src || '';
        var expected = session.url || '';
        try { if (current) current = new URL(current, document.baseURI).href; } catch (e) {}
        try { if (expected) expected = new URL(expected, document.baseURI).href; } catch (e) {}
        if (!expected || !current || expected === current) {
            return audio.readyState >= 2 ? 'playing' : 'buffering';
        }
    }
    return 'paused';
}

function restoreLocalQueuePlayerUI() {
    syncActiveQueueAliases();
    updateFullPlayerSourceLabel();
    if (!currentList.length) {
        var emptyMini = document.getElementById('mini-player');
        if (emptyMini) emptyMini.classList.remove('visible');
        return;
    }
    var track = currentList[idx];
    if (!track) return;
    var liveState = getLivePlaybackStateForTrack(track);
    if (liveState === 'playing' || liveState === 'buffering') {
        // Refreshing Telegram media while the Mini App is resumed must not
        // overwrite the live media element state with a stale paused UI.
        setPlaybackState(liveState, fxPlaybackSession);
    } else {
        queueSlots[activeQueueSlot].isPlaying = false;
        queueSlots[activeQueueSlot].playbackState = 'paused';
        updateMediaSessionPlaybackState('paused');
        syncBtns('▶');
    }
    var mini = document.getElementById('mini-player');
    if (mini) mini.classList.add('visible');
    applyTrackCovers(track);
    updateFullPlayerPrimaryAction(track);
    var title = cleanName(track.title);
    var miniTitle = document.getElementById('mini-title');
    var miniArtist = document.getElementById('mini-artist');
    var bigTitle = document.getElementById('big-title');
    var bigArtist = document.getElementById('big-artist');
    if (miniTitle) miniTitle.textContent = title;
    var restoredArtist = track.type === 'tg_video'
        ? (fxLanguage === 'en' ? 'Telegram video' : 'Видео ТГ')
        : (track.artist || 'FXMusic');
    if (miniArtist) miniArtist.textContent = restoredArtist;
    if (bigTitle) bigTitle.textContent = title;
    if (bigArtist) bigArtist.textContent = track.type === 'tg_video' ? restoredArtist : (track.artist || '');
    updateFullPlayerArtistLink(track);
    updateMediaSessionMetadata(track);
}

function refreshQueuedTelegramLinks() {
    var telegramSources = (Array.isArray(tgMediaTracks) ? tgMediaTracks : [])
        .concat(Array.isArray(tgPlaylistMediaTracks) ? tgPlaylistMediaTracks : []);
    if (!telegramSources.length) return;

    var byId = {};
    telegramSources.forEach(function(track) {
        if (track && track.id !== undefined && track.id !== null) byId[String(track.id)] = track;
    });
    function findFresh(track) {
        var fresh = track && track.id !== undefined && track.id !== null
            ? byId[String(track.id)] : null;
        if (!fresh && track && (track.type === 'tg_audio' || track.type === 'tg_video')) {
            fresh = telegramSources.find(function(candidate) {
                return cleanName(candidate.title).toLowerCase() === cleanName(track.title).toLowerCase() &&
                    String(candidate.artist || '').toLowerCase() === String(track.artist || '').toLowerCase();
            }) || null;
        }
        return fresh;
    }
    function mergeFreshTrack(track, fresh) {
        return Object.assign({}, track, {
            id: fresh.id,
            title: fresh.title || track.title,
            artist: fresh.artist || track.artist,
            file_id: fresh.file_id || track.file_id,
            url: fresh.url || track.url,
            cover: fresh.cover || track.cover,
            cover_small: fresh.cover_small || track.cover_small || fresh.cover || null,
            cover_large: fresh.cover_large || track.cover_large || fresh.cover || null,
            cover_source: fresh.cover_source || track.cover_source || '',
            duration: fresh.duration || track.duration || null,
            catalogTrackId: fresh.catalogTrackId || track.catalogTrackId || null
        });
    }

    var playlistsChanged = false;
    (Array.isArray(userPlaylists) ? userPlaylists : []).forEach(function(playlist) {
        if (!Array.isArray(playlist.tracks)) return;
        playlist.tracks.forEach(function(track, index) {
            var fresh = findFresh(track);
            if (!fresh) return;
            var updated = mergeFreshTrack(track, fresh);
            if (updated.url !== track.url || updated.title !== track.title ||
                updated.artist !== track.artist || updated.cover !== track.cover) {
                playlist.tracks[index] = updated;
                playlistsChanged = true;
            }
        });
    });

    queueSlots.forEach(function(q) {
        q.tracks.forEach(function(track, index) {
            var fresh = findFresh(track);
            if (fresh) q.tracks[index] = mergeFreshTrack(track, fresh);
        });
    });

    if (playlistsChanged) persistPlaylistsLocal();
    syncActiveQueueAliases();
    persistDualQueues();
}

function pauseCurrentMediaAndRememberPosition() {
    if (window._fxPlaybackKind === 'yt' && vkPlayerObj && window._fxPlaybackQueueSlot === activeQueueSlot && typeof vkPlayerObj.getCurrentTime === 'function') {
    try {
        var vkPosition = Number(vkPlayerObj.getCurrentTime());
        if (Number.isFinite(vkPosition) && vkPosition >= 0) q.position = vkPosition;
    } catch (e) {}
}
    if (fxNextPreflightTimer) {
        clearTimeout(fxNextPreflightTimer);
        fxNextPreflightTimer = null;
    }
    if (fxNextPreflightController) {
        try { fxNextPreflightController.abort(); } catch (e) {}
        fxNextPreflightController = null;
    }
    var q = getActiveQueue();
    if (audio && audio.src && window._fxPlaybackQueueSlot === activeQueueSlot && window._fxPlaybackKind !== 'tg_video' && window._fxPlaybackKind !== 'yt') q.position = Math.max(0, Number(audio.currentTime) || 0);
    var video = document.getElementById('tg-video');
    var videoBox = document.getElementById('tg-vid-box');
    if (video && videoBox && videoBox.style.display === 'block' && video.src && window._fxPlaybackQueueSlot === activeQueueSlot && window._fxPlaybackKind === 'tg_video') q.position = Math.max(0, Number(video.currentTime) || 0);
    q.isPlaying = false;
    q.playbackState = q.tracks && q.tracks.length ? 'paused' : 'idle';
    try { if (audio) audio.pause(); } catch (e) {}
    try { if (video) video.pause(); } catch (e) {}
    try { if (vkPlayerObj && typeof vkPlayerObj.pause === 'function') vkPlayerObj.pause(); } catch (e) {}
    persistDualQueues();
}

function confirmQueueReplace(message, callback) {
    if (window.Telegram && Telegram.WebApp && typeof Telegram.WebApp.showConfirm === 'function') {
        Telegram.WebApp.showConfirm(message, function(ok) { if (ok) callback(); });
    } else if (window.confirm(message)) {
        callback();
    }
}

function refreshQueueTrackFromLibrary(track) {
    var copy = Object.assign({}, track || {});
    if (copy.type === 'fx_incoming') return copy;
    if (copy.type !== 'tg_audio' && copy.type !== 'tg_video') return copy;
    var fresh = null;
    if (copy.id !== undefined && copy.id !== null) {
        fresh = tgMediaTracks.find(function(candidate) { return String(candidate.id) === String(copy.id); }) || null;
    }
    if (!fresh && copy.file_id) {
        fresh = tgMediaTracks.find(function(candidate) {
            return candidate.file_id && String(candidate.file_id) === String(copy.file_id);
        }) || null;
    }
    // Never swap one persisted Telegram source for another solely because
    // title and artist happen to match; those fields can describe alternate versions.
    if (!fresh && copy.id == null && !copy.file_id) {
        fresh = tgMediaTracks.find(function(candidate) {
            return cleanName(candidate.title).toLowerCase() === cleanName(copy.title).toLowerCase() &&
                String(candidate.artist || '').toLowerCase() === String(copy.artist || '').toLowerCase();
        }) || null;
    }
    if (fresh) {
        copy.id = fresh.id;
        copy.file_id = fresh.file_id;
        copy.url = fresh.url;
        copy.cover = fresh.cover || copy.cover;
        copy.cover_small = fresh.cover_small || fresh.cover || copy.cover_small || copy.cover;
        copy.cover_large = copy.cover_large || fresh.cover_large || null;
        copy.cover_source = copy.cover_source || fresh.cover_source || '';
        copy.duration = copy.duration || fresh.duration || null;
    }
    return copy;
}

function startQueueFromList(sourceList, startIndex, targetSlot, sourceName, options) {
    options = options || {};
    var source = Array.isArray(sourceList) ? sourceList : [];
    var start = Math.max(0, Number(startIndex) || 0);
    var filtered = source.slice(start).filter(function(track) { return track && track.type !== 'note'; });
    var playable = options.keepAll ? filtered : filtered.slice(0, 101);
    if (!playable.length) {
        alert('В этом списке нет композиций для воспроизведения.');
        return false;
    }
    pauseCurrentMediaAndRememberPosition();
    var slot = (targetSlot === 1) ? 1 : 0;
    queueSlots[slot].tracks = playable.map(refreshQueueTrackFromLibrary);
    queueSlots[slot].index = 0;
    queueSlots[slot].position = 0;
    queueSlots[slot].repeatMode = 0;
    queueSlots[slot].shuffleOn = !!options.shuffleOn;
    queueSlots[slot].insertCursor = 1;
    queueSlots[slot].source = sourceName || 'Медиатека';
    activeQueueSlot = slot;
    syncActiveQueueAliases();
    persistDualQueues();
    playQueueTrack(0, { resume: false });
    renderQueueList();
    return true;
}

function startQueueInOtherSlot(sourceList, startIndex, sourceName) {
    var target = 1 - activeQueueSlot;
    var existing = queueSlots[target];
    var proceed = function() { startQueueFromList(sourceList, startIndex, target, sourceName); };
    if (existing.tracks.length) {
        confirmQueueReplace('Очередь ' + (target + 1) + ' уже содержит ' + existing.tracks.length + ' треков. Заменить её новой подборкой?', proceed);
    } else {
        proceed();
    }
}

function enqueueTrackNext(track) {
    if (!track || track.type === 'note') return;
    var q = getActiveQueue();
    if (!q.tracks.length) {
        startQueueFromList([track], 0, activeQueueSlot, fxLanguage === 'en' ? 'Added track' : 'Добавленный трек');
        return;
    }
    var upcoming = Math.max(0, q.tracks.length - q.index - 1);
    if (upcoming >= 100) {
        alert(fxLanguage === 'en' ? 'This queue already has 100 upcoming tracks.' : 'В этой очереди уже есть 100 следующих треков.');
        return;
    }
    var insertAt = Math.max(q.index + 1, Math.min(q.insertCursor || q.index + 1, q.tracks.length));
    q.tracks.splice(insertAt, 0, refreshQueueTrackFromLibrary(track));
    q.insertCursor = insertAt + 1;
    persistDualQueues();
    renderQueueList();
}

function switchQueueSlot(slot) {
    var target = (slot === 1) ? 1 : 0;
    if (target === activeQueueSlot) {
        renderQueueList();
        return;
    }
    pauseCurrentMediaAndRememberPosition();
    activeQueueSlot = target;
    syncActiveQueueAliases();
    persistDualQueues();
    if (currentList.length) {
        playQueueTrack(Math.min(idx, currentList.length - 1), { resume: true });
    } else {
        fxPlaybackSession = null;
        window._fxPlaybackSession = null;
        audio.pause();
        audio.removeAttribute('src');
        audio.load();
        var video = document.getElementById('tg-video');
        if (video) { video.pause(); video.removeAttribute('src'); video.load(); }
        if (ytBox) ytBox.style.display = 'none';
        if (ytFrame) ytFrame.src = '';
        var videoBox = document.getElementById('tg-vid-box');
        if (videoBox) videoBox.style.display = 'none';
        var mini = document.getElementById('mini-player');
        if (mini) mini.classList.remove('visible');
        closeFull();
        syncBtns('▶');
        renderQueueList();
    }
}

var statusMap = {
    plan: { label: '📋 В планах', color: '#888888' },
    listen: { label: '🎧 Слушаю', color: '#3b82f6' },
    done: { label: '✅ Прослушано', color: '#10b981' },
    fav: { label: '⭐ Любимое', color: '#f59e0b' },
    drop: { label: '🗑 Брошено', color: '#ef4444' }
};

function cleanName(name) {
    var str = Array.isArray(name) ? name.join('') : String(name || 'Без названия');
    return str.replace(/\.(mp3|m4a|ogg|wav)$/i, '').replace(/,\s*$/, '');
}

function refreshViewsAfterDeviceRestore() {
    savedTracks = normalizeFxSharedPersonalMediaRecords(savedTracks);
    refreshQueuedTelegramLinks();
    tracks = tgMediaTracks.concat(myMusic, savedTracks);
    if (activeTab === 'home') { loadHomeFollowedArtists(true); loadHomeYouTubeVideos(true); }
    if (activeTab === 'notes') renderNotesList();
    else if (activeTab === 'media') {
        var openedPlaylist = userPlaylists.find(function(pl) { return String(pl.id) === String(currentPl); });
        if (openedPlaylist) openPlaylistDetails(openedPlaylist.id);
        else renderCurrentTab();
    }
    renderProfile();
}

function getTelegramCloudStorage() {
    var webApp = window.Telegram && Telegram.WebApp;
    if (!webApp || !webApp.CloudStorage ||
        !webApp.isVersionAtLeast || !webApp.isVersionAtLeast('6.9')) return null;
    return webApp.CloudStorage;
}

function splitCloudValue(value, maxLength) {
    var points = Array.from(String(value || ''));
    var chunks = [];
    for (var i = 0; i < points.length; i += maxLength) {
        chunks.push(points.slice(i, i + maxLength).join(''));
    }
    return chunks.length ? chunks : ['[]'];
}

function writeTelegramCloudSnapshotNow(dataStr, callback) {
    var cloud = getTelegramCloudStorage();
    if (!cloud) {
        if (callback) callback(new Error('Telegram CloudStorage is unavailable'));
        return;
    }

    // Keep every Telegram value well below 4096 UTF-16 code units, including emoji.
    var chunks = splitCloudValue(dataStr, 1800);
    // Leave room under Telegram's 1024-key per-user limit for other app settings.
    if (chunks.length > 350) {
        if (callback) callback(new Error('Cloud snapshot exceeds the safe Telegram key count'));
        return;
    }

    fxCollectionCloudWriteSequence += 1;
    var generation = Date.now().toString(36) + '_' + fxCollectionCloudWriteSequence.toString(36);
    var chunkKeys = chunks.map(function(_, index) {
        return FX_COLLECTION_CLOUD_CHUNK_PREFIX + generation + '_' + String(index).padStart(4, '0');
    });
    var index = 0;

    function fail(error) {
        if (callback) callback(error || new Error('Telegram CloudStorage write failed'));
    }
    function writeNextChunk() {
        if (index >= chunks.length) {
            var manifest = JSON.stringify({
                version: 2,
                generation: generation,
                chunks: chunks.length,
                updatedAt: Date.now()
            });
            cloud.setItem(FX_COLLECTION_CLOUD_MANIFEST_KEY, manifest, function(error, stored) {
                if (error || stored === false) {
                    fail(error || new Error('Cloud manifest was not stored'));
                    return;
                }
                // The new manifest is committed only after every chunk has been stored.
                // Old generations are best-effort cleanup and cannot invalidate the new snapshot.
                if (typeof cloud.getKeys === 'function' && typeof cloud.removeItems === 'function') {
                    cloud.getKeys(function(keysError, keys) {
                        if (keysError || !Array.isArray(keys)) return;
                        var stale = keys.filter(function(key) {
                            return key.indexOf(FX_COLLECTION_CLOUD_CHUNK_PREFIX) === 0 &&
                                key.indexOf(FX_COLLECTION_CLOUD_CHUNK_PREFIX + generation + '_') !== 0;
                        });
                        if (stale.length) cloud.removeItems(stale, function() {});
                    });
                }
                if (callback) callback(null, true);
                return;
            });
            return;
        }

        cloud.setItem(chunkKeys[index], chunks[index], function(error, stored) {
            if (error || stored === false) {
                fail(error || new Error('Cloud data chunk was not stored'));
                return;
            }
            index += 1;
            writeNextChunk();
        });
    }
    writeNextChunk();
}

function writeTelegramCloudSnapshot(dataStr, callback) {
    // Serialize writes so a slow older generation cannot replace the manifest
    // after a newer snapshot has already been committed.
    fxCollectionCloudWriteTail = fxCollectionCloudWriteTail.then(function() {
        return new Promise(function(resolve) {
            var completed = false;
            function finish(error, stored) {
                if (completed) return;
                completed = true;
                try {
                    if (callback) callback(error || null, stored);
                } catch (callbackError) {
                    console.warn('Telegram CloudStorage callback failed:', callbackError);
                }
                resolve();
            }
            try {
                writeTelegramCloudSnapshotNow(dataStr, finish);
            } catch (error) {
                finish(error);
            }
        });
    });
    return fxCollectionCloudWriteTail;
}

function readTelegramCloudSnapshot(callback) {
    var cloud = getTelegramCloudStorage();
    if (!cloud) {
        if (callback) callback(null, []);
        return;
    }

    function readLegacy() {
        cloud.getItem('my_tg_tracks_test', function(error, value) {
            if (error || !value) {
                if (callback) callback(error || null, []);
                return;
            }
            try {
                var parsed = JSON.parse(value);
                if (callback) callback(null, Array.isArray(parsed) ? parsed : []);
            } catch (parseError) {
                if (callback) callback(parseError, []);
            }
        });
    }

    cloud.getItem(FX_COLLECTION_CLOUD_MANIFEST_KEY, function(error, value) {
        if (error || !value) {
            readLegacy();
            return;
        }
        var manifest;
        try {
            manifest = JSON.parse(value);
            if (!manifest || manifest.version !== 2 ||
                !/^[a-z0-9_]+$/i.test(String(manifest.generation || '')) ||
                !Number.isInteger(Number(manifest.chunks)) ||
                Number(manifest.chunks) < 1 || Number(manifest.chunks) > 350) {
                readLegacy();
                return;
            }
        } catch (parseError) {
            readLegacy();
            return;
        }

        var chunks = [];
        var index = 0;
        function readNextChunk() {
            if (index >= Number(manifest.chunks)) {
                try {
                    var parsed = JSON.parse(chunks.join(''));
                    if (callback) callback(null, Array.isArray(parsed) ? parsed : []);
                } catch (parseError) {
                    if (callback) callback(parseError, []);
                }
                return;
            }
            var key = FX_COLLECTION_CLOUD_CHUNK_PREFIX + manifest.generation + '_' +
                String(index).padStart(4, '0');
            cloud.getItem(key, function(chunkError, chunkValue) {
                if (chunkError || typeof chunkValue !== 'string') {
                    if (callback) callback(chunkError || new Error('Cloud snapshot is incomplete'), []);
                    return;
                }
                chunks.push(chunkValue);
                index += 1;
                readNextChunk();
            });
        }
        readNextChunk();
    });
}

function loadCloudTracks(cb) {
    var localItems = [];
    try {
        var cached = JSON.parse(localStorage.getItem('my_tg_tracks_test') || '[]');
        if (Array.isArray(cached)) localItems = cached;
    } catch (e) {}
    savedTracks = normalizeFxSharedPersonalMediaRecords(localItems);
    if (typeof cb === 'function') cb();

    loadFxDeviceCache(function(deviceCache) {
        if (deviceCache && typeof deviceCache === 'object') {
            if (Array.isArray(deviceCache.tracks)) {
                savedTracks = normalizeFxSharedPersonalMediaRecords(
                    mergeRecordsById(savedTracks, normalizeFxSharedPersonalMediaRecords(deviceCache.tracks))
                );
            }
            if (Array.isArray(deviceCache.playlists)) {
                userPlaylists = mergeRecordsById(userPlaylists, deviceCache.playlists);
            }
            try {
                localStorage.setItem('my_tg_tracks_test', JSON.stringify(savedTracks));
                localStorage.setItem('fx_playlists', JSON.stringify(userPlaylists));
            } catch (e) {}
            refreshViewsAfterDeviceRestore();
        }
        saveFxDeviceCache();

        readTelegramCloudSnapshot(function(cloudError, remoteItems) {
            if (cloudError) console.warn('Telegram CloudStorage read failed:', cloudError);
            if (Array.isArray(remoteItems)) {
                savedTracks = normalizeFxSharedPersonalMediaRecords(
                    mergeRecordsById(savedTracks, normalizeFxSharedPersonalMediaRecords(remoteItems))
                );
                try { localStorage.setItem('my_tg_tracks_test', JSON.stringify(savedTracks)); } catch (e) {}
                saveFxDeviceCache();
                refreshViewsAfterDeviceRestore();
            }
            // PythonAnywhere backup is the cross-device source of truth.
            // Merge it after local/device/Telegram caches have been hydrated.
            syncFromBot({ silent: true, startup: true });
        });
    });
}

function saveCloudTracks() {
    savedTracks = normalizeFxSharedPersonalMediaRecords(savedTracks);
    var dataStr = JSON.stringify(savedTracks);
    try { localStorage.setItem('my_tg_tracks_test', dataStr); } catch (e) {}
    saveFxDeviceCache();
    writeTelegramCloudSnapshot(dataStr, function(error) {
        if (error) console.warn('Не удалось сохранить коллекцию в Telegram CloudStorage:', error);
    });
}


document.addEventListener('visibilitychange', function() {
    // Do not pause audio on backgrounding. Android's system media controls
    // and the Media Session API manage explicit play/pause requests.
    if (document.hidden) persistDualQueues();
    else loadTgMedia(true);
});
window.addEventListener('pageshow', function() {
    // Returning from Catalog Admin may restore the app from the back-forward cache.
    loadTgMedia(true);
});

// Keep mobile content below Telegram's own top controls in expanded/fullscreen mode.
function initializeTelegramContentSafeArea() {
    var webApp = window.Telegram && window.Telegram.WebApp;
    if (!webApp) return;

    var root = document.documentElement;
    function updateContentSafeArea() {
        var platform = String(webApp.platform || '').toLowerCase();
        var mobilePlatform = /^(ios|android)/.test(platform);
        var narrowViewport = false;
        try {
            narrowViewport = !!(window.matchMedia && window.matchMedia('(max-width: 600px)').matches);
        } catch (e) {}

        // Keep desktop layout unchanged. The width fallback covers mobile Telegram Web clients
        // whose platform identifier is reported as "web".
        if (!mobilePlatform && !narrowViewport) {
            root.style.setProperty('--fx-content-safe-top', '0px');
            return;
        }

        var topInset = 0;
        var contentInsetTop = Number(webApp.contentSafeAreaInset && webApp.contentSafeAreaInset.top);
        var deviceInsetTop = Number(webApp.safeAreaInset && webApp.safeAreaInset.top);
        if (Number.isFinite(contentInsetTop)) topInset = Math.max(topInset, contentInsetTop);
        if (Number.isFinite(deviceInsetTop)) topInset = Math.max(topInset, deviceInsetTop);

        root.style.setProperty('--fx-content-safe-top', Math.max(0, topInset) + 'px');
    }

    updateContentSafeArea();

    if (typeof webApp.onEvent === 'function') {
        ['contentSafeAreaChanged', 'safeAreaChanged', 'viewportChanged', 'fullscreenChanged'].forEach(function(eventName) {
            webApp.onEvent(eventName, updateContentSafeArea);
        });
    }
    window.addEventListener('resize', updateContentSafeArea, { passive: true });
}

// Let Telegram choose the native window frame per client platform:
// mobile clients stay fullscreen; desktop clients return to the regular Mini App window.
function initializeTelegramLaunchMode() {
    var webApp = window.Telegram && window.Telegram.WebApp;
    if (!webApp) return;

    var platform = String(webApp.platform || '').toLowerCase();
    var isMobileTelegram = platform === 'android' || platform === 'ios';
    var supportsFullscreen = typeof webApp.isVersionAtLeast === 'function' &&
        webApp.isVersionAtLeast('8.0');

    try {
        if (isMobileTelegram) {
            // On mobile, keep the Mini App expanded and request immersive fullscreen
            // only when the launch configuration did not already enable it.
            if (typeof webApp.expand === 'function') webApp.expand();
            if (supportsFullscreen && !webApp.isFullscreen &&
                typeof webApp.requestFullscreen === 'function') {
                webApp.requestFullscreen();
            }
            return;
        }

        // BotFather's Fullscreen launch mode can also reach Telegram Desktop.
        // Leave that mode immediately on non-mobile clients so Telegram restores
        // its normal centered Mini App window with the native title/close controls.
        if (supportsFullscreen && webApp.isFullscreen &&
            typeof webApp.exitFullscreen === 'function') {
            webApp.exitFullscreen();
        }
    } catch (error) {
        console.warn('Не удалось настроить режим окна Telegram Mini App:', error);
    }
}

function init() {
    initializeLanguagePreference();
    var postComposer = document.getElementById('account-post-composer');
    if (postComposer) postComposer.addEventListener('input', function() {
        var counter = document.getElementById('account-post-char-count');
        if (counter) counter.textContent = String(postComposer.value.length) + ' / 2000';
    });
    refreshCatalogAdminAccess();
    initializeMediaSessionControls();
    if (window.Telegram && Telegram.WebApp) { Telegram.WebApp.ready(); initializeTelegramContentSafeArea(); initializeTelegramLaunchMode(); }
    setTheme(localStorage.getItem('fx_theme') || 'default');
    var savedVol = localStorage.getItem('fx_vol');
if (savedVol !== null) {
    var vSlider = document.getElementById('big-vol');
    if (vSlider) vSlider.value = savedVol;
    setVolume(savedVol);
}

    document.getElementById('mini-cover').src = defaultCover;
    document.getElementById('big-cover').src = defaultCover;

    var grid = document.getElementById('vmp-playlists');
    grid.innerHTML = '';
    vmpSections.forEach(function(s) {
        var d = document.createElement('div');
        d.className = 'vmp-card';
        d.style.background = s.bg;
        d.innerHTML = '<span class="v-title">' + s.name + '</span><span class="v-sub">' + s.sub + '</span><span class="v-bg-icon">' + s.icon + '</span>';
        d.onclick = function() { selectMediaSection(s.id, s.name); };
        grid.appendChild(d);
    });

    var startTab = normalizeStartTab(localStorage.getItem('fx_start_tab') || 'home');
    updateStartButtons(startTab);
    updateLinkSvcButtons(localStorage.getItem('fx_link_svc') || 'vk');
    setMiniClose(localStorage.getItem('fx_mini_close') !== '0');
    setVolumeButtonVisible(localStorage.getItem('fx_show_volume_button') !== '0');
    setHapticsEnabled(localStorage.getItem('fx_haptics') !== '0');
    initializeFullPlayerSwipe();
    updateMediaSortMenuSelection();
    restoreLocalQueuePlayerUI();
    setTrackInfoVisible(fxShowTrackInfo);
    loadTgMedia();
    persistDualQueues();
    loadCloudTracks(function() {
        tracks = tracks = tgMediaTracks.concat(myMusic, savedTracks);
        if (!fxOpenSharedRouteFromUrl()) openConfiguredStartTab(startTab);
    });
}

// --- ПЕРЕКЛЮЧЕНИЕ ВКЛАДОК ---
function scrollAppToTop() {
    try { window.scrollTo({ top: 0, behavior: 'smooth' }); } catch (e) {
        document.documentElement.scrollTop = 0;
        document.body.scrollTop = 0;
    }
    document.documentElement.scrollTop = 0;
    document.body.scrollTop = 0;
}

function getHomeCollectionArtists() {
    var candidates = (Array.isArray(savedTracks) ? savedTracks : []).filter(function(item) {
        return item && item.type === 'note' &&
            String(item.collectionType || 'artist') === 'artist' &&
            String(item.title || '').trim();
    });
    var seen = Object.create(null);
    return candidates.filter(function(item) {
        var key = String(item.title || item.catalogArtistPublicId || '').trim().toLocaleLowerCase();
        if (!key || seen[key]) return false;
        seen[key] = true;
        return true;
    }).slice(0, 240);
}

var fxHomeArtistArtworkCache = Object.create(null);
var fxHomeArtistArtworkSaveTimer = null;

function fxNormalizeHomeArtistName(value) {
    var name = String(value || '').trim().toLowerCase();
    try {
        name = name.normalize('NFD').replace(/[\u0300-\u036f]/g, '');
    } catch (e) {}
    return name.replace(/&/g, 'and').replace(/[^a-z0-9а-яё]+/gi, '');
}

var fxCatalogArtistPhotoCache = Object.create(null);
var fxDeezerJsonpSequence = 0;

function fxLoadDeezerArtistSearch(displayName) {
    return new Promise(function(resolve, reject) {
        var callbackName = '__fxDeezerArtistCallback_' +
            Date.now().toString(36) + '_' + (++fxDeezerJsonpSequence).toString(36);
        var script = document.createElement('script');
        var settled = false;
        var timeoutId = window.setTimeout(function() {
            finish(null, new Error('DEEZER_ARTIST_SEARCH_TIMEOUT'));
        }, 12000);

        function cleanup() {
            window.clearTimeout(timeoutId);
            script.onerror = null;
            if (script.parentNode) script.parentNode.removeChild(script);
            try { delete window[callbackName]; }
            catch (e) { window[callbackName] = undefined; }
        }

        function finish(data, error) {
            if (settled) return;
            settled = true;
            cleanup();
            if (error) reject(error);
            else resolve(data || {});
        }

        window[callbackName] = function(data) {
            finish(data, null);
        };

        script.async = true;
        script.charset = 'utf-8';
        script.onerror = function() {
            finish(null, new Error('DEEZER_ARTIST_SEARCH_LOAD_FAILED'));
        };
        script.src = 'https://api.deezer.com/search/artist?q=' +
            encodeURIComponent(displayName) + '&limit=25&output=jsonp&callback=' +
            encodeURIComponent(callbackName);
        document.head.appendChild(script);
    });
}

function fxLookupCatalogArtistPhoto(artistOrName) {
    var artist = artistOrName && typeof artistOrName === 'object' ? artistOrName : { name: artistOrName };
    var displayName = String(artist.name || artist.title || '').trim();
    var key = fxNormalizeHomeArtistName(displayName);
    if (!key || key.length < 2) return Promise.resolve('');

    var cacheKey = [
        key,
        String(artist.country_code || '').trim().toUpperCase(),
        fxNormalizeHomeArtistName(artist.disambiguation || '')
    ].join('|');
    var cached = fxCatalogArtistPhotoCache[cacheKey];
    if (cached && cached.expiresAt > Date.now()) return cached.promise;

    var record = { expiresAt: Date.now() + 5 * 60 * 1000, promise: null };
    record.promise = fxLoadDeezerArtistSearch(displayName).then(function(data) {
        var candidates = (data && Array.isArray(data.data) ? data.data : []).filter(function(result) {
            var photo = String(result && (result.picture_big || result.picture_medium) || '').trim();
            return result &&
                fxNormalizeHomeArtistName(result.name) === key &&
                photo.indexOf('https://cdn-images.dzcdn.net/images/artist/') === 0;
        });
        if (!candidates.length) return '';

        // Exact artist-name match first; if Deezer has duplicate records, prefer
        // the best-established profile rather than a similarly named artist.
        candidates.sort(function(a, b) {
            return Number(b.nb_fan || 0) - Number(a.nb_fan || 0);
        });
        return String(candidates[0].picture_big || candidates[0].picture_medium || '').trim();
    }).then(function(url) {
        record.expiresAt = Date.now() + (url ? 30 : 1) * 24 * 60 * 60 * 1000;
        return url;
    }).catch(function() {
        record.expiresAt = Date.now() + 60 * 60 * 1000;
        return '';
    });
    fxCatalogArtistPhotoCache[cacheKey] = record;
    return record.promise;
}

function fxSetCatalogArtistImage(item, image, options) {
    if (!image) return;
    var opts = options || {};
    var savedUrl = String(item && item.image_url || '').trim();
    var fallbackUrl = String(opts.fallbackUrl || item && item.fallback_image_url || '').trim();
    var isHttps = function(url) { return /^https:\/\//i.test(String(url || '')); };
    var requested = false;

    function requestPortrait() {
        if (requested) return;
        requested = true;
        fxLookupCatalogArtistPhoto(item).then(function(url) {
            if (!url || !image.isConnected) return;
            image.onerror = function() {
                image.onerror = null;
                image.src = defaultCover;
            };
            image.src = url;
            image.title = 'Фото исполнителя из Deezer';
        });
    }

    function useFallbackOrPortrait() {
        if (isHttps(fallbackUrl) && image.getAttribute('src') !== fallbackUrl) {
            image.onerror = requestPortrait;
            image.src = fallbackUrl;
            return;
        }
        requestPortrait();
    }

    // An image explicitly attached to the FX artist card always wins when it loads.
    // If its host no longer serves it, try the release cover and then Deezer.
    if (isHttps(savedUrl)) {
        image.onerror = useFallbackOrPortrait;
        image.src = savedUrl;
        return;
    }

    if (isHttps(fallbackUrl)) {
        image.onerror = requestPortrait;
        image.src = fallbackUrl;
    } else {
        image.src = defaultCover;
        image.onerror = null;
    }

    if (opts.eager || typeof IntersectionObserver !== 'function') {
        requestPortrait();
        return;
    }

    var observer = new IntersectionObserver(function(entries) {
        if (!entries.some(function(entry) { return entry.isIntersecting; })) return;
        observer.disconnect();
        requestPortrait();
    }, { rootMargin: '160px' });
    observer.observe(image);
}

function fxLookupHomeArtistArtwork(artistName) {
    var displayName = String(artistName || '').trim();
    var key = fxNormalizeHomeArtistName(displayName);
    if (!key || key.length < 2) return Promise.resolve('');

    return fxLookupCatalogArtistPhoto(displayName).then(function(photoUrl) {
        if (photoUrl) return photoUrl;
        return fxLookupHomeArtistAlbumArtwork(displayName);
    });
}

function fxLookupHomeArtistAlbumArtwork(displayName) {
    var key = fxNormalizeHomeArtistName(displayName);
    var cached = fxHomeArtistArtworkCache[key];
    if (cached && cached.expiresAt > Date.now()) return cached.promise;

    var record = { expiresAt: Date.now() + 5 * 60 * 1000, promise: null };
    record.promise = fetch(
        'https://itunes.apple.com/search?term=' + encodeURIComponent(displayName) +
        '&entity=musicArtist&limit=5&country=ru'
    ).then(function(response) {
        if (!response.ok) throw new Error('ITUNES_ARTIST_SEARCH_' + response.status);
        return response.json();
    }).then(function(data) {
        var artist = (data.results || []).find(function(result) {
            return result && result.artistId && fxNormalizeHomeArtistName(result.artistName) === key;
        });
        if (!artist) return '';

        return fetch(
            'https://itunes.apple.com/lookup?id=' + encodeURIComponent(artist.artistId) +
            '&entity=album&limit=25&country=ru'
        ).then(function(response) {
            if (!response.ok) throw new Error('ITUNES_ARTIST_LOOKUP_' + response.status);
            return response.json();
        }).then(function(lookup) {
            var album = (lookup.results || []).find(function(result) {
                return result && result.wrapperType === 'collection' && result.artworkUrl100;
            });
            return album
                ? String(album.artworkUrl100).replace(/100x100bb/g, '600x600bb')
                : '';
        });
    }).then(function(url) {
        record.expiresAt = Date.now() + (url ? 7 : 0.25) * 24 * 60 * 60 * 1000;
        return url;
    }).catch(function() {
        record.expiresAt = Date.now() + 10 * 60 * 1000;
        return '';
    });
    fxHomeArtistArtworkCache[key] = record;
    return record.promise;
}

function fxSaveHomeArtistArtwork(item, imageUrl) {
    var url = String(imageUrl || '').trim();
    if (!item || url.toLowerCase().indexOf('https://') !== 0 || /\s/.test(url) || String(item.cover || '').trim() === url) return;
    item.cover = url;
    if (fxHomeArtistArtworkSaveTimer) return;
    fxHomeArtistArtworkSaveTimer = setTimeout(function() {
        fxHomeArtistArtworkSaveTimer = null;
        saveCloudTracks();
        scheduleServerBackup();
    }, 350);
}

function renderHomeFollowedArtists(items) {
    var box = document.getElementById('home-followed-artist-list');
    if (!box) return;
    box.replaceChildren();
    if (!Array.isArray(items) || !items.length) {
        var state = document.createElement('div');
        state.className = 'home-empty-state home-release-empty';
        state.innerHTML = '<div class="home-empty-icon">♫</div><div class="home-empty-copy"><div class="home-empty-title"></div><div class="home-empty-description"></div></div>';
        state.querySelector('.home-empty-title').textContent = fxLanguage === 'en'
            ? 'Your artists will appear here' : 'Здесь появятся твои исполнители';
        state.querySelector('.home-empty-description').textContent = fxLanguage === 'en'
            ? 'Add an artist card to your Collection to follow their updates.'
            : 'Добавь карточку исполнителя в Коллекцию, чтобы видеть его обновления.';
        box.appendChild(state);
        return;
    }

    var publicById = Object.create(null);
    fxHomeFollowedArtists.items.forEach(function(item) {
        if (item && item.public_id) publicById[String(item.public_id)] = item;
    });

    items.forEach(function(item) {
        var publicArtistId = String(item.catalogArtistPublicId || '').trim();
        var publicArtist = publicArtistId ? publicById[publicArtistId] : null;
        var card = document.createElement('button');
        card.type = 'button';
        card.className = 'home-artist-card' + (publicArtist ? ' is-linked' : '');
        card.setAttribute('aria-label', item.title || (fxLanguage === 'en' ? 'Artist' : 'Исполнитель'));

        var image = document.createElement('img');
        image.loading = 'lazy';
        image.alt = '';
        var savedCover = String(item.cover || '').trim();
        var hasSavedCover = !!savedCover && savedCover !== defaultCover && savedCover.indexOf('data:image/svg+xml') !== 0;
        var imageCandidates = [];
        function addImageCandidate(value) {
            var url = String(value || '').trim();
            if (url.toLowerCase().indexOf('https://') !== 0 || /\s/.test(url) || imageCandidates.indexOf(url) !== -1) return;
            imageCandidates.push(url);
        }
        if (hasSavedCover) addImageCandidate(savedCover);
        if (publicArtist) {
            addImageCandidate(publicArtist.image_url);
            addImageCandidate(publicArtist.fallback_image_url);
        }
        var imageCandidateIndex = 0;
        var internetArtworkRequested = false;
        var savedCoverFailed = false;
        var showingDefaultImage = false;
        var activeImageCandidate = '';

        function showDefaultArtistImage() {
            showingDefaultImage = true;
            activeImageCandidate = '';
            image.src = defaultCover;
        }

        function tryNextArtistImage() {
            if (imageCandidateIndex < imageCandidates.length) {
                showingDefaultImage = false;
                activeImageCandidate = imageCandidates[imageCandidateIndex++];
                image.src = activeImageCandidate;
                return;
            }
            if (internetArtworkRequested) {
                showDefaultArtistImage();
                return;
            }
            internetArtworkRequested = true;
            showDefaultArtistImage();
            var searchName = String((publicArtist && publicArtist.name) || item.title || '').trim();

            function loadInternetArtistArtwork() {
                fxLookupHomeArtistArtwork(searchName).then(function(url) {
                    if (!url) {
                        showDefaultArtistImage();
                        return;
                    }
                    addImageCandidate(url);
                    if (imageCandidateIndex < imageCandidates.length) {
                        tryNextArtistImage();
                    } else {
                        showDefaultArtistImage();
                    }
                }).catch(function() {
                    showDefaultArtistImage();
                });
            }

            // Only request remote artwork when this card is near the visible area.
            if (typeof IntersectionObserver === 'function') {
                var artworkObserver = new IntersectionObserver(function(entries) {
                    if (!entries.some(function(entry) { return entry.isIntersecting; })) return;
                    artworkObserver.disconnect();
                    loadInternetArtistArtwork();
                }, { rootMargin: '140px' });
                artworkObserver.observe(image);
            } else {
                loadInternetArtistArtwork();
            }
        }

        image.onerror = function() {
            if (showingDefaultImage) return;
            if (activeImageCandidate && activeImageCandidate === savedCover) savedCoverFailed = true;
            tryNextArtistImage();
        };
        image.onload = function() {
            if (!activeImageCandidate) return;
            if (!hasSavedCover || savedCoverFailed) {
                fxSaveHomeArtistArtwork(item, activeImageCandidate);
            }
        };
        tryNextArtistImage();

        var name = document.createElement('span');
        name.className = 'home-artist-card-name';
        name.textContent = item.title || (fxLanguage === 'en' ? 'Artist' : 'Исполнитель');
        var type = document.createElement('span');
        type.className = 'home-artist-card-type';
        type.textContent = publicArtist
            ? (fxLanguage === 'en' ? 'FX artist' : 'Карточка FX')
            : (fxLanguage === 'en' ? 'Collection' : 'Коллекция');

        card.append(image, name, type);
        card.addEventListener('click', function() {
            if (publicArtistId) {
                openHomeCatalogArtist(publicArtistId);
            } else {
                openReleaseDetails(item.id);
            }
        });
        box.appendChild(card);
    });
}

function renderHomeFollowedReleases(items, options) {
    var box = document.getElementById('home-followed-release-list');
    if (!box) return;
    box.replaceChildren();
    var opts = options || {};
    var seen = Object.create(null);
    var flat = [];
    (Array.isArray(items) ? items : []).forEach(function(artist) {
        (artist.latest_releases || []).forEach(function(release) {
            if (!release || !release.public_id || seen[release.public_id]) return;
            seen[release.public_id] = true;
            flat.push(release);
        });
    });
    flat.sort(function(a,b) {
        return String(b.release_date || '').localeCompare(String(a.release_date || ''));
    });

    if (opts.error || opts.noArtists || !items.length || !flat.length) {
        var title = '';
        var description = '';
        if (opts.error === 'auth_required') {
            title = fxLanguage === 'en' ? 'Open FX inside Telegram' : 'Открой FX внутри Telegram';
            description = fxLanguage === 'en'
                ? 'Sign in through the Telegram Mini App to load your personal updates.'
                : 'Открой мини-приложение через Telegram, чтобы загрузить персональные обновления.';
        } else if (opts.error) {
            title = fxLanguage === 'en' ? 'Could not load artist updates' : 'Не удалось загрузить обновления';
            description = fxLanguage === 'en'
                ? 'The FX catalog could not be reached. Try again.'
                : 'Не удалось связаться с каталогом FX. Попробуй ещё раз.';
        } else if (opts.noArtists) {
            title = fxLanguage === 'en' ? 'Add artists to your Collection' : 'Добавь исполнителей в Коллекцию';
            description = fxLanguage === 'en'
                ? 'Their public releases will appear here.'
                : 'Их новые релизы будут появляться здесь.';
        } else if (!items.length) {
            title = fxLanguage === 'en' ? 'No linked public artist cards yet' : 'Публичные карточки пока не связаны';
            description = fxLanguage === 'en'
                ? 'Your Collection stays intact. FX will show updates when an exact public artist match is available.'
                : 'Коллекция остаётся без изменений. Обновления появятся, когда FX найдёт точное совпадение исполнителя.';
        } else {
            title = fxLanguage === 'en' ? 'No published releases yet' : 'Пока нет опубликованных релизов';
            description = fxLanguage === 'en'
                ? 'New verified releases from these artists will appear here.'
                : 'Здесь появятся новые проверенные релизы этих исполнителей.';
        }

        var state = document.createElement('div');
        state.className = 'home-empty-state home-release-empty';
        state.innerHTML = '<div class="home-empty-icon">♫</div><div class="home-empty-copy"><div class="home-empty-title"></div><div class="home-empty-description"></div></div>';
        state.querySelector('.home-empty-title').textContent = title;
        state.querySelector('.home-empty-description').textContent = description;
        box.appendChild(state);

        if (opts.error && opts.error !== 'auth_required') {
            var retry = document.createElement('button');
            retry.type = 'button';
            retry.className = 'home-shortcut';
            retry.style.flex = '0 0 auto';
            retry.textContent = fxLanguage === 'en' ? 'Try again' : 'Повторить';
            retry.addEventListener('click', function() { loadHomeFollowedArtists(true); });
            box.appendChild(retry);
        }
        return;
    }

    renderHomeReleases(flat.slice(0, 16), 'home-followed-release-list');
}

function loadHomeFollowedArtists(forceRefresh) {
    var collectionArtists = getHomeCollectionArtists();
    var names = collectionArtists.map(function(item) { return String(item.title || '').trim(); });
    var ids = collectionArtists.map(function(item) { return String(item.catalogArtistPublicId || '').trim(); }).filter(Boolean);
    var signature = JSON.stringify({ names: names, ids: ids });
    var now = Date.now();

    renderHomeFollowedArtists(collectionArtists);
    if (!collectionArtists.length) {
        fxHomeFollowedArtists.items = [];
        fxHomeFollowedArtists.releases = [];
        fxHomeFollowedArtists.signature = signature;
        fxHomeFollowedArtists.loadedAt = now;
        renderHomeFollowedReleases([], { noArtists: true });
        return;
    }
    if (fxHomeFollowedArtists.loading) return;
    if (!forceRefresh && fxHomeFollowedArtists.signature === signature &&
        fxHomeFollowedArtists.loadedAt && now - fxHomeFollowedArtists.loadedAt < 60000) {
        renderHomeFollowedArtists(collectionArtists);
        renderHomeFollowedReleases(fxHomeFollowedArtists.items);
        return;
    }
    if (!SYNC_URL || !window.Telegram || !Telegram.WebApp || !Telegram.WebApp.initData) {
        renderHomeFollowedReleases([], { error: 'auth_required' });
        return;
    }

    fxHomeFollowedArtists.loading = true;
    var serverBase = SYNC_URL.charAt(SYNC_URL.length - 1) === '/'
        ? SYNC_URL.slice(0, -1) : SYNC_URL;
    fetch(serverBase + '/api/catalog/collection-artists', {
        method: 'POST',
        headers: telegramAuthHeaders({ 'Content-Type': 'application/json' }),
        body: JSON.stringify({ names: names, public_ids: ids }),
        cache: 'no-store'
    }).then(function(response) {
        return response.json().catch(function() { return {}; }).then(function(result) {
            if (!response.ok || !result || result.status !== 'ok' || !Array.isArray(result.items)) {
                throw new Error((result && result.message) || ('HTTP ' + response.status));
            }
            return result.items;
        });
    }).then(function(publicArtists) {
        fxHomeFollowedArtists.items = publicArtists;
        fxHomeFollowedArtists.signature = signature;
        fxHomeFollowedArtists.loadedAt = Date.now();
        fxHomeFollowedArtists.error = '';

        var byName = Object.create(null);
        var byId = Object.create(null);
        publicArtists.forEach(function(artist) {
            (artist.matched_names || []).forEach(function(name) {
                var key = String(name).trim().toLocaleLowerCase();
                if (!byName[key]) byName[key] = [];
                byName[key].push(artist);
            });
            (artist.matched_public_ids || []).forEach(function(id) { byId[String(id)] = artist; });
        });

        var changed = false;
        var selectedPublicArtists = Object.create(null);
        collectionArtists.forEach(function(item) {
            var id = String(item.catalogArtistPublicId || '').trim();
            var matches = id ? (byId[id] ? [byId[id]] : []) :
                (byName[String(item.title || '').trim().toLocaleLowerCase()] || []);
            // Do not guess when one Collection name matches multiple public artists.
            if (matches.length === 1) {
                var match = matches[0];
                selectedPublicArtists[String(match.public_id)] = match;
                if (item.catalogArtistPublicId !== match.public_id) {
                    item.catalogArtistPublicId = match.public_id;
                    changed = true;
                }
                var savedCover = String(item.cover || '').trim();
                var hasSavedCover = !!savedCover && savedCover !== defaultCover && savedCover.indexOf('data:image/svg+xml') !== 0;
                if (!hasSavedCover && match.image_url) {
                    item.cover = match.image_url;
                    changed = true;
                }
            }
        });
        if (changed) {
            saveCloudTracks();
            scheduleServerBackup();
        }
        fxHomeFollowedArtists.signature = JSON.stringify({
            names: collectionArtists.map(function(item) { return String(item.title || '').trim(); }),
            ids: collectionArtists.map(function(item) { return String(item.catalogArtistPublicId || '').trim(); })
        });
        renderHomeFollowedArtists(collectionArtists);
        renderHomeFollowedReleases(Object.keys(selectedPublicArtists).map(function(id) {
            return selectedPublicArtists[id];
        }));
    }).catch(function(error) {
        fxHomeFollowedArtists.error = String(error && error.message ? error.message : error);
        renderHomeFollowedReleases([], { error: fxHomeFollowedArtists.error });
    }).finally(function() {
        fxHomeFollowedArtists.loading = false;
    });
}

function openHomeCatalogArtist(publicId) {
    if (!publicId) return;
    fxCatalogReturnTab = 'home';
    fxCatalogReturnHomeView = fxHomeDirectoryView;
    switchTab('media', { skipMediaRefresh: true });
    openFxCatalogArtist(publicId);
}


function getHomeYouTubeChannels() {
    var seen = Object.create(null);
    return (Array.isArray(savedTracks) ? savedTracks : []).filter(function(item) {
        if (!item || item.type !== 'note' || item.collectionType !== 'youtube_channel') return false;
        var id = String(item.youtubeChannelId || '').trim();
        if (!/^UC[A-Za-z0-9_-]{22}$/.test(id) || seen[id]) return false;
        seen[id] = true;
        return true;
    }).slice(0, 20);
}

function findYouTubeVideoCollectionItem(videoId) {
    var id = String(videoId || '').trim();
    if (!id) return null;
    return savedTracks.find(function(item) {
        return item && item.type === 'note' &&
            item.collectionType === 'youtube_video' &&
            String(item.youtubeVideoId || '') === id;
    }) || null;
}

function updateHomeYouTubeSaveButton(button, video) {
    if (!button) return;
    var videoId = String(video && video.video_id || '').trim();
    var saved = !!findYouTubeVideoCollectionItem(videoId);
    button.classList.toggle('saved', saved);
    button.setAttribute('aria-pressed', saved ? 'true' : 'false');
    button.setAttribute('aria-label', saved
        ? (fxLanguage === 'en' ? 'Saved in Collection' : 'Уже в Коллекции')
        : (fxLanguage === 'en' ? 'Add to Collection' : 'Добавить в Коллекцию'));
    button.title = saved
        ? (fxLanguage === 'en' ? 'Saved in Collection' : 'Уже в Коллекции')
        : (fxLanguage === 'en' ? 'Add to Collection' : 'Добавить в Коллекцию');
    button.innerHTML = '<svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M4 5.5h5v13H4zM10 3.5h5v15h-5zM16 7h4v11h-4z"/><path d="M2.5 20.5h19"/></svg>';
}

function saveYouTubeVideoToCollection(video) {
    if (!video || !/^[A-Za-z0-9_-]{11}$/.test(String(video.video_id || ''))) return null;
    var videoId = String(video.video_id);
    var existing = findYouTubeVideoCollectionItem(videoId);
    if (existing) return existing;

    var now = Date.now();
    var videoUrl = String(video.video_url || ('https://www.youtube.com/watch?v=' + videoId));
    if (!/^https:\/\/www\.youtube\.com\/watch\?v=[A-Za-z0-9_-]{11}$/.test(videoUrl)) {
        videoUrl = 'https://www.youtube.com/watch?v=' + videoId;
    }
    var item = {
        id: 'youtube_video_' + videoId,
        type: 'note',
        collectionType: 'youtube_video',
        title: String(video.title || (fxLanguage === 'en' ? 'YouTube video' : 'Видео YouTube')).slice(0, 300),
        status: 'plan',
        score: '',
        artist: String(video.channel_title || 'YouTube').slice(0, 200),
        pl: 'notes',
        url: videoUrl,
        sources: [{ url: videoUrl, provider: 'youtube' }],
        cover: String(video.thumbnail_url || ''),
        review: String(video.description || '').slice(0, 500),
        sourceProvider: 'youtube',
        visibility: 'private',
        youtubeVideoId: videoId,
        youtubeChannelId: String(video.channel_id || ''),
        youtubeChannelTitle: String(video.channel_title || 'YouTube').slice(0, 200),
        youtubeVideoDescription: String(video.description || '').slice(0, 500),
        youtubeVideoPublishedAt: String(video.published_at || '').slice(0, 40),
        createdAt: now,
        updatedAt: now
    };

    savedTracks.unshift(item);
    saveCloudTracks();
    scheduleServerBackup();
    tracks = tgMediaTracks.concat(myMusic, savedTracks);
    renderCollectionCategoryCards();
    return item;
}


function createFxYouTubeVideoCard(video, options) {
    var opts = options || {};
    var card = document.createElement('article');
    card.className = 'home-video-card' +
        (opts.directory ? ' youtube-directory-video-card' : '') +
        (opts.recommended ? ' fx-recommended-video-card' : '');

    var videoId = String(video && video.video_id || '');
    var videoUrl = String(video && video.video_url ||
        ('https://www.youtube.com/watch?v=' + encodeURIComponent(videoId)));

    var imageLink = document.createElement('a');
    imageLink.className = 'home-video-card-link';
    imageLink.href = videoUrl;
    imageLink.target = '_blank';
    imageLink.rel = 'noopener noreferrer';

    var image = document.createElement('img');
    image.loading = 'lazy';
    image.alt = '';
    image.src = video.thumbnail_url || defaultCover;
    image.onerror = function() { this.onerror = null; this.src = defaultCover; };
    imageLink.appendChild(image);

    if (opts.recommended) {
        var badge = document.createElement('span');
        badge.className = 'fx-recommended-video-badge';
        badge.textContent = fxLanguage === 'en' ? 'FX recommends' : 'FX советует';
        imageLink.appendChild(badge);
    }

    var infoRow = document.createElement('div');
    infoRow.className = 'home-video-card-info-row';

    var infoLink = document.createElement('a');
    infoLink.className = 'home-video-card-info-link';
    infoLink.href = videoUrl;
    infoLink.target = '_blank';
    infoLink.rel = 'noopener noreferrer';

    var title = document.createElement('span');
    title.className = 'home-video-card-title';
    title.textContent = video.title || (fxLanguage === 'en' ? 'YouTube video' : 'Видео YouTube');
    title.title = title.textContent;

    var meta = document.createElement('span');
    meta.className = 'home-video-card-meta';
    var dateLabel = '';
    if (video.published_at) {
        var parsedDate = new Date(video.published_at);
        if (!isNaN(parsedDate.getTime())) {
            dateLabel = parsedDate.toLocaleDateString(fxLanguage === 'en' ? 'en' : 'ru', {
                day: 'numeric', month: 'short'
            });
        }
    }
    meta.textContent = [video.channel_title, dateLabel].filter(Boolean).join(' · ');
    infoLink.append(title, meta);
    infoRow.appendChild(infoLink);

    var saveButton = document.createElement('button');
    saveButton.type = 'button';
    saveButton.className = 'home-video-save';
    saveButton.addEventListener('click', function(event) {
        event.preventDefault();
        event.stopPropagation();
        saveYouTubeVideoToCollection(video);
        updateHomeYouTubeSaveButton(saveButton, video);
    });
    updateHomeYouTubeSaveButton(saveButton, video);
    infoRow.appendChild(saveButton);

    if (opts.allowRemove && fxIsCatalogAdmin) {
        var removeButton = document.createElement('button');
        removeButton.type = 'button';
        removeButton.className = 'fx-recommendation-remove';
        removeButton.textContent = '×';
        removeButton.title = fxLanguage === 'en' ? 'Remove from FX recommends' : 'Убрать из FX советует';
        removeButton.setAttribute('aria-label', removeButton.title);
        removeButton.addEventListener('click', function(event) {
            event.preventDefault();
            event.stopPropagation();
            deleteFxRecommendedVideo(video);
        });
        infoRow.appendChild(removeButton);
    }

    card.append(imageLink, infoRow);
    if (opts.recommended && video.curator_note) {
        var note = document.createElement('div');
        note.className = 'fx-recommendation-note';
        note.textContent = String(video.curator_note).slice(0, 500);
        card.appendChild(note);
    }
    return card;
}


function fxYoutubeApiRequest(path, options) {
    if (!SYNC_URL) return Promise.reject(new Error('Не настроен адрес сервера FX.'));
    var requestOptions = Object.assign({ method: 'GET', cache: 'no-store' }, options || {});
    requestOptions.headers = telegramAuthHeaders(
        Object.assign({}, requestOptions.headers || {})
    );
    return fetch(SYNC_URL.replace(/\/$/, '') + path, requestOptions).then(function(response) {
        return response.json().catch(function() { return {}; }).then(function(result) {
            if (!response.ok || !result || result.status !== 'ok') {
                var error = new Error((result && result.message) || ('HTTP ' + response.status));
                error.code = result && result.code ? result.code : '';
                throw error;
            }
            return result;
        });
    });
}

function loadHomeFxRecommendations(forceRefresh) {
    var now = Date.now();
    if (fxHomeFxRecommendations.loading) return;
    if (!forceRefresh && fxHomeFxRecommendations.loadedAt &&
        now - fxHomeFxRecommendations.loadedAt < 300000) {
        renderHomeFxRecommendations();
        return;
    }
    fxHomeFxRecommendations.loading = true;
    fxHomeFxRecommendations.error = '';
    fxYoutubeApiRequest('/api/youtube/recommended-videos').then(function(result) {
        fxHomeFxRecommendations.items = Array.isArray(result.items) ? result.items : [];
        fxHomeFxRecommendations.loadedAt = Date.now();
        fxHomeFxRecommendations.error = '';
        renderHomeFxRecommendations();
        if (fxYouTubeDirectory.view === 'detail') renderYoutubeDirectoryDetail();
    }).catch(function(error) {
        fxHomeFxRecommendations.error = String(error && (error.code || error.message) || error);
        renderHomeFxRecommendations();
    }).finally(function() {
        fxHomeFxRecommendations.loading = false;
    });
}

function renderHomeFxRecommendations() {
    var box = document.getElementById('home-fx-recommendations-list');
    var addButton = document.getElementById('home-fx-recommendation-add');
    if (!box) return;
    if (addButton) addButton.style.display = fxIsCatalogAdmin ? 'inline-flex' : 'none';
    box.replaceChildren();

    var items = Array.isArray(fxHomeFxRecommendations.items)
        ? fxHomeFxRecommendations.items : [];
    if (fxHomeFxRecommendations.loading && !items.length) {
        var loading = document.createElement('div');
        loading.className = 'home-empty-state';
        loading.textContent = fxLanguage === 'en' ? 'Loading FX picks…' : 'Загружаем рекомендации FX…';
        box.appendChild(loading);
        return;
    }
    if (fxHomeFxRecommendations.error && !items.length) {
        var error = document.createElement('div');
        error.className = 'home-empty-state';
        error.textContent = fxLanguage === 'en'
            ? 'FX recommendations are temporarily unavailable.'
            : 'Раздел «FX советует» временно недоступен.';
        box.appendChild(error);
        return;
    }
    if (!items.length) {
        var empty = document.createElement('div');
        empty.className = 'home-empty-state';
        empty.innerHTML = '<div class="home-empty-icon">✦</div><div class="home-empty-copy"><div class="home-empty-title">' +
            (fxLanguage === 'en' ? 'No recommendations yet' : 'Пока нет рекомендаций') +
            '</div><div class="home-empty-description">' +
            (fxLanguage === 'en' ? 'Videos selected by FX will appear here.' : 'Здесь будут видео, которые рекомендует FX.') +
            '</div></div>';
        box.appendChild(empty);
        return;
    }
    items.forEach(function(video) {
        box.appendChild(createFxYouTubeVideoCard(video, { recommended: true, allowRemove: true }));
    });
}

function openFxRecommendationForm() {
    if (!fxIsCatalogAdmin) return;
    var host = document.getElementById('home-fx-recommendation-form');
    if (!host) return;
    host.replaceChildren();
    host.style.display = 'block';

    var form = document.createElement('form');
    form.className = 'fx-recommendation-form';
    form.addEventListener('submit', function(event) {
        event.preventDefault();
        var url = String(input.value || '').trim();
        var note = String(noteInput.value || '').trim();
        if (!url) return;
        submit.disabled = true;
        error.textContent = '';
        submit.textContent = fxLanguage === 'en' ? 'Adding…' : 'Добавляем…';
        fxYoutubeApiRequest('/api/youtube/admin/recommended-videos', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ url: url, curator_note: note })
        }).then(function() {
            host.style.display = 'none';
            host.replaceChildren();
            fxHomeFxRecommendations.loadedAt = 0;
            loadHomeFxRecommendations(true);
        }).catch(function(err) {
            error.textContent = String(err && err.message || err);
            submit.disabled = false;
            submit.textContent = fxLanguage === 'en' ? 'Add to FX recommends' : 'Добавить в FX советует';
        });
    });

    var label = document.createElement('label');
    label.textContent = fxLanguage === 'en' ? 'YouTube video link' : 'Ссылка на видео YouTube';
    var input = document.createElement('input');
    input.type = 'url';
    input.required = true;
    input.placeholder = 'https://www.youtube.com/watch?v=…';
    label.appendChild(input);

    var noteLabel = document.createElement('label');
    noteLabel.textContent = fxLanguage === 'en' ? 'FX note (optional)' : 'Комментарий FX (необязательно)';
    var noteInput = document.createElement('textarea');
    noteInput.maxLength = 500;
    noteInput.placeholder = fxLanguage === 'en' ? 'Why do you recommend this video?' : 'Короткий комментарий к рекомендации';
    noteLabel.appendChild(noteInput);

    var error = document.createElement('div');
    error.className = 'fx-recommendation-form-error';
    error.setAttribute('role', 'alert');

    var actions = document.createElement('div');
    actions.className = 'fx-recommendation-form-actions';
    var cancel = document.createElement('button');
    cancel.type = 'button';
    cancel.textContent = fxLanguage === 'en' ? 'Cancel' : 'Отмена';
    cancel.addEventListener('click', function() {
        host.style.display = 'none';
        host.replaceChildren();
    });
    var submit = document.createElement('button');
    submit.type = 'submit';
    submit.className = 'primary';
    submit.textContent = fxLanguage === 'en' ? 'Add to FX recommends' : 'Добавить в FX советует';
    actions.append(cancel, submit);
    form.append(label, noteLabel, error, actions);
    host.appendChild(form);
}

function deleteFxRecommendedVideo(video) {
    var videoId = String(video && video.video_id || '');
    if (!fxIsCatalogAdmin || !/^[A-Za-z0-9_-]{11}$/.test(videoId)) return;
    var question = fxLanguage === 'en'
        ? 'Remove this video from FX recommends?'
        : 'Убрать это видео из раздела «FX советует»?';
    if (!window.confirm(question)) return;
    fxYoutubeApiRequest('/api/youtube/admin/recommended-videos/' + encodeURIComponent(videoId), {
        method: 'DELETE'
    }).then(function() {
        fxHomeFxRecommendations.loadedAt = 0;
        loadHomeFxRecommendations(true);
    }).catch(function(error) {
        alert(String(error && error.message || error));
    });
}


function fxYoutubeChannelId(channel) {
    return String(channel && (channel.channel_id || channel.youtubeChannelId) || '').trim();
}

function findYouTubeChannelCollectionItem(channelId) {
    var id = String(channelId || '').trim();
    if (!id) return null;
    return savedTracks.find(function(item) {
        return item && item.type === 'note' &&
            item.collectionType === 'youtube_channel' &&
            String(item.youtubeChannelId || '') === id;
    }) || null;
}

function saveYouTubeChannelToCollection(channel) {
    var channelId = fxYoutubeChannelId(channel);
    if (!/^UC[A-Za-z0-9_-]{22}$/.test(channelId)) return null;
    var existing = findYouTubeChannelCollectionItem(channelId);
    if (existing) return existing;

    var count = getHomeYouTubeChannels().length;
    if (count >= 20) {
        alert(fxLanguage === 'en'
            ? 'You can follow up to 20 YouTube channels in the current version.'
            : 'В текущей версии можно отслеживать не более 20 YouTube-каналов.');
        return null;
    }

    var now = Date.now();
    var channelUrl = String(channel.channel_url || '');
    if (!/^https:\/\/www\.youtube\.com\/channel\/UC[A-Za-z0-9_-]{22}$/i.test(channelUrl)) {
        channelUrl = 'https://www.youtube.com/channel/' + channelId;
    }
    var item = {
        id: 'youtube_channel_' + channelId,
        type: 'note',
        collectionType: 'youtube_channel',
        title: String(channel.title || channel.youtube_title || channelId).slice(0, 200),
        status: 'follow',
        score: '',
        artist: '',
        pl: 'notes',
        url: channelUrl,
        sources: [{ url: channelUrl, provider: 'youtube' }],
        cover: String(channel.image_url || ''),
        review: '',
        sourceProvider: 'youtube',
        visibility: 'private',
        youtubeChannelId: channelId,
        youtubeHandle: String(channel.handle || ''),
        youtubeDescription: String(channel.youtube_description || '').slice(0, 1000),
        createdAt: now,
        updatedAt: now
    };

    savedTracks.unshift(item);
    saveCloudTracks();
    scheduleServerBackup();
    tracks = tgMediaTracks.concat(myMusic, savedTracks);
    renderCollectionCategoryCards();
    renderHomeYouTubeChannelStrip();
    loadHomeYouTubeVideos(true);
    return item;
}

function updateYoutubeDirectoryCollectionButton(button, channel) {
    if (!button) return;
    var channelId = fxYoutubeChannelId(channel);
    var saved = !!findYouTubeChannelCollectionItem(channelId);
    button.classList.toggle('added', saved);
    button.textContent = saved
        ? (fxLanguage === 'en' ? '✓ In Collection' : '✓ В Коллекции')
        : (fxLanguage === 'en' ? '＋ Add to Collection' : '＋ Добавить в Коллекцию');
    button.disabled = saved;
    button.setAttribute('aria-pressed', saved ? 'true' : 'false');
}

function renderHomeYouTubeChannelStrip() {
    var strip = document.getElementById('home-video-channel-strip');
    if (!strip) return;
    strip.replaceChildren();

    var featured = Array.isArray(fxHomeYouTubeFeatured.items)
        ? fxHomeYouTubeFeatured.items : [];
    var saved = getHomeYouTubeChannels();
    var merged = [];
    var seen = Object.create(null);

    saved.forEach(function(savedItem) {
        var id = fxYoutubeChannelId(savedItem);
        if (!id || seen[id]) return;
        seen[id] = true;
        var curated = featured.find(function(item) {
            return fxYoutubeChannelId(item) === id;
        });
        merged.push(curated ? Object.assign({}, curated, { is_followed: true }) : {
            channel_id: id,
            title: savedItem.title || id,
            image_url: savedItem.cover || '',
            channel_url: savedItem.url || ('https://www.youtube.com/channel/' + id),
            is_followed: true,
            is_featured: false
        });
    });

    featured.forEach(function(item) {
        var id = fxYoutubeChannelId(item);
        if (!id || seen[id]) return;
        seen[id] = true;
        merged.push(Object.assign({}, item, { is_followed: false }));
    });

    merged.slice(0, 9).forEach(function(channel) {
        var id = fxYoutubeChannelId(channel);
        var button = document.createElement('button');
        button.type = 'button';
        button.className = 'home-video-channel-circle' + (channel.is_followed ? ' is-followed' : '');
        button.setAttribute('aria-label', channel.title || 'YouTube channel');

        var avatarWrap = document.createElement('span');
        avatarWrap.className = 'home-video-channel-avatar';
        var image = document.createElement('img');
        image.loading = 'lazy';
        image.alt = '';
        image.src = channel.image_url || defaultCover;
        image.onerror = function() { this.onerror = null; this.src = defaultCover; };
        avatarWrap.appendChild(image);
        if (channel.is_followed) {
            var check = document.createElement('span');
            check.className = 'home-video-channel-check';
            check.textContent = '✓';
            avatarWrap.appendChild(check);
        }

        var label = document.createElement('span');
        label.className = 'home-video-channel-name';
        label.textContent = channel.title || 'YouTube';
        button.append(avatarWrap, label);
        button.addEventListener('click', function() {
            if (id) openYoutubeDirectoryDetail(id, channel);
        });
        strip.appendChild(button);
    });

}

function loadHomeYouTubeFeaturedChannels(forceRefresh) {
    var now = Date.now();
    if (fxHomeYouTubeFeatured.loading) return;
    if (!forceRefresh && fxHomeYouTubeFeatured.loadedAt &&
        now - fxHomeYouTubeFeatured.loadedAt < 300000) {
        renderHomeYouTubeChannelStrip();
        return;
    }
    if (!SYNC_URL || !window.Telegram || !Telegram.WebApp || !Telegram.WebApp.initData) {
        fxHomeYouTubeFeatured.error = 'auth_required';
        renderHomeYouTubeChannelStrip();
        return;
    }

    fxHomeYouTubeFeatured.loading = true;
    if (document.getElementById('youtube-directory-overlay') &&
        document.getElementById('youtube-directory-overlay').style.display === 'flex') {
        renderYoutubeDirectoryList();
    }
    fxYoutubeApiRequest('/api/youtube/featured-channels').then(function(result) {
        fxHomeYouTubeFeatured.items = Array.isArray(result.items) ? result.items : [];
        fxHomeYouTubeFeatured.loadedAt = Date.now();
        fxHomeYouTubeFeatured.error = '';
        renderHomeYouTubeChannelStrip();
        if (fxYouTubeDirectory.view === 'list' &&
            document.getElementById('youtube-directory-overlay') &&
            document.getElementById('youtube-directory-overlay').style.display === 'flex') {
            renderYoutubeDirectoryList();
        }
    }).catch(function(error) {
        fxHomeYouTubeFeatured.error = String(error && (error.code || error.message) || error);
        renderHomeYouTubeChannelStrip();
        var directoryOverlay = document.getElementById('youtube-directory-overlay');
        if (directoryOverlay && directoryOverlay.style.display === 'flex' &&
            fxYouTubeDirectory.view === 'list') {
            renderYoutubeDirectoryList();
        }
    }).finally(function() {
        fxHomeYouTubeFeatured.loading = false;
    });
}

function openHomeYouTubeChannels() {
    var overlay = document.getElementById('youtube-directory-overlay');
    if (!overlay) return;
    refreshCatalogAdminAccess();
    fxYouTubeDirectory.view = 'list';
    fxYouTubeDirectory.channelId = '';
    fxYouTubeDirectory.item = null;
    fxYouTubeDirectory.videos = [];
    overlay.style.display = 'flex';
    renderYoutubeDirectoryList();
    syncTelegramPlayerBackButton();
    loadHomeYouTubeFeaturedChannels(false);
}

function closeYoutubeDirectory() {
    var overlay = document.getElementById('youtube-directory-overlay');
    if (overlay) overlay.style.display = 'none';
    fxYouTubeDirectory.view = 'list';
    fxYouTubeDirectory.formMode = '';
    fxYouTubeDirectory.pageRequestId += 1;
    syncTelegramPlayerBackButton();
}

function youtubeDirectoryBack() {
    if (fxYouTubeDirectory.view === 'form') {
        fxYouTubeDirectory.view = fxYouTubeDirectory.formReturnView || 'list';
        renderYoutubeDirectory();
        syncTelegramPlayerBackButton();
        return;
    }
    if (fxYouTubeDirectory.view === 'detail') {
        fxYouTubeDirectory.view = 'list';
        fxYouTubeDirectory.channelId = '';
        fxYouTubeDirectory.item = null;
        fxYouTubeDirectory.videos = [];
        renderYoutubeDirectoryList();
        syncTelegramPlayerBackButton();
        return;
    }
    closeYoutubeDirectory();
}

function renderYoutubeDirectory() {
    var title = document.getElementById('youtube-directory-title');
    var add = document.getElementById('youtube-directory-add-channel');
    if (title) {
        title.textContent = fxYouTubeDirectory.view === 'detail'
            ? ((fxYouTubeDirectory.item && fxYouTubeDirectory.item.title) || (fxLanguage === 'en' ? 'Channel' : 'Канал'))
            : (fxYouTubeDirectory.view === 'form'
                ? (fxYouTubeDirectory.formMode === 'add'
                    ? (fxLanguage === 'en' ? 'Add a mix channel' : 'Добавить микс-канал')
                    : (fxLanguage === 'en' ? 'Edit channel card' : 'Редактировать карточку'))
                : (fxLanguage === 'en' ? 'All channels' : 'Все каналы'));
    }
    if (add) {
        add.style.display = fxIsCatalogAdmin && fxYouTubeDirectory.view === 'list' ? '' : 'none';
        add.textContent = fxLanguage === 'en' ? '+ Channel' : '＋ Канал';
    }
}

function renderYoutubeDirectoryList() {
    fxYouTubeDirectory.view = 'list';
    renderYoutubeDirectory();
    var content = document.getElementById('youtube-directory-content');
    if (!content) return;
    content.replaceChildren();

    var items = Array.isArray(fxHomeYouTubeFeatured.items) ? fxHomeYouTubeFeatured.items : [];
    if (fxHomeYouTubeFeatured.loading && !items.length) {
        var loading = document.createElement('div');
        loading.className = 'youtube-directory-empty';
        loading.textContent = fxLanguage === 'en' ? 'Loading the mix channels…' : 'Загружаем музыкальные микс-каналы…';
        content.appendChild(loading);
        return;
    }
    if (fxHomeYouTubeFeatured.error && !items.length) {
        var failed = document.createElement('div');
        failed.className = 'youtube-directory-empty';
        failed.textContent = fxLanguage === 'en'
            ? 'Could not load the mix channel directory. Try again.'
            : 'Не удалось загрузить список микс-каналов. Попробуй обновить.';
        var retry = document.createElement('button');
        retry.type = 'button';
        retry.className = 'youtube-directory-add';
        retry.textContent = fxLanguage === 'en' ? 'Try again' : 'Повторить';
        retry.addEventListener('click', function() { loadHomeYouTubeFeaturedChannels(true); });
        content.append(failed, retry);
        return;
    }
    if (!items.length) {
        var empty = document.createElement('div');
        empty.className = 'youtube-directory-empty';
        empty.textContent = fxLanguage === 'en'
            ? 'The curated list is empty for now.'
            : 'Общий список пока пуст. Новые микс-каналы будут появляться здесь.';
        content.appendChild(empty);
        return;
    }

    var grid = document.createElement('div');
    grid.className = 'youtube-directory-grid';
    items.forEach(function(channel) {
        var card = document.createElement('article');
        card.className = 'youtube-directory-card';

        var open = document.createElement('button');
        open.type = 'button';
        open.className = 'youtube-directory-card-open';
        var image = document.createElement('img');
        image.className = 'youtube-directory-card-avatar';
        image.loading = 'lazy';
        image.alt = '';
        image.src = channel.image_url || defaultCover;
        image.onerror = function() { this.onerror = null; this.src = defaultCover; };

        var copy = document.createElement('span');
        copy.className = 'youtube-directory-card-copy';
        var name = document.createElement('span');
        name.className = 'youtube-directory-card-title';
        name.textContent = channel.title || 'YouTube';
        var description = document.createElement('span');
        description.className = 'youtube-directory-card-description';
        description.textContent = channel.description || channel.youtube_description ||
            (fxLanguage === 'en' ? 'Open the channel card and recent mixes.' : 'Открой карточку канала и последние миксы.');
        copy.append(name, description);
        open.append(image, copy);
        open.addEventListener('click', function() {
            openYoutubeDirectoryDetail(fxYoutubeChannelId(channel));
        });

        var add = document.createElement('button');
        add.type = 'button';
        add.className = 'youtube-directory-add';
        updateYoutubeDirectoryCollectionButton(add, channel);
        add.addEventListener('click', function(event) {
            event.preventDefault();
            event.stopPropagation();
            var saved = saveYouTubeChannelToCollection(channel);
            if (saved) {
                updateYoutubeDirectoryCollectionButton(add, channel);
                renderHomeYouTubeChannelStrip();
            }
        });

        card.append(open, add);
        grid.appendChild(card);
    });
    content.appendChild(grid);
}

function openYoutubeDirectoryDetail(channelId, fallbackItem) {
    var id = String(channelId || '').trim();
    if (!/^UC[A-Za-z0-9_-]{22}$/.test(id)) return;
    var featuredItem = (fxHomeYouTubeFeatured.items || []).find(function(item) {
        return fxYoutubeChannelId(item) === id;
    });
    fxYouTubeDirectory.view = 'detail';
    fxYouTubeDirectory.channelId = id;
    fxYouTubeDirectory.item = featuredItem || (fallbackItem ? {
        channel_id: id,
        title: fallbackItem.title || fallbackItem.youtube_title || id,
        image_url: fallbackItem.image_url || fallbackItem.cover || '',
        handle: fallbackItem.handle || fallbackItem.youtubeHandle || '',
        youtube_description: fallbackItem.youtube_description || fallbackItem.youtubeDescription || '',
        channel_url: fallbackItem.channel_url || fallbackItem.url || ('https://www.youtube.com/channel/' + id),
        is_featured: false
    } : { channel_id: id, title: id, is_featured: false });
    fxYouTubeDirectory.videos = [];
    fxYouTubeDirectory.nextPageToken = '';
    fxYouTubeDirectory.error = '';
    fxYouTubeDirectory.loading = true;
    fxYouTubeDirectory.loadingMore = false;
    var requestId = ++fxYouTubeDirectory.requestId;
    var directoryOverlay = document.getElementById('youtube-directory-overlay');
    if (directoryOverlay) directoryOverlay.style.display = 'flex';
    syncTelegramPlayerBackButton();
    renderYoutubeDirectoryDetail();
    loadHomeFxRecommendations(false);
    fxYoutubeApiRequest('/api/youtube/channels/' + encodeURIComponent(id)).then(function(result) {
        if (requestId !== fxYouTubeDirectory.requestId) return;
        fxYouTubeDirectory.item = Object.assign({}, fxYouTubeDirectory.item || {}, result.item || {});
        fxYouTubeDirectory.videos = Array.isArray(result.videos) ? result.videos : [];
        fxYouTubeDirectory.nextPageToken = String(result.next_page_token || '');
        fxYouTubeDirectory.loading = false;
        renderYoutubeDirectoryDetail();
    }).catch(function(error) {
        if (requestId !== fxYouTubeDirectory.requestId) return;
        fxYouTubeDirectory.loading = false;
        fxYouTubeDirectory.error = String(error && (error.code || error.message) || error);
        renderYoutubeDirectoryDetail();
    });
}

function loadMoreYoutubeDirectoryVideos() {
    var id = String(fxYouTubeDirectory.channelId || '');
    var token = String(fxYouTubeDirectory.nextPageToken || '');
    if (!id || !token || fxYouTubeDirectory.loadingMore) return;
    var requestId = ++fxYouTubeDirectory.pageRequestId;
    fxYouTubeDirectory.loadingMore = true;
    renderYoutubeDirectoryDetail();
    fxYoutubeApiRequest('/api/youtube/channels/' + encodeURIComponent(id) +
        '/videos?pageToken=' + encodeURIComponent(token)).then(function(result) {
        if (requestId !== fxYouTubeDirectory.pageRequestId ||
            fxYouTubeDirectory.view !== 'detail' || fxYouTubeDirectory.channelId !== id) return;
        var seen = Object.create(null);
        fxYouTubeDirectory.videos.forEach(function(video) {
            seen[String(video.video_id || '')] = true;
        });
        (Array.isArray(result.videos) ? result.videos : []).forEach(function(video) {
            var videoId = String(video.video_id || '');
            if (videoId && !seen[videoId]) {
                seen[videoId] = true;
                fxYouTubeDirectory.videos.push(video);
            }
        });
        fxYouTubeDirectory.nextPageToken = String(result.next_page_token || '');
    }).catch(function(error) {
        fxYouTubeDirectory.error = String(error && (error.code || error.message) || error);
    }).finally(function() {
        fxYouTubeDirectory.loadingMore = false;
        if (fxYouTubeDirectory.view === 'detail' && fxYouTubeDirectory.channelId === id) {
            renderYoutubeDirectoryDetail();
        }
    });
}

function renderYoutubeDirectoryDetail() {
    fxYouTubeDirectory.view = 'detail';
    renderYoutubeDirectory();
    var content = document.getElementById('youtube-directory-content');
    if (!content) return;
    content.replaceChildren();
    var item = fxYouTubeDirectory.item || {};
    var hero = document.createElement('section');
    hero.className = 'youtube-directory-detail-hero';

    var image = document.createElement('img');
    image.className = 'youtube-directory-detail-avatar';
    image.alt = '';
    image.src = item.image_url || defaultCover;
    image.onerror = function() { this.onerror = null; this.src = defaultCover; };

    var copy = document.createElement('div');
    copy.style.minWidth = '0';
    var name = document.createElement('h3');
    name.className = 'youtube-directory-detail-name';
    name.textContent = item.title || 'YouTube';
    var meta = document.createElement('div');
    meta.className = 'youtube-directory-detail-meta';
    meta.textContent = [item.handle, fxLanguage === 'en' ? 'Music mixes on YouTube' : 'Музыкальные миксы на YouTube'].filter(Boolean).join(' · ');
    copy.append(name, meta);
    hero.append(image, copy);
    content.appendChild(hero);

    var buttons = document.createElement('div');
    buttons.className = 'youtube-directory-detail-actions';
    var add = document.createElement('button');
    add.type = 'button';
    add.className = 'primary';
    updateYoutubeDirectoryCollectionButton(add, item);
    add.addEventListener('click', function() {
        var saved = saveYouTubeChannelToCollection(item);
        if (saved) {
            updateYoutubeDirectoryCollectionButton(add, item);
            renderHomeYouTubeChannelStrip();
        }
    });
    buttons.appendChild(add);

    var channelLink = document.createElement('button');
    channelLink.type = 'button';
    channelLink.textContent = fxLanguage === 'en' ? 'Open on YouTube' : 'Открыть на YouTube';
    channelLink.addEventListener('click', function() {
        var url = String(item.channel_url || '');
        if (/^https:\/\/www\.youtube\.com\/channel\/UC[A-Za-z0-9_-]{22}$/.test(url)) {
            window.open(url, '_blank', 'noopener');
        }
    });
    buttons.appendChild(channelLink);

    if (fxIsCatalogAdmin && item.is_featured !== false) {
        var edit = document.createElement('button');
        edit.type = 'button';
        edit.textContent = fxLanguage === 'en' ? 'Edit FX description' : 'Редактировать описание';
        edit.addEventListener('click', openYoutubeDirectoryEditForm);
        buttons.appendChild(edit);
    }
    content.appendChild(buttons);

    var description = document.createElement('div');
    description.className = 'youtube-directory-detail-description';
    description.textContent = item.description || item.youtube_description ||
        (fxLanguage === 'en'
            ? 'This channel has not received an FX description yet.'
            : 'Для этого канала пока не добавлено описание FX.');
    content.appendChild(description);

    var channelId = fxYoutubeChannelId(item);
    var recommendations = (fxHomeFxRecommendations.items || []).filter(function(video) {
        return String(video.channel_id || '') === channelId;
    });
    var recommendedVideoIds = Object.create(null);
    recommendations.forEach(function(video) {
        recommendedVideoIds[String(video.video_id || '')] = true;
    });
    if (recommendations.length) {
        var recommendedHeading = document.createElement('h3');
        recommendedHeading.className = 'youtube-directory-section-title';
        recommendedHeading.textContent = fxLanguage === 'en' ? 'FX recommends' : 'FX советует';
        content.appendChild(recommendedHeading);
        var recommendedGrid = document.createElement('div');
        recommendedGrid.className = 'youtube-directory-video-list';
        recommendations.forEach(function(video) {
            recommendedGrid.appendChild(createFxYouTubeVideoCard(video, {
                directory: true, recommended: true, allowRemove: true
            }));
        });
        content.appendChild(recommendedGrid);
    }

    var heading = document.createElement('h3');
    heading.className = 'youtube-directory-section-title';
    heading.textContent = fxLanguage === 'en' ? 'All channel videos' : 'Все видео канала';
    content.appendChild(heading);

    if (fxYouTubeDirectory.loading) {
        var loading = document.createElement('div');
        loading.className = 'youtube-directory-empty';
        loading.textContent = fxLanguage === 'en' ? 'Loading videos…' : 'Загружаем видео…';
        content.appendChild(loading);
    } else if (fxYouTubeDirectory.error && !fxYouTubeDirectory.videos.length) {
        var error = document.createElement('div');
        error.className = 'youtube-directory-empty';
        error.textContent = fxLanguage === 'en'
            ? 'Channel videos are temporarily unavailable.'
            : 'Видео канала временно недоступны. Попробуй открыть карточку позже.';
        content.appendChild(error);
    } else if (!fxYouTubeDirectory.videos.length) {
        var noVideos = document.createElement('div');
        noVideos.className = 'youtube-directory-empty';
        noVideos.textContent = fxLanguage === 'en'
            ? 'No public videos were found.'
            : 'Публичные видео пока не найдены.';
        content.appendChild(noVideos);
    } else {
        var videoGrid = document.createElement('div');
        videoGrid.className = 'youtube-directory-video-list';
        fxYouTubeDirectory.videos.forEach(function(video) {
            if (!recommendedVideoIds[String(video.video_id || '')]) {
                videoGrid.appendChild(createFxYouTubeVideoCard(video, { directory: true }));
            }
        });
        content.appendChild(videoGrid);
    }

    if (fxYouTubeDirectory.nextPageToken) {
        var more = document.createElement('button');
        more.type = 'button';
        more.className = 'youtube-directory-load-more';
        more.disabled = fxYouTubeDirectory.loadingMore;
        more.textContent = fxYouTubeDirectory.loadingMore
            ? (fxLanguage === 'en' ? 'Loading…' : 'Загружаем ещё видео…')
            : (fxLanguage === 'en' ? 'Load more videos' : 'Показать ещё видео');
        more.addEventListener('click', loadMoreYoutubeDirectoryVideos);
        content.appendChild(more);
    }
}

function openYoutubeDirectoryAddForm() {
    if (!fxIsCatalogAdmin) return;
    fxYouTubeDirectory.formMode = 'add';
    fxYouTubeDirectory.formReturnView = 'list';
    fxYouTubeDirectory.view = 'form';
    renderYoutubeDirectoryForm();
    syncTelegramPlayerBackButton();
}

function openYoutubeDirectoryEditForm() {
    if (!fxIsCatalogAdmin || !fxYouTubeDirectory.item) return;
    fxYouTubeDirectory.formMode = 'edit';
    fxYouTubeDirectory.formReturnView = 'detail';
    fxYouTubeDirectory.view = 'form';
    renderYoutubeDirectoryForm();
    syncTelegramPlayerBackButton();
}

function renderYoutubeDirectoryForm() {
    renderYoutubeDirectory();
    var content = document.getElementById('youtube-directory-content');
    if (!content) return;
    content.replaceChildren();

    var form = document.createElement('form');
    form.className = 'youtube-directory-editor';
    form.addEventListener('submit', function(event) {
        event.preventDefault();
        saveYoutubeDirectoryForm();
    });

    var mode = fxYouTubeDirectory.formMode;
    var item = fxYouTubeDirectory.item || {};
    if (mode === 'add') {
        var urlLabel = document.createElement('label');
        urlLabel.textContent = fxLanguage === 'en' ? 'YouTube channel URL or @handle' : 'Ссылка на YouTube-канал или @handle';
        var urlInput = document.createElement('input');
        urlInput.id = 'youtube-directory-form-url';
        urlInput.type = 'text';
        urlInput.placeholder = 'https://www.youtube.com/@channel';
        urlInput.required = true;
        urlLabel.appendChild(urlInput);
        form.appendChild(urlLabel);
    }

    var titleLabel = document.createElement('label');
    titleLabel.textContent = fxLanguage === 'en' ? 'Display title (optional)' : 'Название в FX (необязательно)';
    var titleInput = document.createElement('input');
    titleInput.id = 'youtube-directory-form-title';
    titleInput.maxLength = 160;
    titleInput.value = String(item.custom_title || '');
    titleLabel.appendChild(titleInput);
    form.appendChild(titleLabel);

    var descriptionLabel = document.createElement('label');
    descriptionLabel.textContent = fxLanguage === 'en' ? 'FX description' : 'Описание FX';
    var descriptionInput = document.createElement('textarea');
    descriptionInput.id = 'youtube-directory-form-description';
    descriptionInput.maxLength = 2400;
    descriptionInput.placeholder = fxLanguage === 'en'
        ? 'What makes this mix channel worth following?'
        : 'Чем интересен этот автор и какие миксы он публикует?';
    descriptionInput.value = String(item.description || '');
    descriptionLabel.appendChild(descriptionInput);
    form.appendChild(descriptionLabel);

    var error = document.createElement('div');
    error.id = 'youtube-directory-form-error';
    error.style.color = 'var(--danger,#e65b65)';
    error.style.fontSize = '11px';
    error.setAttribute('role', 'alert');

    var actions = document.createElement('div');
    actions.className = 'youtube-directory-editor-actions';
    var cancel = document.createElement('button');
    cancel.type = 'button';
    cancel.textContent = fxLanguage === 'en' ? 'Cancel' : 'Отмена';
    cancel.addEventListener('click', youtubeDirectoryBack);
    var save = document.createElement('button');
    save.type = 'submit';
    save.className = 'primary';
    save.textContent = fxLanguage === 'en' ? 'Save' : 'Сохранить';
    actions.append(cancel, save);
    form.append(error, actions);
    content.appendChild(form);
}

function saveYoutubeDirectoryForm() {
    if (!fxIsCatalogAdmin) return;
    var mode = fxYouTubeDirectory.formMode;
    var url = document.getElementById('youtube-directory-form-url');
    var title = document.getElementById('youtube-directory-form-title');
    var description = document.getElementById('youtube-directory-form-description');
    var errorEl = document.getElementById('youtube-directory-form-error');
    var saveButton = document.querySelector('#youtube-directory-content button[type="submit"]');
    var payload = {
        custom_title: String(title && title.value || '').trim(),
        editorial_description: String(description && description.value || '').trim()
    };
    var path = '/api/youtube/admin/featured-channels';
    var options = { method: 'POST', headers: { 'Content-Type': 'application/json' } };
    if (mode === 'add') {
        payload.url = String(url && url.value || '').trim();
        if (!payload.url) {
            if (errorEl) errorEl.textContent = fxLanguage === 'en' ? 'Paste a channel URL first.' : 'Сначала вставь ссылку на канал.';
            return;
        }
        options.body = JSON.stringify(payload);
    } else {
        path += '/' + encodeURIComponent(fxYouTubeDirectory.channelId);
        options.method = 'PATCH';
        options.body = JSON.stringify(payload);
    }

    if (saveButton) {
        saveButton.disabled = true;
        saveButton.textContent = fxLanguage === 'en' ? 'Saving…' : 'Сохраняем…';
    }
    fxYoutubeApiRequest(path, options).then(function(result) {
        if (mode === 'add') {
            fxYouTubeDirectory.view = 'list';
            fxYouTubeDirectory.formMode = '';
            loadHomeYouTubeFeaturedChannels(true);
            renderYoutubeDirectoryList();
        } else {
            var updated = result.item || {};
            fxYouTubeDirectory.item = Object.assign({}, fxYouTubeDirectory.item || {}, updated);
            fxYouTubeDirectory.view = 'detail';
            fxYouTubeDirectory.formMode = '';
            fxYouTubeDirectory.error = '';
            fxHomeYouTubeFeatured.items = (fxHomeYouTubeFeatured.items || []).map(function(entry) {
                return fxYoutubeChannelId(entry) === fxYoutubeChannelId(updated)
                    ? Object.assign({}, entry, updated) : entry;
            });
            fxHomeYouTubeFeatured.loadedAt = Date.now();
            renderYoutubeDirectoryDetail();
            renderHomeYouTubeChannelStrip();
        }
    }).catch(function(error) {
        if (errorEl) errorEl.textContent = String(error && error.message ? error.message : error);
        if (saveButton) {
            saveButton.disabled = false;
            saveButton.textContent = fxLanguage === 'en' ? 'Save' : 'Сохранить';
        }
    });
}

function openAddYouTubeChannel() {
    switchTab('notes');
    setCollectionFilter('youtube_channel');
    openNoteModal();
}

function fxScrollHomeList(targetId, direction) {
    var box = document.getElementById(targetId);
    if (!box) return;
    var step = Math.max(220, Math.round(box.clientWidth * 0.82));
    box.scrollBy({ left: step * (direction < 0 ? -1 : 1), behavior: 'smooth' });
}

var fxHomeWheelBoundElements = typeof WeakSet === 'function' ? new WeakSet() : null;

function fxCreateAppleMusicBadge(storeUrl) {
    var url = String(storeUrl || '').trim();
    if (!/^https:\/\/music\.apple\.com\//i.test(url)) return null;

    var link = document.createElement('a');
    link.className = 'home-apple-store-link';
    link.href = url;
    link.target = '_blank';
    link.rel = 'noopener noreferrer';
    link.title = fxLanguage === 'en' ? 'Listen on Apple Music' : 'Открыть в Apple Music';
    link.setAttribute('aria-label', link.title);

    var badge = document.createElement('img');
    badge.loading = 'lazy';
    badge.alt = fxLanguage === 'en' ? 'Listen on Apple Music' : 'Открыть в Apple Music';
    badge.src = 'https://tools.applemediaservices.com/api/badges/listen-on-apple-music/white/en-us?size=250x83';
    link.appendChild(badge);
    return link;
}

var fxHomeWheelBoundElements = typeof WeakSet === 'function' ? new WeakSet() : null;

function fxBindHomeHorizontalScroll(box) {
    if (!box || !document) return;
    if (fxHomeWheelBoundElements && fxHomeWheelBoundElements.has(box)) return;
    if (box.dataset && box.dataset.fxWheelBound === '1') return;
    if (fxHomeWheelBoundElements) fxHomeWheelBoundElements.add(box);
    if (box.dataset) box.dataset.fxWheelBound = '1';

    // Bind to each carousel itself. This keeps the wheel gesture inside the
    // selected list even when the pointer is over a nested video link/button.
    box.style.overflowX = 'auto';
    box.style.overflowY = 'hidden';
    box.style.maxWidth = '100%';
    box.addEventListener('wheel', function(event) {
        var maxScroll = box.scrollWidth - box.clientWidth;
        if (maxScroll <= 1) return;

        var delta = Math.abs(event.deltaY) >= Math.abs(event.deltaX)
            ? event.deltaY : event.deltaX;
        if (!delta) return;
        if (event.deltaMode === 1) delta *= 16;
        else if (event.deltaMode === 2) delta *= Math.max(1, box.clientHeight);

        var current = box.scrollLeft;
        var next = Math.max(0, Math.min(maxScroll, current + delta));
        if (Math.abs(next - current) < 1) return;

        event.preventDefault();
        event.stopPropagation();
        box.scrollLeft = next;
    }, { passive: false, capture: true });
}

function renderHomeYouTubeVideos(options) {
    var box = document.getElementById('home-video-list');
    if (!box) return;
    var opts = options || {};
    var items = Array.isArray(fxHomeYouTube.items) ? fxHomeYouTube.items : [];
    var visible = items;
    fxBindHomeHorizontalScroll(box);
    box.replaceChildren();

    function addEmpty(title, description, showAdd) {
        var state = document.createElement('div');
        state.className = 'home-empty-state';
        state.style.flex = '0 0 100%';
        var icon = document.createElement('div');
        icon.className = 'home-empty-icon';
        icon.textContent = '▷';
        var copy = document.createElement('div');
        copy.className = 'home-empty-copy';
        var heading = document.createElement('div');
        heading.className = 'home-empty-title';
        heading.textContent = title;
        var detail = document.createElement('div');
        detail.className = 'home-empty-description';
        detail.textContent = description;
        copy.append(heading, detail);
        state.append(icon, copy);
        box.appendChild(state);
        if (showAdd) {
            var add = document.createElement('button');
            add.type = 'button';
            add.className = 'home-shortcut';
            add.style.flex = '0 0 100%';
            add.textContent = fxLanguage === 'en' ? '＋ Choose from directory' : '＋ Выбрать из общего списка';
            add.addEventListener('click', openHomeYouTubeChannels);
            box.appendChild(add);
        }
    }

    if (opts.loading) {
        addEmpty(
            fxLanguage === 'en' ? 'Loading new videos…' : 'Загружаем новые видео…',
            fxLanguage === 'en' ? 'Checking the latest uploads from your channels.' : 'Проверяем последние публикации твоих каналов.',
            false
        );
    } else if (opts.error) {
        var message = '';
        if (opts.error === 'YOUTUBE_API_NOT_CONFIGURED') {
            message = fxLanguage === 'en'
                ? 'YouTube API key is not configured on the server.'
                : 'На сервере ещё не настроен ключ YouTube API.';
        } else if (opts.error === 'YOUTUBE_DAILY_BUDGET_REACHED' || opts.error === 'YOUTUBE_QUOTA_EXCEEDED') {
            message = fxLanguage === 'en'
                ? 'YouTube daily request quota has been reached. It will refresh after the quota reset.'
                : 'Дневной лимит YouTube API исчерпан. Он обновится после сброса квоты.';
        } else if (opts.error === 'YOUTUBE_API_KEY_INVALID') {
            message = fxLanguage === 'en'
                ? 'The YouTube API key is invalid or restricted incorrectly.'
                : 'Ключ YouTube API недействителен или неправильно ограничен.';
        } else if (opts.error === 'YOUTUBE_USER_RATE_LIMIT') {
            message = fxLanguage === 'en'
                ? 'YouTube was checked recently. Please try again in a moment.'
                : 'YouTube недавно проверялся. Попробуй ещё раз немного позже.';
        } else {
            message = fxLanguage === 'en'
                ? 'Could not load YouTube videos. Try again later.'
                : 'Не удалось загрузить видео YouTube. Попробуй позже.';
        }
        addEmpty(
            fxLanguage === 'en' ? 'YouTube updates unavailable' : 'Обновления YouTube недоступны',
            message,
            false
        );
        var retry = document.createElement('button');
        retry.type = 'button';
        retry.className = 'home-shortcut';
        retry.style.flex = '0 0 100%';
        retry.textContent = fxLanguage === 'en' ? 'Try again' : 'Повторить';
        retry.addEventListener('click', function() { loadHomeYouTubeVideos(true); });
        box.appendChild(retry);
    } else if (!getHomeYouTubeChannels().length) {
        addEmpty(
            fxLanguage === 'en' ? 'Follow a music-mix channel' : 'Выбери авторов музыкальных миксов',
            fxLanguage === 'en'
                ? 'New long-form mixes from channels you add to your Collection will appear here.'
                : 'Новые длинные миксы появятся здесь после того, как ты добавишь понравившиеся каналы из общего списка.',
            true
        );
    } else if (!items.length) {
        addEmpty(
            fxLanguage === 'en' ? 'No recent videos found' : 'Новых видео пока нет',
            fxLanguage === 'en' ? 'New uploads from your channels will appear here.' : 'Новые публикации твоих каналов появятся здесь.',
            false
        );
    } else {
        visible.forEach(function(video) {
            box.appendChild(createFxYouTubeVideoCard(video));
        });
    }

}

function loadHomeYouTubeVideos(forceRefresh) {
    var channels = getHomeYouTubeChannels();
    var channelIds = channels.map(function(item) { return String(item.youtubeChannelId || '').trim(); });
    var signature = JSON.stringify(channelIds);
    var now = Date.now();

    if (!channels.length) {
        fxHomeYouTube.items = [];
        fxHomeYouTube.page = 0;
        fxHomeYouTube.signature = signature;
        fxHomeYouTube.loadedAt = now;
        fxHomeYouTube.error = '';
        renderHomeYouTubeVideos();
        return;
    }
    if (fxHomeYouTube.loading) return;
    if (!forceRefresh && fxHomeYouTube.signature === signature &&
        fxHomeYouTube.loadedAt && now - fxHomeYouTube.loadedAt < 300000) {
        renderHomeYouTubeVideos();
        return;
    }
    if (!SYNC_URL || !window.Telegram || !Telegram.WebApp || !Telegram.WebApp.initData) {
        fxHomeYouTube.error = 'auth_required';
        renderHomeYouTubeVideos({ error: 'auth_required' });
        return;
    }

    fxHomeYouTube.loading = true;
    fxHomeYouTube.error = '';
    renderHomeYouTubeVideos({ loading: true });
    var serverBase = SYNC_URL.replace(/\/$/, '');
    fetch(serverBase + '/api/youtube/collection-videos', {
        method: 'POST',
        headers: telegramAuthHeaders({ 'Content-Type': 'application/json' }),
        body: JSON.stringify({ channel_ids: channelIds }),
        cache: 'no-store'
    }).then(function(response) {
        return response.json().catch(function() { return {}; }).then(function(result) {
            if (!response.ok || !result || result.status !== 'ok' || !Array.isArray(result.items)) {
                var error = new Error((result && result.message) || ('HTTP ' + response.status));
                error.code = result && result.code ? result.code : '';
                throw error;
            }
            return result;
        });
    }).then(function(result) {
        fxHomeYouTube.items = result.items || [];
        fxHomeYouTube.page = 0;
        fxHomeYouTube.signature = signature;
        fxHomeYouTube.loadedAt = Date.now();
        fxHomeYouTube.error = '';
        renderHomeYouTubeVideos();
    }).catch(function(error) {
        fxHomeYouTube.error = String(error && (error.code || error.message) ? (error.code || error.message) : error);
        renderHomeYouTubeVideos({ error: fxHomeYouTube.error });
    }).finally(function() {
        fxHomeYouTube.loading = false;
    });
}

function renderHomeReleaseState(title, description, retry) {
    var box = document.getElementById('home-release-list');
    if (!box) return;
    fxBindHomeHorizontalScroll(box);
    box.replaceChildren();
    var state = document.createElement('div');
    state.className = 'home-empty-state home-release-empty';
    var icon = document.createElement('div');
    icon.className = 'home-empty-icon';
    icon.textContent = '♫';
    var copy = document.createElement('div');
    copy.className = 'home-empty-copy';
    var heading = document.createElement('div');
    heading.className = 'home-empty-title';
    heading.textContent = title;
    var detail = document.createElement('div');
    detail.className = 'home-empty-description';
    detail.textContent = description;
    copy.append(heading, detail);
    state.append(icon, copy);
    box.appendChild(state);
    if (retry) {
        var button = document.createElement('button');
        button.type = 'button';
        button.className = 'home-shortcut';
        button.style.flex = '0 0 auto';
        button.textContent = fxLanguage === 'en' ? 'Try again' : 'Повторить';
        button.addEventListener('click', function() { loadHomeReleases(true); });
        box.appendChild(button);
    }
}

function renderHomeReleases(items, targetId) {
    var box = document.getElementById(targetId || 'home-release-list');
    if (!box) return;
    fxBindHomeHorizontalScroll(box);
    box.replaceChildren();
    if (!Array.isArray(items) || !items.length) {
        renderHomeReleaseState(
            fxLanguage === 'en' ? 'No published releases yet' : 'Пока нет опубликованных релизов',
            fxLanguage === 'en'
                ? 'Published and verified FX release cards will appear here.'
                : 'Здесь появятся проверенные и опубликованные карточки релизов FX.'
        );
        return;
    }

    items.forEach(function(item) {
        if (!item || !item.public_id) return;
        var card = document.createElement('button');
        card.type = 'button';
        card.className = 'home-release-card';
        card.setAttribute('aria-label', [item.title, item.artist_name].filter(Boolean).join(' — '));

        var cover = document.createElement('img');
        cover.loading = 'lazy';
        cover.alt = '';
        cover.src = item.artwork_url || defaultCover;
        cover.onerror = function() { this.onerror = null; this.src = defaultCover; };

        var title = document.createElement('span');
        title.className = 'home-release-card-title';
        title.textContent = item.title || (fxLanguage === 'en' ? 'Untitled release' : 'Без названия');

        var artist = document.createElement('span');
        artist.className = 'home-release-card-artist';
        artist.textContent = item.artist_name || (fxLanguage === 'en' ? 'Unknown artist' : 'Исполнитель не указан');

        var typeLabels = {
            album: fxLanguage === 'en' ? 'Album' : 'Альбом',
            ep: 'EP',
            single: fxLanguage === 'en' ? 'Single' : 'Сингл',
            compilation: fxLanguage === 'en' ? 'Compilation' : 'Сборник',
            mixtape: fxLanguage === 'en' ? 'Mixtape' : 'Микстейп',
            soundtrack: fxLanguage === 'en' ? 'Soundtrack' : 'Саундтрек',
            other: fxLanguage === 'en' ? 'Release' : 'Релиз'
        };
        var meta = document.createElement('span');
        meta.className = 'home-release-card-meta';
        meta.textContent = [typeLabels[item.release_type] || item.release_type || '',
            item.release_date || '', (Number(item.track_count) || 0) + (fxLanguage === 'en' ? ' tracks' : ' треков')]
            .filter(Boolean).join(' · ');

        card.append(cover, title, artist, meta);
        card.addEventListener('click', function() { openHomeCatalogRelease(item.public_id); });
        box.appendChild(card);
    });
}

function loadHomeReleases(forceRefresh) {
    var now = Date.now();
    if (fxHomeReleases.loading) return;
    if (!forceRefresh && fxHomeReleases.loadedAt && now - fxHomeReleases.loadedAt < 60000) {
        renderHomeReleases(fxHomeReleases.items);
        return;
    }
    if (!SYNC_URL) {
        renderHomeReleaseState(
            fxLanguage === 'en' ? 'Catalog connection unavailable' : 'Каталог пока недоступен',
            fxLanguage === 'en' ? 'Server URL is not configured.' : 'Не настроен адрес сервера FX.',
            true
        );
        return;
    }

    fxHomeReleases.loading = true;
    if (!fxHomeReleases.loadedAt) {
        renderHomeReleaseState(
            fxLanguage === 'en' ? 'Loading releases…' : 'Загружаем релизы…',
            fxLanguage === 'en' ? 'Checking published FX cards.' : 'Проверяем опубликованные карточки FX.'
        );
    }

    var serverBase = SYNC_URL.charAt(SYNC_URL.length - 1) === '/'
        ? SYNC_URL.slice(0, -1) : SYNC_URL;
    fetch(serverBase + '/api/catalog/releases?limit=16', {
        method: 'GET',
        cache: 'no-store'
    }).then(function(response) {
        return response.json().catch(function() { return {}; }).then(function(result) {
            if (!response.ok || !result || result.status !== 'ok' || !Array.isArray(result.items)) {
                throw new Error((result && result.message) || ('HTTP ' + response.status));
            }
            return result.items;
        });
    }).then(function(items) {
        fxHomeReleases.items = items;
        fxHomeReleases.loadedAt = Date.now();
        fxHomeReleases.error = '';
        renderHomeReleases(items);
    }).catch(function(error) {
        fxHomeReleases.error = String(error && error.message ? error.message : error);
        renderHomeReleaseState(
            fxLanguage === 'en' ? 'Could not load releases' : 'Не удалось загрузить релизы',
            fxHomeReleases.error,
            true
        );
    }).finally(function() {
        fxHomeReleases.loading = false;
    });
}


function fxHomeMusicTrackFromItem(item) {
    var rawId = String(item && item.id != null ? item.id : '').trim();
    var sourceKind = String(item && item.source_kind || '').trim().toLowerCase();
    var archiveId = Number(item && item.archive_id) > 0 ? Number(item.archive_id) : null;

    // Compatibility with the older discovery response, where archive rows
    // expose their numeric DB ID as "id" and catalog rows use "catalog:<id>".
    if (!archiveId && sourceKind === 'archive' && /^[1-9]\d*$/.test(rawId)) {
        archiveId = Number(rawId);
    }

    var publicId = String(item && item.public_id || '').trim();
    if (!publicId && sourceKind === 'catalog' && rawId.indexOf('catalog:') === 0) {
        publicId = rawId.slice('catalog:'.length);
    }
    if (!publicId && !archiveId && rawId) {
        publicId = rawId.indexOf('catalog:') === 0 ? rawId.slice('catalog:'.length) : rawId;
    }

    var fallbackId = publicId || (archiveId ? 'archive:' + String(archiveId) : rawId);
    var durationMs = Number(item && item.duration_ms);
    var durationSeconds = Number(item && (item.duration_seconds || item.duration));
    return {
        id: fallbackId,
        type: 'fx_shared',
        title: item && item.title || (fxLanguage === 'en' ? 'Untitled track' : 'Без названия'),
        artist: item && (item.artist_names || item.primary_artist_name || item.artist) || '',
        duration: durationMs > 0
            ? Math.round(durationMs / 1000)
            : (durationSeconds > 0 ? Math.round(durationSeconds) : null),
        pl: 'all',
        url: null,
        cover: item && (item.artwork_url || item.cover_url) || defaultCover,
        cover_small: item && (item.artwork_url || item.cover_url) || defaultCover,
        cover_large: item && (item.artwork_url || item.cover_url) || null,
        catalogTrackId: archiveId ? '' : publicId,
        archiveDiscoveryId: archiveId,
        catalogArtistPublicId: item && item.primary_artist_public_id || null,
        catalogReleasePublicId: item && item.release_public_id || null,
        releaseTitle: item && item.release_title || '',
        sourceLabel: item && item.source_label || ''
    };
}

function playHomeMusicMix() {
    // If the feed is still loading (or has not loaded yet), start the mix
    // as soon as the current refresh finishes.
    if (fxHomeMusicFeed.loading) {
        fxHomeMusicFeed.playAfterLoad = true;
        return false;
    }

    var items = Array.isArray(fxHomeMusicFeed.items) ? fxHomeMusicFeed.items : [];
    if (!items.length) {
        fxHomeMusicFeed.playAfterLoad = true;
        loadHomeMusicFeed(true);
        return false;
    }

    // Shuffle a copy so the order of cards on Home never changes.
    var shuffledTracks = items.map(fxHomeMusicTrackFromItem);
    for (var i = shuffledTracks.length - 1; i > 0; i--) {
        var j = Math.floor(Math.random() * (i + 1));
        var tmp = shuffledTracks[i];
        shuffledTracks[i] = shuffledTracks[j];
        shuffledTracks[j] = tmp;
    }

    // Avoid repeating the exact same order on two consecutive Mix presses.
    var orderKey = shuffledTracks.map(trackIdentity).join('|');
    if (shuffledTracks.length > 1 && orderKey === fxHomeMusicFeed.lastMixOrder) {
        shuffledTracks.push(shuffledTracks.shift());
        orderKey = shuffledTracks.map(trackIdentity).join('|');
    }
    fxHomeMusicFeed.lastMixOrder = orderKey;

    return startQueueFromList(
        shuffledTracks,
        0,
        activeQueueSlot,
        fxLanguage === 'en' ? 'Mix' : 'Микс',
        { keepAll: true, shuffleOn: true }
    );
}

function syncHomeMixPlaybackState(queue, state) {
    var hero = document.getElementById('home-mix-hero');
    if (!hero) return;
    var source = String(queue && queue.source || '').trim().toLowerCase();
    var isMix = source === 'микс' || source === 'mix';
    var isPlaying = isMix && !!(queue && queue.isPlaying);
    hero.classList.toggle('is-playing', isPlaying);
    hero.setAttribute('data-playback-state', isMix ? String(state || 'idle') : 'idle');

    var status = document.getElementById('home-mix-status');
    if (status) {
        status.textContent = isPlaying
            ? (fxLanguage === 'en' ? 'Your Mix is playing now' : 'Сейчас играет Микс')
            : (fxLanguage === 'en' ? 'Tracks from the shared archive and FX catalog' : 'Треки из общего архива и каталога FX');
    }
}

function renderHomeMusicFeed(items, error) {
    // Home intentionally presents Mix as a play-first experience. Keep the
    // catalog loaded for playback; individual tracks are revealed through the player.
    var count = document.getElementById('home-mix-count');
    if (count) {
        if (error) {
            count.textContent = fxLanguage === 'en'
                ? 'Could not load Mix · Tap refresh'
                : 'Не удалось загрузить Микс · Нажми обновить';
        } else if (Array.isArray(items) && items.length) {
            count.textContent = fxLanguage === 'en'
                ? items.length + ' tracks ready to discover'
                : 'Готово к открытию · ' + items.length + ' треков';
        } else if (fxHomeMusicFeed.loading) {
            count.textContent = fxLanguage === 'en' ? 'Preparing your Mix…' : 'Готовим твой Микс…';
        } else {
            count.textContent = fxLanguage === 'en' ? 'No tracks yet' : 'Пока нет доступных треков';
        }
    }

    var activeQueue = queueSlots && queueSlots[activeQueueSlot];
    syncHomeMixPlaybackState(activeQueue, activeQueue && activeQueue.playbackState);
}

function loadHomeMusicFeed(forceRefresh) {
    var now = Date.now();
    if (fxHomeMusicFeed.loading) return;
    if (!forceRefresh && fxHomeMusicFeed.loadedAt && now - fxHomeMusicFeed.loadedAt < 30000) {
        renderHomeMusicFeed(fxHomeMusicFeed.items, fxHomeMusicFeed.error);
        return;
    }
    if (!SYNC_URL) {
        fxHomeMusicFeed.playAfterLoad = false;
        fxHomeMusicFeed.error = fxLanguage === 'en' ? 'FX server URL is not configured.' : 'Не настроен адрес сервера FX.';
        renderHomeMusicFeed([], fxHomeMusicFeed.error);
        return;
    }

    fxHomeMusicFeed.loading = true;
    if (!fxHomeMusicFeed.loadedAt) {
        renderHomeMusicFeed([], '');
    }
    var serverBase = SYNC_URL.replace(/\/$/, '');
    fetch(serverBase + '/api/catalog/discovery/tracks?limit=500', {
        method: 'GET',
        cache: 'no-store'
    }).then(function(response) {
        return response.json().catch(function() { return {}; }).then(function(result) {
            if (!response.ok || !result || result.status !== 'ok' || !Array.isArray(result.items)) {
                throw new Error((result && result.message) || ('HTTP ' + response.status));
            }
            return result.items;
        });
    }).then(function(items) {
        fxHomeMusicFeed.items = items;
        fxHomeMusicFeed.loadedAt = Date.now();
        fxHomeMusicFeed.error = '';
        renderHomeMusicFeed(items, '');
    }).catch(function(error) {
        fxHomeMusicFeed.error = String(error && error.message ? error.message : error);
        renderHomeMusicFeed([], fxHomeMusicFeed.error);
    }).finally(function() {
        fxHomeMusicFeed.loading = false;
        if (fxHomeMusicFeed.playAfterLoad) {
            fxHomeMusicFeed.playAfterLoad = false;
            if (fxHomeMusicFeed.items.length && !fxHomeMusicFeed.error) {
                playHomeMusicMix();
            }
        }
    });
}

function renderHomeCatalogArtistState(title, description, retry) {
    var box = document.getElementById('home-catalog-artist-list');
    if (!box) return;
    box.replaceChildren();

    var state = document.createElement('div');
    state.className = 'home-empty-state home-release-empty';
    var icon = document.createElement('div');
    icon.className = 'home-empty-icon';
    icon.textContent = '♫';
    var copy = document.createElement('div');
    copy.className = 'home-empty-copy';
    var heading = document.createElement('div');
    heading.className = 'home-empty-title';
    heading.textContent = title;
    var detail = document.createElement('div');
    detail.className = 'home-empty-description';
    detail.textContent = description;
    copy.append(heading, detail);
    state.append(icon, copy);
    box.appendChild(state);

    if (retry) {
        var button = document.createElement('button');
        button.type = 'button';
        button.className = 'home-shortcut';
        button.style.flex = '0 0 auto';
        button.textContent = fxLanguage === 'en' ? 'Try again' : 'Повторить';
        button.addEventListener('click', function() { loadHomeCatalogArtists(true); });
        box.appendChild(button);
    }
}

function renderHomeCatalogArtists(items) {
    var box = document.getElementById('home-catalog-artist-list');
    if (!box) return;
    fxBindHomeHorizontalScroll(box);
    box.replaceChildren();

    if (!Array.isArray(items) || !items.length) {
        var query = fxHomeCatalogArtists.query;
        var title = fxHomeCatalogArtists.error
            ? (fxLanguage === 'en' ? 'Could not load artist cards' : 'Не удалось загрузить карточки')
            : query
                ? (fxLanguage === 'en' ? 'No matching artists' : 'Музыканты не найдены')
                : (fxLanguage === 'en' ? 'No published artist cards yet' : 'Пока нет опубликованных карточек');
        var description = fxHomeCatalogArtists.error
            ? fxHomeCatalogArtists.error
            : query
                ? (fxLanguage === 'en' ? 'Try another artist name or alias.' : 'Попробуй другое имя или псевдоним.')
                : (fxLanguage === 'en'
                    ? 'The first card will appear here as soon as one artist is confirmed. Indexing can continue in the background.'
                    : 'Первая карточка появится здесь сразу после подтверждения одного музыканта. Остальная индексация может продолжаться в фоне.');
        renderHomeCatalogArtistState(title, description, Boolean(fxHomeCatalogArtists.error));
        return;
    }

    items.forEach(function(item) {
        if (!item || !item.public_id) return;
        var shell = document.createElement('div');
        shell.className = 'fx-artist-card-shell';
        var card = document.createElement('button');
        card.type = 'button';
        card.className = 'home-artist-card';
        card.setAttribute('aria-label', item.name || (fxLanguage === 'en' ? 'Artist' : 'Исполнитель'));

        var image = document.createElement('img');
        image.loading = 'lazy';
        image.alt = '';
        fxSetCatalogArtistImage(item, image);

        var name = document.createElement('span');
        name.className = 'home-artist-card-name';
        name.textContent = item.name || (fxLanguage === 'en' ? 'Unknown artist' : 'Неизвестный исполнитель');

        var typeLabels = {
            person: fxLanguage === 'en' ? 'Person' : 'Сольный артист',
            group: fxLanguage === 'en' ? 'Group' : 'Группа',
            orchestra: fxLanguage === 'en' ? 'Orchestra' : 'Оркестр',
            project: fxLanguage === 'en' ? 'Project' : 'Проект',
            other: fxLanguage === 'en' ? 'Artist' : 'Исполнитель',
            unknown: fxLanguage === 'en' ? 'Verified FX card' : 'Подтверждённая карточка FX'
        };
        var meta = [typeLabels[item.artist_type] || typeLabels.unknown, item.country_code]
            .filter(Boolean).join(' · ');
        var type = document.createElement('span');
        type.className = 'home-artist-card-type';
        type.textContent = meta;

        card.append(image, name, type);
        card.addEventListener('click', function() {
            openHomeCatalogArtist(item.public_id);
        });
        shell.appendChild(card);
        if (fxIsCatalogAdmin && typeof window.fxCreateArtistEditButton === 'function') {
            var editButton = window.fxCreateArtistEditButton(item.public_id);
            if (editButton) shell.appendChild(editButton);
        }
        box.appendChild(shell);
    });
}

function loadHomeCatalogArtists(forceRefresh, requestedQuery) {
    var input = document.getElementById('home-catalog-artist-search');
    var query = String(
        typeof requestedQuery === 'string'
            ? requestedQuery
            : (input ? input.value : '')
    ).trim().slice(0, 120);
    var state = fxHomeCatalogArtists;
    var now = Date.now();
    var queryChanged = state.query !== query;

    if (!forceRefresh && !queryChanged && state.loadedAt && now - state.loadedAt < 30000) {
        renderHomeCatalogArtists(state.items);
        if (fxHomeDirectoryView === 'artists') renderHomeArtistsDirectory(state.items);
        return;
    }
    if (!SYNC_URL) {
        state.query = query;
        state.error = fxLanguage === 'en' ? 'FX server URL is not configured.' : 'Не настроен адрес сервера FX.';
        renderHomeCatalogArtists([]);
        if (fxHomeDirectoryView === 'artists') renderHomeArtistsDirectory([]);
        return;
    }

    if (queryChanged) {
        state.items = [];
        state.loadedAt = 0;
    }
    var requestId = ++state.requestId;
    state.query = query;
    state.loading = true;
    state.error = '';
    if (queryChanged || !state.loadedAt || !state.items.length) {
        renderHomeCatalogArtistState(
            fxLanguage === 'en' ? 'Loading artists…' : 'Загружаем музыкантов…',
            fxLanguage === 'en' ? 'Checking published FX artist cards.' : 'Проверяем опубликованные карточки FX.',
            false
        );
    }

    var serverBase = SYNC_URL.charAt(SYNC_URL.length - 1) === '/'
        ? SYNC_URL.slice(0, -1) : SYNC_URL;
    fetch(serverBase + '/api/catalog/artists?limit=60&q=' + encodeURIComponent(query), {
        method: 'GET',
        cache: 'no-store'
    }).then(function(response) {
        return response.json().catch(function() { return {}; }).then(function(result) {
            if (!response.ok || !result || result.status !== 'ok' || !Array.isArray(result.items)) {
                throw new Error((result && result.message) || ('HTTP ' + response.status));
            }
            return result.items;
        });
    }).then(function(items) {
        if (state.requestId !== requestId) return;
        state.items = items;
        state.loadedAt = Date.now();
        state.error = '';
        renderHomeCatalogArtists(items);
        if (fxHomeDirectoryView === 'artists') renderHomeArtistsDirectory(items);
    }).catch(function(error) {
        if (state.requestId !== requestId) return;
        state.error = String(error && error.message ? error.message : error);
        renderHomeCatalogArtists([]);
        if (fxHomeDirectoryView === 'artists') renderHomeArtistsDirectory([]);
    }).finally(function() {
        if (state.requestId === requestId) state.loading = false;
    });
}

function fxSearchHomeCatalogArtists(value) {
    if (fxHomeCatalogArtistsSearchTimer) window.clearTimeout(fxHomeCatalogArtistsSearchTimer);
    fxHomeCatalogArtistsSearchTimer = window.setTimeout(function() {
        loadHomeCatalogArtists(true, value);
    }, 250);
}

function refreshHomeCatalogArtistsInBackground() {
    if (activeTab !== 'home' || document.visibilityState === 'hidden') return;
    if (fxHomeCatalogArtists.loading) return;

    var input = document.getElementById('home-catalog-artist-search');
    loadHomeCatalogArtists(true, input ? input.value : '');
}

function stopHomeCatalogArtistsAutoRefresh() {
    if (fxHomeCatalogArtistsPollTimer !== null) {
        window.clearInterval(fxHomeCatalogArtistsPollTimer);
        fxHomeCatalogArtistsPollTimer = null;
    }
}

function startHomeCatalogArtistsAutoRefresh() {
    stopHomeCatalogArtistsAutoRefresh();
    fxHomeCatalogArtistsPollTimer = window.setInterval(
        refreshHomeCatalogArtistsInBackground,
        FX_HOME_CATALOG_ARTISTS_POLL_INTERVAL_MS
    );
}

document.addEventListener('visibilitychange', function() {
    if (document.visibilityState === 'visible') {
        refreshHomeCatalogArtistsInBackground();
    }
});

function toggleHomeSectionMenu() {
    var menu = document.getElementById('header-section-menu');
    var trigger = document.getElementById('header-section-trigger');
    if (!menu || !trigger || activeTab !== 'home') return;
    var open = !menu.classList.contains('open');
    menu.classList.toggle('open', open);
    trigger.setAttribute('aria-expanded', open ? 'true' : 'false');
}

function closeHomeSectionMenu() {
    var menu = document.getElementById('header-section-menu');
    var trigger = document.getElementById('header-section-trigger');
    if (menu) menu.classList.remove('open');
    if (trigger) trigger.setAttribute('aria-expanded', 'false');
}

document.addEventListener('click', function(event) {
    var menu = document.getElementById('header-section-menu');
    var trigger = document.getElementById('header-section-trigger');
    if (!menu || !trigger) return;
    if (!menu.contains(event.target) && !trigger.contains(event.target)) closeHomeSectionMenu();
});
document.addEventListener('keydown', function(event) {
    if (event.key === 'Escape') closeHomeSectionMenu();
});

function openFxDesktopCatalogPage(view) {
    if (activeTab !== 'home') switchTab('home');
    setHomeDirectoryView(view);
}

function setHomeDirectoryView(view) {
    var allowed = { home: true, artists: true, albums: true };
    if (!allowed[view]) view = 'home';
    fxHomeDirectoryView = view;
    document.body.classList.toggle('fx-directory-page-active', view !== 'home');
    closeHomeSectionMenu();

    var main = document.getElementById('home-main-view');
    var directory = document.getElementById('home-directory-page');
    var title = document.getElementById('page-title');
    var trigger = document.getElementById('header-section-trigger');
    var searchWrap = document.getElementById('search-wrap');
    var searchInput = document.getElementById('search-input');

    if (main) main.style.display = view === 'home' ? 'block' : 'none';
    if (directory) directory.style.display = view === 'home' ? 'none' : 'block';
    if (trigger) trigger.style.display = activeTab === 'home' ? 'inline-flex' : 'none';

    var labels = {
        home: fxLanguage === 'en' ? 'Home' : 'Главная',
        artists: fxLanguage === 'en' ? 'Artists' : 'Исполнители',
        albums: fxLanguage === 'en' ? 'Albums' : 'Альбомы'
    };
    if (title) title.textContent = labels[view];

    if (searchInput) {
        searchInput.value = '';
        searchInput.placeholder = view === 'albums'
            ? (fxLanguage === 'en' ? 'Search albums and releases…' : 'Поиск альбомов и релизов…')
            : (fxLanguage === 'en' ? 'Search artists…' : 'Поиск исполнителей…');
    }
    if (searchWrap) searchWrap.classList.remove('open');

    document.querySelectorAll('[data-home-view]').forEach(function(button) {
        button.classList.toggle('active', button.getAttribute('data-home-view') === view);
    });
    var homeNavButton = document.getElementById('nav-home');
    if (homeNavButton && activeTab === 'home') homeNavButton.classList.toggle('active', view === 'home');

    if (view === 'artists') {
        renderHomeArtistsDirectory(fxHomeCatalogArtists.items);
        loadHomeCatalogArtists(false);
    } else if (view === 'albums') {
        renderHomeDirectoryReleases(fxHomeDirectoryReleases.items);
        loadHomeDirectoryReleases(false);
    }
    renderCurrentTab();
}

function homeDirectorySearchValue() {
    var input = document.getElementById('search-input');
    return String(input && input.value || '').trim().toLocaleLowerCase();
}

function renderHomeDirectoryEmpty(message, description) {
    var box = document.getElementById('home-directory-grid');
    if (!box) return;
    box.replaceChildren();
    var empty = document.createElement('div');
    empty.className = 'home-empty-state home-directory-empty';
    var icon = document.createElement('div');
    icon.className = 'home-empty-icon';
    icon.textContent = '♫';
    var copy = document.createElement('div');
    copy.className = 'home-empty-copy';
    var title = document.createElement('div');
    title.className = 'home-empty-title';
    title.textContent = message;
    var detail = document.createElement('div');
    detail.className = 'home-empty-description';
    detail.textContent = description || '';
    copy.append(title, detail);
    empty.append(icon, copy);
    box.appendChild(empty);
}

function renderHomeArtistsDirectory(items) {
    if (fxHomeDirectoryView !== 'artists') return;
    var box = document.getElementById('home-directory-grid');
    var description = document.getElementById('home-directory-description');
    var count = document.getElementById('home-directory-count');
    var input = document.getElementById('search-input');
    if (!box) return;

    if (description) description.textContent = fxLanguage === 'en'
        ? 'Browse artist profiles in the shared FX catalog. Open a card to see releases, tracks and Collection options.'
        : 'Полный каталог исполнителей FX. Открой карточку, чтобы посмотреть релизы, треки и добавить артиста в Коллекцию.';
    var query = homeDirectorySearchValue();
    var source = Array.isArray(items) ? items : [];
    var filtered = source.filter(function(item) {
        if (!query) return true;
        var haystack = [
            item.name, item.artist_type, item.disambiguation,
            fxCatalogArtistCountryName(item.country_code)
        ].join(' ').toLocaleLowerCase();
        return haystack.indexOf(query) !== -1;
    });

    if (count) count.textContent = (fxLanguage === 'en'
        ? filtered.length + ' artists'
        : 'Исполнителей: ' + filtered.length) +
        (source.length < 60 && !query ? '' : (fxLanguage === 'en' ? ' · FX catalog' : ' · каталог FX'));

    if (!filtered.length) {
        if (fxHomeCatalogArtists.loading) {
            renderHomeDirectoryEmpty(
                fxLanguage === 'en' ? 'Loading artists…' : 'Загружаем исполнителей…',
                fxLanguage === 'en' ? 'Loading verified FX artist cards.' : 'Загружаем опубликованные карточки FX.'
            );
        } else if (fxHomeCatalogArtists.error) {
            renderHomeDirectoryEmpty(
                fxLanguage === 'en' ? 'Could not load artists' : 'Не удалось загрузить исполнителей',
                fxHomeCatalogArtists.error
            );
        } else {
            renderHomeDirectoryEmpty(
                fxLanguage === 'en' ? 'No artists found' : 'Исполнители не найдены',
                query
                    ? (fxLanguage === 'en' ? 'Try another search.' : 'Измени поисковый запрос.')
                    : (fxLanguage === 'en' ? 'Published artist cards will appear here.' : 'Опубликованные карточки появятся здесь.')
            );
        }
        return;
    }

    box.replaceChildren();
    filtered.forEach(function(item) {
        if (!item || !item.public_id) return;
        var shell = document.createElement('div');
        shell.className = 'fx-artist-card-shell';
        var card = document.createElement('button');
        card.type = 'button';
        card.className = 'home-directory-artist-card';
        card.setAttribute('aria-label', item.name || (fxLanguage === 'en' ? 'Artist' : 'Исполнитель'));

        var image = document.createElement('img');
        image.loading = 'lazy';
        image.alt = '';
        fxSetCatalogArtistImage(item, image);

        var name = document.createElement('span');
        name.className = 'home-directory-artist-name';
        name.textContent = item.name || (fxLanguage === 'en' ? 'Unknown artist' : 'Неизвестный исполнитель');

        var typeLabels = {
            person: fxLanguage === 'en' ? 'Solo artist' : 'Сольный артист',
            group: fxLanguage === 'en' ? 'Group' : 'Группа',
            orchestra: fxLanguage === 'en' ? 'Orchestra' : 'Оркестр',
            project: fxLanguage === 'en' ? 'Project' : 'Проект',
            other: fxLanguage === 'en' ? 'Artist' : 'Исполнитель',
            unknown: fxLanguage === 'en' ? 'Artist' : 'Исполнитель'
        };
        var metadata = [
            typeLabels[item.artist_type] || typeLabels.unknown,
            fxCatalogArtistCountryName(item.country_code)
        ].filter(Boolean).join(' · ');
        var meta = document.createElement('span');
        meta.className = 'home-directory-artist-meta';
        meta.textContent = metadata;

        card.append(image, name, meta);
        card.addEventListener('click', function() { openHomeCatalogArtist(item.public_id); });
        shell.appendChild(card);
        if (fxIsCatalogAdmin && typeof window.fxCreateArtistEditButton === 'function') {
            var editButton = window.fxCreateArtistEditButton(item.public_id);
            if (editButton) shell.appendChild(editButton);
        }
        box.appendChild(shell);
    });
}

function loadHomeDirectoryReleases(forceRefresh) {
    var now = Date.now();
    if (fxHomeDirectoryReleases.loading) return;
    if (!forceRefresh && fxHomeDirectoryReleases.loadedAt && now - fxHomeDirectoryReleases.loadedAt < 60000) {
        renderHomeDirectoryReleases(fxHomeDirectoryReleases.items);
        return;
    }
    if (!SYNC_URL) {
        fxHomeDirectoryReleases.error = fxLanguage === 'en'
            ? 'FX server URL is not configured.'
            : 'Не настроен адрес сервера FX.';
        renderHomeDirectoryReleases([]);
        return;
    }

    fxHomeDirectoryReleases.loading = true;
    fxHomeDirectoryReleases.error = '';
    if (!fxHomeDirectoryReleases.items.length) {
        renderHomeDirectoryEmpty(
            fxLanguage === 'en' ? 'Loading releases…' : 'Загружаем альбомы…',
            fxLanguage === 'en' ? 'Loading published FX release cards.' : 'Загружаем опубликованные карточки релизов FX.'
        );
    }

    fetch(SYNC_URL.replace(/\/$/, '') + '/api/catalog/releases?limit=60', {
        method: 'GET',
        cache: 'no-store'
    }).then(function(response) {
        return response.json().catch(function() { return {}; }).then(function(result) {
            if (!response.ok || !result || result.status !== 'ok' || !Array.isArray(result.items)) {
                throw new Error((result && result.message) || ('HTTP ' + response.status));
            }
            return result.items;
        });
    }).then(function(items) {
        fxHomeDirectoryReleases.items = items;
        fxHomeDirectoryReleases.loadedAt = Date.now();
        fxHomeDirectoryReleases.error = '';
        renderHomeDirectoryReleases(items);
    }).catch(function(error) {
        fxHomeDirectoryReleases.error = String(error && error.message ? error.message : error);
        renderHomeDirectoryReleases([]);
    }).finally(function() {
        fxHomeDirectoryReleases.loading = false;
    });
}

function renderHomeDirectoryReleases(items) {
    if (fxHomeDirectoryView !== 'albums') return;
    var box = document.getElementById('home-directory-grid');
    var description = document.getElementById('home-directory-description');
    var count = document.getElementById('home-directory-count');
    if (!box) return;

    if (description) description.textContent = fxLanguage === 'en'
        ? 'Albums, EPs and singles with published metadata. These cards are informational; audio remains in FX Media.'
        : 'Альбомы, EP и синглы с опубликованными данными. Пока это информационные карточки, аудио хранится отдельно в Медиа.';
    var query = homeDirectorySearchValue();
    var source = Array.isArray(items) ? items : [];
    var filtered = source.filter(function(item) {
        if (!query) return true;
        var haystack = [item.title, item.artist_name, item.release_type, item.release_date]
            .join(' ').toLocaleLowerCase();
        return haystack.indexOf(query) !== -1;
    });

    if (count) count.textContent = fxLanguage === 'en'
        ? filtered.length + ' releases'
        : 'Релизов: ' + filtered.length;

    if (!filtered.length) {
        var message = fxHomeDirectoryReleases.loading
            ? (fxLanguage === 'en' ? 'Loading releases…' : 'Загружаем альбомы…')
            : fxHomeDirectoryReleases.error
                ? (fxLanguage === 'en' ? 'Could not load releases' : 'Не удалось загрузить релизы')
                : (fxLanguage === 'en' ? 'No releases found' : 'Релизы не найдены');
        var detail = fxHomeDirectoryReleases.error || (query
            ? (fxLanguage === 'en' ? 'Try another search.' : 'Измени поисковый запрос.')
            : (fxLanguage === 'en' ? 'Published FX release cards will appear here.' : 'Опубликованные карточки релизов появятся здесь.'));
        renderHomeDirectoryEmpty(message, detail);
        return;
    }

    box.replaceChildren();
    filtered.forEach(function(item) {
        if (!item || !item.public_id) return;
        var card = document.createElement('button');
        card.type = 'button';
        card.className = 'home-directory-release-card';
        card.setAttribute('aria-label', [item.title, item.artist_name].filter(Boolean).join(' — '));

        var image = document.createElement('img');
        image.loading = 'lazy';
        image.alt = '';
        image.src = item.artwork_url || defaultCover;
        image.onerror = function() { this.onerror = null; this.src = defaultCover; };

        var title = document.createElement('span');
        title.className = 'home-directory-release-name';
        title.textContent = item.title || (fxLanguage === 'en' ? 'Untitled release' : 'Без названия');

        var artist = document.createElement('span');
        artist.className = 'home-directory-release-meta';
        artist.textContent = item.artist_name || (fxLanguage === 'en' ? 'Unknown artist' : 'Исполнитель не указан');

        var typeLabels = {
            album: fxLanguage === 'en' ? 'Album' : 'Альбом',
            ep: 'EP',
            single: fxLanguage === 'en' ? 'Single' : 'Сингл',
            compilation: fxLanguage === 'en' ? 'Compilation' : 'Сборник',
            mixtape: fxLanguage === 'en' ? 'Mixtape' : 'Микстейп',
            soundtrack: fxLanguage === 'en' ? 'Soundtrack' : 'Саундтрек',
            other: fxLanguage === 'en' ? 'Release' : 'Релиз'
        };
        var meta = document.createElement('span');
        meta.className = 'home-directory-release-meta';
        meta.textContent = [
            typeLabels[item.release_type] || item.release_type || '',
            item.release_date || '',
            (Number(item.track_count) || 0) + (fxLanguage === 'en' ? ' tracks' : ' треков')
        ].filter(Boolean).join(' · ');

        card.append(image, title, artist, meta);
        card.addEventListener('click', function() { openHomeCatalogRelease(item.public_id); });
        box.appendChild(card);
    });
}

function openHomeCatalogRelease(publicId) {
    if (!publicId) return;
    fxCatalogReturnTab = 'home';
    fxCatalogReturnHomeView = fxHomeDirectoryView;
    switchTab('media', { skipMediaRefresh: true });
    openFxCatalogRelease(publicId);
}

function toggleAccountSettings(showSettings) {
    var profileView = document.getElementById('account-profile-view');
    var settingsView = document.getElementById('account-settings-view');
    if (!profileView || !settingsView) return;

    var show = (typeof showSettings === 'boolean')
        ? showSettings
        : settingsView.style.display === 'none';

    profileView.style.display = show ? 'none' : 'block';
    settingsView.style.display = show ? 'block' : 'none';

    var title = document.getElementById('page-title');
    if (title) title.textContent = show
        ? (fxLanguage === 'en' ? 'Settings' : 'Настройки')
        : (fxLanguage === 'en' ? 'Account' : 'Аккаунт');
}
function switchTab(tab, options) {
    if (tab === 'settings') tab = 'account';
    var now = Date.now();
    if (fxLastNavPress === tab && now - fxLastNavPressAt <= 420) {
        fxLastNavPress = '';
        fxLastNavPressAt = 0;
        scrollAppToTop();
        return;
    }
    fxLastNavPress = tab;
    fxLastNavPressAt = now;

    activeTab = tab;
    if (tab === 'home') startHomeCatalogArtistsAutoRefresh();
    else stopHomeCatalogArtistsAutoRefresh();
    document.getElementById('page-title').style.display = 'block';
    closeHomeSectionMenu();
    var tabs = ['home', 'notes', 'media', 'account'];
    tabs.forEach(function(t) {
        var el = document.getElementById('tab-' + t);
        if (el) el.style.display = (t === tab) ? 'block' : 'none';
        var navEl = document.getElementById('nav-' + t);
        if (navEl) navEl.classList.toggle('active', t === tab);
    });

    if (tab === 'home') {
        var mainHeader = document.querySelector('.header');
        if (mainHeader) mainHeader.style.display = 'flex';
        loadHomeMusicFeed(false);
        loadHomeYouTubeFeaturedChannels(false);
        loadHomeReleases(false);
        loadHomeCatalogArtists(false);
        loadHomeFollowedArtists(false);
        loadHomeYouTubeVideos(false);
    }

    if (tab === 'media') {
        backToMainMedia();
        // Catalog Admin may have changed canonical metadata while this app was open.
        // Refresh the personal library whenever the user returns to Media.
        if (!(options && options.skipMediaRefresh)) loadTgMedia(true);
    }
    if (tab === 'account') {
        var friendsView = document.getElementById('account-friends-view');
        var publicView = document.getElementById('account-public-view');
        if (friendsView) friendsView.style.display = 'none';
        if (publicView) publicView.style.display = 'none';
        toggleAccountSettings(false);
        renderProfile();
    }

    var titles = { home: 'Главная', media: 'Медиа', notes: 'Коллекция', account: 'Аккаунт' };
    document.getElementById('page-title').innerText = titles[tab] || 'FXMusic';
    document.getElementById('header-btns').style.display = tab === 'account' ? 'none' : 'flex';
    document.getElementById('header-search-btn').style.display = tab === 'account' ? 'none' : 'inline-flex';
    document.getElementById('header-add-btn').style.display = tab === 'home' ? 'none' : 'inline-flex';
    document.getElementById('header-add-btn').classList.toggle('collection-add-action', tab === 'notes');
    document.getElementById('header-section-trigger').style.display = tab === 'home' ? 'inline-flex' : 'none';
    document.getElementById('search-wrap').classList.remove('open');
    document.getElementById('header-search-btn').setAttribute('aria-expanded', 'false');
    document.getElementById('search-input').value = '';
    document.getElementById('search-input').placeholder = 'Поиск по названию, артисту или тегу...';
    if (tab === 'home') setHomeDirectoryView('home');

    renderCurrentTab();
    applyLanguage(fxLanguage);
    syncTelegramPlayerBackButton();
    if (tab === 'home') loadHomeFxRecommendations(false);
}

function toggleSearch() {
    if (activeTab === 'home' && fxHomeDirectoryView === 'home') {
        setHomeDirectoryView('artists');
    }
    var w = document.getElementById('search-wrap');
    w.classList.toggle('open');
    var input = document.getElementById('search-input');
    var searchButton = document.getElementById('header-search-btn');
    if (searchButton) searchButton.setAttribute('aria-expanded', w.classList.contains('open') ? 'true' : 'false');
    if (w.classList.contains('open')) {
        if (activeTab === 'notes') {
            input.placeholder = fxLanguage === 'en' ? 'Search Collection…' : 'Поиск в коллекции…';
        } else if (activeTab === 'media') {
            input.placeholder = fxLanguage === 'en' ? 'Search Media…' : 'Поиск по медиа…';
        } else {
            input.placeholder = fxHomeDirectoryView === 'albums'
                ? (fxLanguage === 'en' ? 'Search albums and releases…' : 'Поиск альбомов и релизов…')
                : (fxLanguage === 'en' ? 'Search artists…' : 'Поиск исполнителей…');
        }
        input.focus();
    } else {
        input.value = '';
        renderCurrentTab();
    }
}

function onAddClick() {
    if (activeTab === 'notes') {
        // The Collection tab creates a collection card for the selected category.
        // Personal playlists are created only from the Media tab.
        openNoteModal();
    } else if (currentPl === 'playlists') {
        openPlaylistModal();
    } else {
        openVideoModal();
    }
}

function renderCurrentTab() {
    if (activeTab === 'home') {
        if (fxHomeDirectoryView === 'artists') {
            renderHomeArtistsDirectory(fxHomeCatalogArtists.items);
            fxSearchHomeCatalogArtists(document.getElementById('search-input').value || '');
        } else if (fxHomeDirectoryView === 'albums') {
            renderHomeDirectoryReleases(fxHomeDirectoryReleases.items);
        }
    } else if (activeTab === 'media') {
        if (currentPl === 'playlists') renderPlaylistsGrid();
        else renderMediaList();
    } else if (activeTab === 'notes') {
        renderNotesList();
    }
    applyLanguage(fxLanguage);
}

// --- НАСТРОЙКИ И UI ---
function seekAudio(val) {
    var pct = Math.min(100, Math.max(0, Number(val) || 0)) / 100;
    var kind = window._fxPlaybackKind || 'audio';
    var video = document.getElementById('tg-video');

    if (kind === 'tg_video' && video && Number.isFinite(video.duration) && video.duration > 0) {
        try { video.currentTime = pct * video.duration; } catch (e) {}
        return;
    }

    if (kind === 'yt' && vkPlayerObj && typeof vkPlayerObj.getDuration === 'function' && typeof vkPlayerObj.seek === 'function') {
        try {
            var vkDuration = Number(vkPlayerObj.getDuration());
            if (Number.isFinite(vkDuration) && vkDuration > 0) {
                vkPlayerObj.seek(pct * vkDuration);
                return;
            }
        } catch (e) {}
    }

    if (audio && Number.isFinite(audio.duration) && audio.duration > 0) {
        try { audio.currentTime = pct * audio.duration; } catch (e) {}
    }
}

function updateBufferedTimeline(mediaElement, current, total) {
    var bufferLine = document.getElementById('big-buffer-line');
    var playedLine = document.getElementById('big-played-line');
    if (!bufferLine && !playedLine) return;

    var playedPercent = Number.isFinite(current) && total > 0
        ? Math.max(0, Math.min(100, current / total * 100)) : 0;
    var bufferedPercent = playedPercent;
    if (mediaElement && mediaElement.buffered && total > 0) {
        try {
            for (var i = 0; i < mediaElement.buffered.length; i++) {
                var start = mediaElement.buffered.start(i);
                var end = mediaElement.buffered.end(i);
                if (current >= start - 0.25 && current <= end + 0.25) {
                    bufferedPercent = Math.max(bufferedPercent, end / total * 100);
                }
            }
        } catch (e) {}
    }
    bufferedPercent = Math.max(playedPercent, Math.min(100, bufferedPercent));
    if (bufferLine) bufferLine.style.width = bufferedPercent + '%';
    if (playedLine) playedLine.style.width = playedPercent + '%';
}

function updatePlaybackTimeline(currentTime, duration) {
    var current = Number(currentTime);
    var total = Number(duration);
    if (!Number.isFinite(current) || !Number.isFinite(total) || total <= 0) return;

    current = Math.max(0, Math.min(current, total));
    var percent = Math.max(0, Math.min(100, (current / total) * 100));
    var seek = document.getElementById('big-seek');
    var currentLabel = document.getElementById('big-cur');
    var durationLabel = document.getElementById('big-dur');
    var miniProgress = document.getElementById('mini-progress');
    var activeMedia = window._fxPlaybackKind === 'tg_video'
        ? document.getElementById('tg-video') : audio;

    if (seek) seek.value = String(percent);
    if (currentLabel) currentLabel.textContent = fmtTime(current);
    if (durationLabel) durationLabel.textContent = fmtTime(total);
    if (miniProgress) miniProgress.style.width = percent + '%';
    updateBufferedTimeline(activeMedia, current, total);
    updateMediaSessionPosition(current, total);

    var track = currentList && currentList[idx];
    if (track && !getTrackDuration(track)) {
        saveTrackDuration(track, total);
    }
}

function configureFullPlayerMedia(kind, openAutomatically) {
    var full = document.getElementById('full-player');
    var cover = document.getElementById('big-cover');
    var tgBox = document.getElementById('tg-vid-box');
    var vkBox = document.getElementById('yt-container');
    var isTelegramVideo = kind === 'tg_video';
    var isVkVideo = kind === 'yt';
    var isVideo = isTelegramVideo || isVkVideo;

    if (full) {
        full.classList.toggle('video-mode', isVideo);
        if (openAutomatically && isVideo) full.classList.add('open');
    }
    if (cover) cover.style.display = isVideo ? 'none' : '';
    if (tgBox) tgBox.style.display = isTelegramVideo ? 'block' : 'none';
    if (vkBox) vkBox.style.display = isVkVideo ? 'block' : 'none';
    var pipButton = document.getElementById('video-pip-btn');
    if (pipButton) {
        pipButton.style.display = (isTelegramVideo && document.pictureInPictureEnabled &&
            document.getElementById('tg-video') &&
            typeof document.getElementById('tg-video').requestPictureInPicture === 'function') ? 'inline-flex' : 'none';
    }

    if (isTelegramVideo) fitTelegramVideoStage();
}

function fitTelegramVideoStage() {
    var video = document.getElementById('tg-video');
    var box = document.getElementById('tg-vid-box');
    var full = document.getElementById('full-player');
    if (!video || !box || !full || !video.videoWidth || !video.videoHeight) return;

    var maxWidth = Math.max(1, full.clientWidth - 48);
    var maxHeight = Math.max(1, Math.min(window.innerHeight * 0.46, 420));
    var scale = Math.min(maxWidth / video.videoWidth, maxHeight / video.videoHeight);
    var width = Math.max(1, Math.round(video.videoWidth * scale));
    var height = Math.max(1, Math.round(video.videoHeight * scale));

    box.style.width = width + 'px';
    box.style.height = height + 'px';
}

window.addEventListener('resize', fitTelegramVideoStage);

function fmtTime(sec) { var m = Math.floor(sec / 60), s = Math.floor(sec % 60); return m + ':' + (s < 10 ? '0' : '') + s; }
function setTheme(t) {
    document.body.classList.toggle('amoled-theme', t === 'amoled');
    localStorage.setItem('fx_theme', t);
    document.getElementById('th-default').classList.toggle('active', t !== 'amoled');
    document.getElementById('th-amoled').classList.toggle('active', t === 'amoled');
}
function normalizeStartTab(tab) {
    if (tab === 'notes' || tab === 'collection') return 'collection';
    if (tab === 'playlists') return 'playlists';
    if (tab === 'settings' || tab === 'account') return 'account';
    return 'home';
}
function setStartTab(tab) {
    tab = normalizeStartTab(tab);
    localStorage.setItem('fx_start_tab', tab);
    updateStartButtons(tab);
}
function openConfiguredStartTab(tab) {
    tab = normalizeStartTab(tab);
    if (tab === 'collection') switchTab('notes');
    else if (tab === 'account') switchTab('account');
    else if (tab === 'playlists') {
        switchTab('media');
        selectMediaSection('playlists', fxLanguage === 'en' ? 'Playlists' : 'Плейлисты');
    } else {
        switchTab('home');
    }
}
function setDefaultLinkSvc(svc) {
    localStorage.setItem('fx_link_svc', svc);
    updateLinkSvcButtons(svc);
}

function updateLinkSvcButtons(svc) {
    ['vk', 'yt', 'ya', 'src'].forEach(function(k) {
        var b = document.getElementById('lnk-' + k);
        if (b) b.classList.toggle('active', k === svc);
    });
}

function fillNoteLink(svc) {
    var name = document.getElementById('note-name').value.trim();
    var q = encodeURIComponent(name);
    var inp = document.getElementById('note-link');
    if (!inp) return;
    if (svc === 'vk') inp.value = name ? (atob('aHR0cHM6Ly92ay5jb20vYXVkaW8/cT0=') + q) : '';
    else if (svc === 'yt') inp.value = name ? (atob('aHR0cHM6Ly9tdXNpYy55b3V0dWJlLmNvbS9zZWFyY2g/cT0=') + q) : '';
    else if (svc === 'ya') inp.value = name ? (atob('aHR0cHM6Ly9tdXNpYy55YW5kZXgucnUvc2VhcmNoP3RleHQ9') + q) : '';
    else if (svc === 'src') inp.value = window.lastFoundLink || inp.value;
    else if (svc === 'sc') inp.value = name ? ('https://soundcloud.com/search?q=' + q) : '';
    updateNoteSourcePreview();
}

function updateStartButtons(tab) {
    tab = normalizeStartTab(tab);
    var ids = { home:'st-home', collection:'st-notes', playlists:'st-playlists', account:'st-account' };
    Object.keys(ids).forEach(function(key) {
        var button = document.getElementById(ids[key]);
        if (button) button.classList.toggle('active', key === tab);
    });
}

// A full-size cover is looked up only when the user opens the full player.
// Small Telegram thumbnails remain in the track list and mini-player.
var largeCoverLookupInFlight = {};
function applyTrackCovers(track) {
    var smallCover = (track && (track.cover_small || track.cover)) || defaultCover;
    var largeCover = (track && track.cover_large) || smallCover;
    var mini = document.getElementById('mini-cover');
    var big = document.getElementById('big-cover');
    if (mini) mini.src = smallCover;
    if (big) {
        big.dataset.fallbackSrc = smallCover;
        big.onerror = function() {
            var fallback = this.dataset.fallbackSrc || defaultCover;
            if (this.src !== fallback) this.src = fallback;
        };
        big.src = largeCover;
    }
    var backdrop = document.getElementById('fp-dynamic-backdrop');
    if (backdrop) backdrop.src = largeCover || smallCover;
}

function resolveTelegramLargeCover(track) {
    if (!track || track.type !== 'tg_audio' || !track.id || track.cover_large || track.cover_lookup_requested) return;
    var mediaId = String(track.id);
    if (largeCoverLookupInFlight[mediaId]) return;
    track.cover_lookup_requested = true;

    var base = (SYNC_URL || 'https://cute1world.pythonanywhere.com').replace(/\/$/, '');
    largeCoverLookupInFlight[mediaId] = fetch(base + '/api/media-cover-large/' + encodeURIComponent(mediaId), {
        method: 'GET',
        headers: telegramAuthHeaders()
    }).then(function(response) {
        if (!response.ok) throw new Error('HTTP ' + response.status);
        return response.json();
    }).then(function(result) {
        if (result && result.status === 'ok' && result.cover_large) {
            track.cover_large = result.cover_large;
            track.cover_source = result.source || '';
            var active = currentList && currentList[idx];
            var full = document.getElementById('full-player');
            if (active && String(active.id) === mediaId && full && full.classList.contains('open')) {
                applyTrackCovers(active);
            }
        }
        // If no match was found, keep the Telegram thumbnail. The server
        // caches the lookup result to avoid repeating provider searches.
        return result;
    }).catch(function(error) {
        track.cover_lookup_requested = false;
        console.warn('Не удалось получить большую обложку:', error.message);
    }).then(function(result) {
        delete largeCoverLookupInFlight[mediaId];
        return result;
    }, function(error) {
        delete largeCoverLookupInFlight[mediaId];
        throw error;
    });
}

function updateFullPlayerSourceLabel() {
    var label = document.getElementById('big-source');
    if (!label) return;
    var q = getActiveQueue();
    label.textContent = (q && q.source) ? q.source : 'Медиатека';
}

function openCurrentTrackActions(event) {
    if (event) event.stopPropagation();
    syncActiveQueueAliases();
    var track = currentList && currentList[idx];
    if (!track) return;
    var q = getActiveQueue();
    openTrackActions(track, currentList, idx, {
    sourceName: (q && q.source) ? q.source : 'Медиатека',
    isCurrentTrack: true
});
}

var fxTelegramPlayerBackButtonBound = false;

function handleTelegramAppBack() {
    var queue = document.getElementById('queue-modal');
    if (queue && queue.classList.contains('open')) {
        closeQueue();
        return;
    }

    var youtubeOverlay = document.getElementById('youtube-directory-overlay');
    if (youtubeOverlay && youtubeOverlay.style.display === 'flex') {
        youtubeDirectoryBack();
        return;
    }

    var imageViewer = document.getElementById('image-viewer');
    if (imageViewer && imageViewer.classList.contains('open')) {
        closeImageViewer();
        return;
    }

    var actionSheet = document.getElementById('playlist-actions-sheet');
    if (actionSheet) {
        actionSheet.remove();
        return;
    }

    var visibleModal = [
        ['select-playlist-modal', closeSelectPlaylistModal],
        ['playlist-modal', closePlaylistModal],
        ['track-actions-modal', closeTrackActions],
        ['confirm-modal', closeConfirmModal],
        ['note-modal', closeNoteModal],
        ['video-modal', closeVideoModal]
    ];
    for (var i = 0; i < visibleModal.length; i++) {
        var modal = document.getElementById(visibleModal[i][0]);
        if (modal && modal.style.display === 'flex') {
            visibleModal[i][1]();
            return;
        }
    }

    var releaseModal = document.getElementById('release-modal');
    if (releaseModal && releaseModal.classList.contains('open')) {
        closeReleaseDetails();
        return;
    }

    var player = document.getElementById('full-player');
    if (player && player.classList.contains('open')) {
        closeFull();
        return;
    }

    var mediaBack = document.getElementById('media-back-header');
    if (activeTab === 'media' && mediaBack && mediaBack.style.display !== 'none') {
        backFromMediaSubpage();
        return;
    }

    var accountSettings = document.getElementById('account-settings-view');
    if (activeTab === 'account' && accountSettings && accountSettings.style.display !== 'none') {
        toggleAccountSettings(false);
        return;
    }

    var accountFriends = document.getElementById('account-friends-view');
    var accountPublic = document.getElementById('account-public-view');
    if (activeTab === 'account') {
        if (accountFriends && accountFriends.style.display !== 'none') {
            accountFriends.style.display = 'none';
            renderProfile();
            return;
        }
        if (accountPublic && accountPublic.style.display !== 'none') {
            accountPublic.style.display = 'none';
            renderProfile();
            return;
        }
    }

    var search = document.getElementById('search-wrap');
    if (search && search.classList.contains('open')) {
        toggleSearch();
        return;
    }

    if (activeTab !== 'home') {
        switchTab('home');
    }
}

function syncTelegramPlayerBackButton() {
    var webApp = window.Telegram && Telegram.WebApp;
    var backButton = webApp && webApp.BackButton;
    if (!backButton || typeof backButton.show !== 'function' || typeof backButton.hide !== 'function') return;

    if (!fxTelegramPlayerBackButtonBound && typeof backButton.onClick === 'function') {
        backButton.onClick(function() {
            handleTelegramAppBack();
            syncTelegramPlayerBackButton();
        });
        fxTelegramPlayerBackButtonBound = true;
    }

    var platform = String(webApp.platform || '').toLowerCase();
    var isPhone = platform === 'android' || platform === 'ios' ||
        !!(window.matchMedia && window.matchMedia('(max-width: 600px)').matches);
    if (!isPhone) {
        backButton.hide();
        return;
    }

    var queue = document.getElementById('queue-modal');
    var youtubeOverlay = document.getElementById('youtube-directory-overlay');
    var imageViewer = document.getElementById('image-viewer');
    var player = document.getElementById('full-player');
    var releaseModal = document.getElementById('release-modal');
    var mediaBack = document.getElementById('media-back-header');
    var accountSettings = document.getElementById('account-settings-view');
    var hasVisibleModal = Array.prototype.some.call(
        document.querySelectorAll('.modal'),
        function(modal) { return modal.style.display === 'flex'; }
    );
    var hasAccountSubpage = activeTab === 'account' && (
        (accountSettings && accountSettings.style.display !== 'none') ||
        (document.getElementById('account-friends-view') &&
            document.getElementById('account-friends-view').style.display !== 'none') ||
        (document.getElementById('account-public-view') &&
            document.getElementById('account-public-view').style.display !== 'none')
    );
    var canGoBack = !!(
        (queue && queue.classList.contains('open')) ||
        (youtubeOverlay && youtubeOverlay.style.display === 'flex') ||
        (imageViewer && imageViewer.classList.contains('open')) ||
        hasVisibleModal ||
        (player && player.classList.contains('open')) ||
        (releaseModal && releaseModal.classList.contains('open')) ||
        (mediaBack && activeTab === 'media' && mediaBack.style.display !== 'none') ||
        hasAccountSubpage ||
        (document.getElementById('search-wrap') &&
            document.getElementById('search-wrap').classList.contains('open')) ||
        activeTab !== 'home'
    );
    if (canGoBack) backButton.show();
    else backButton.hide();
}

function openFull() {
    var full = document.getElementById('full-player');
    if (full) full.classList.add('open');
    syncTelegramPlayerBackButton();

    var currentTrack = currentList && currentList[idx];
    if (!currentTrack) {
        configureFullPlayerMedia('audio', false);
        return;
    }

    var mediaKind = currentTrack.type === 'tg_video' ? 'tg_video' : (currentTrack.type === 'yt' ? 'yt' : 'audio');
    configureFullPlayerMedia(mediaKind, false);

    if (mediaKind === 'audio') {
        applyTrackCovers(currentTrack);
        resolveTelegramLargeCover(currentTrack);
    } else if (mediaKind === 'tg_video') {
        fitTelegramVideoStage();
    }
}

function closeFull() {
    var full = document.getElementById('full-player');
    if (full) full.classList.remove('open');
    syncTelegramPlayerBackButton();
}
function initializeFullPlayerSwipe() {
    var handle = document.getElementById('full-player-handle');
    if (!handle || handle.dataset.fxSwipeBound) return;
    handle.dataset.fxSwipeBound = '1';
    var startX = 0, startY = 0, tracking = false;
    handle.addEventListener('touchstart', function(event) {
        if (!event.touches || !event.touches.length) return;
        startX = event.touches[0].clientX;
        startY = event.touches[0].clientY;
        tracking = true;
    }, {passive:true});
    handle.addEventListener('touchend', function(event) {
        if (!tracking || !event.changedTouches || !event.changedTouches.length) return;
        tracking = false;
        var dx = event.changedTouches[0].clientX - startX;
        var dy = event.changedTouches[0].clientY - startY;
        if (dy > 78 && Math.abs(dx) < 70) closeFull();
    }, {passive:true});
}
function openVideoModal() { document.getElementById('video-modal').style.display = 'flex'; 
    applyLanguage(fxLanguage);
}
function closeVideoModal() { document.getElementById('video-modal').style.display = 'none'; }

function onNoteNameInput(input) {
    var kind = document.getElementById('note-kind');
    if (kind && (kind.value === 'youtube_channel' || kind.value === 'youtube_video')) return;
    searchCatalog(input ? input.value : '');
}

function updateNoteKindControls() {
    var kindEl = document.getElementById('note-kind');
    if (!kindEl) return;
    var isChannel = kindEl.value === 'youtube_channel';
    var isVideo = kindEl.value === 'youtube_video';
    kindEl.disabled = isVideo && !!document.getElementById('note-edit-id').value;
    var name = document.getElementById('note-name');
    var link = document.getElementById('note-link');
    var linkLabel = document.getElementById('note-link-label');
    var resolveButton = document.getElementById('note-youtube-resolve-btn');
    var apiResults = document.getElementById('api-results');
    var statusWrap = document.getElementById('note-music-status-wrap');
    var tag = document.getElementById('note-tag');
    var review = document.getElementById('note-review');
    var quickTools = document.getElementById('note-link-quick-tools');
    var extras = document.getElementById('note-extra-sources');
    var addSource = document.getElementById('note-add-source-btn');

    if (name) name.placeholder = isChannel
        ? (fxLanguage === 'en' ? 'Channel name (filled automatically)' : 'Название канала (заполнится автоматически)')
        : (isVideo
            ? (fxLanguage === 'en' ? 'Video title' : 'Название видео')
            : (fxLanguage === 'en' ? 'Enter artist or album to search…' : 'Введи артиста или альбом для поиска...'));
    if (link) link.placeholder = isChannel
        ? (fxLanguage === 'en' ? 'https://www.youtube.com/@channel or @channel' : 'https://www.youtube.com/@channel или @channel')
        : (fxLanguage === 'en' ? 'Spotify, VK, YouTube or other service link' : 'Ссылка на Spotify, VK, YouTube и другие сервисы');
    if (linkLabel) linkLabel.textContent = isChannel
        ? (fxLanguage === 'en' ? 'YouTube channel link or @handle' : 'Ссылка на YouTube-канал или @handle')
        : (fxLanguage === 'en' ? 'External link' : 'Ссылка на Spotify, VK, YouTube и другие сервисы');
    if (resolveButton) resolveButton.style.display = isChannel ? 'block' : 'none';
    if (apiResults) apiResults.style.display = (isChannel || isVideo) ? 'none' : apiResults.style.display;
    if (statusWrap) statusWrap.style.display = isChannel ? 'none' : 'flex';
    var score = document.getElementById('note-score');
    if (score) score.style.display = '';
    if (tag) tag.style.display = (isChannel || isVideo) ? 'none' : '';
    var reviewLabel = document.getElementById('note-review-label');
    if (reviewLabel) reviewLabel.textContent = isVideo
        ? (fxLanguage === 'en' ? 'VIDEO DESCRIPTION' : 'ОПИСАНИЕ ВИДЕО')
        : (fxLanguage === 'en' ? 'YOUR REVIEW' : 'ТВОЯ РЕЦЕНЗИЯ');
    if (review) {
        review.style.display = isChannel ? 'none' : '';
        review.placeholder = isVideo
            ? (fxLanguage === 'en' ? 'Video description (optional)' : 'Описание видео (необязательно)')
            : (fxLanguage === 'en' ? 'Write your review of this release…' : 'Напиши свою рецензию на этот релиз...');
    }
    if (link) link.style.display = isVideo ? 'none' : '';
    if (linkLabel) linkLabel.style.display = isVideo ? 'none' : 'block';
    var sourcePreview = document.getElementById('note-source-preview');
    if (sourcePreview && (isChannel || isVideo)) sourcePreview.style.display = 'none';
    if (quickTools) quickTools.style.display = (isChannel || isVideo) ? 'none' : 'flex';
    if (extras) extras.style.display = (isChannel || isVideo) ? 'none' : '';
    if (addSource) addSource.style.display = (isChannel || isVideo) ? 'none' : '';
    var statusSelect = document.getElementById('note-status');
    if (statusSelect) {
        var listening = statusSelect.querySelector('option[value="listen"]');
        var finished = statusSelect.querySelector('option[value="done"]');
        if (listening) listening.textContent = isVideo
            ? (fxLanguage === 'en' ? '▶ Watching' : '▶ Смотрю')
            : (fxLanguage === 'en' ? '🎧 Listening' : '🎧 Слушаю');
        if (finished) finished.textContent = isVideo
            ? (fxLanguage === 'en' ? '✅ Watched' : '✅ Просмотрено')
            : (fxLanguage === 'en' ? '✅ Played' : '✅ Прослушано');
    }
    updateNoteSourceControls();
    updateNoteSourcePreview();
    if (isVideo) {
        if (link) link.style.display = 'none';
        if (linkLabel) linkLabel.style.display = 'none';
        if (sourcePreview) sourcePreview.style.display = 'none';
        if (quickTools) quickTools.style.display = 'none';
        if (extras) extras.style.display = 'none';
        if (addSource) addSource.style.display = 'none';
    }
}

function resolveYouTubeChannelFromForm() {
    var input = document.getElementById('note-link');
    var button = document.getElementById('note-youtube-resolve-btn');
    var url = String(input ? input.value : '').trim();
    if (!url) {
        alert(fxLanguage === 'en' ? 'Paste a YouTube channel URL or @handle first.' : 'Сначала вставь ссылку на YouTube-канал или @handle.');
        return;
    }
    if (!SYNC_URL || !window.Telegram || !Telegram.WebApp || !Telegram.WebApp.initData) {
        alert(fxLanguage === 'en' ? 'Open FX inside Telegram to resolve the channel.' : 'Открой FX внутри Telegram, чтобы определить канал.');
        return;
    }
    if (button) {
        button.disabled = true;
        button.textContent = fxLanguage === 'en' ? 'Searching channel…' : 'Ищем канал…';
    }

    fetch(SYNC_URL.replace(/\/$/, '') + '/api/youtube/channel/resolve', {
        method: 'POST',
        headers: telegramAuthHeaders({ 'Content-Type': 'application/json' }),
        body: JSON.stringify({ url: url }),
        cache: 'no-store'
    }).then(function(response) {
        return response.json().catch(function() { return {}; }).then(function(result) {
            if (!response.ok || !result || result.status !== 'ok' || !result.item) {
                var error = new Error((result && result.message) || ('HTTP ' + response.status));
                error.code = result && result.code ? result.code : '';
                throw error;
            }
            return result.item;
        });
    }).then(function(item) {
        document.getElementById('note-name').value = item.title || '';
        document.getElementById('note-youtube-channel-id').value = item.channel_id || '';
        document.getElementById('note-youtube-handle').value = item.handle || '';
        document.getElementById('note-youtube-description').value = item.description || '';
        document.getElementById('note-link').value = item.channel_url || '';
        setNoteCoverUrl(item.image_url || '');
        updateNoteSourcePreview();
        if (button) button.textContent = fxLanguage === 'en' ? '✓ Channel found' : '✓ Канал найден';
    }).catch(function(error) {
        var message = error && error.code === 'YOUTUBE_API_NOT_CONFIGURED'
            ? (fxLanguage === 'en'
                ? 'The server needs YOUTUBE_API_KEY in private_config.py.'
                : 'На сервере нужен YOUTUBE_API_KEY в private_config.py.')
            : String(error && error.message ? error.message : error);
        alert(message);
        if (button) button.textContent = fxLanguage === 'en' ? 'Find channel and load avatar' : 'Найти канал и загрузить аватарку';
    }).finally(function() {
        if (button) button.disabled = false;
    });
}

function setNoteCoverUrl(value) {
    var url = String(value || '').trim();
    var hidden = document.getElementById('note-cover');
    var input = document.getElementById('note-cover-url');
    var wrap = document.getElementById('note-cover-preview-wrap');
    var image = document.getElementById('note-cover-preview');

    if (hidden) hidden.value = url;
    if (input && input.value !== url) input.value = url;
    if (!wrap || !image) return;

    if (!url) {
        image.removeAttribute('src');
        wrap.style.display = 'none';
        return;
    }

    image.onload = function() { wrap.style.display = 'flex'; };
    image.onerror = function() { wrap.style.display = 'none'; };
    image.src = url;
}

function openNoteModal() {
    if (collectionFilter === 'youtube_video') {
        alert(fxLanguage === 'en'
            ? 'Save videos from the New videos section on Home.'
            : 'Добавляй видео через кнопку Коллекции в блоке «Новые видео» на Главной.');
        return;
    }
    document.getElementById('note-modal-title').innerText = fxLanguage === 'en' ? 'New card' : 'Новая карточка';
    document.getElementById('note-edit-id').value = '';
    document.getElementById('note-name').value = '';
    document.getElementById('note-status').value = 'plan';
    document.getElementById('note-score').value = '';
    document.getElementById('note-tag').value = '';
    document.getElementById('note-link').value = '';
    document.getElementById('note-review').value = '';
    document.getElementById('note-kind').value = ['album','single','playlist','youtube_channel'].indexOf(collectionFilter) !== -1 ? collectionFilter : 'artist';
    document.getElementById('note-youtube-channel-id').value = '';
    document.getElementById('note-youtube-handle').value = '';
    document.getElementById('note-youtube-description').value = '';
    clearNoteAdditionalSources();
    updateNoteSourcePreview();
    setNoteCoverUrl('');
    document.getElementById('note-modal').style.display = 'flex';
    document.getElementById('api-results').style.display = 'none';
    updateNoteKindControls();
    applyLanguage(fxLanguage);
}
function closeNoteModal() {
    setNoteCoverUrl('');
    document.getElementById('note-youtube-channel-id').value = '';
    document.getElementById('note-youtube-handle').value = '';
    document.getElementById('note-youtube-description').value = '';
    document.getElementById('api-results').style.display = 'none';
    document.getElementById('note-modal').style.display = 'none';
}

// --- ЗАМЕТКИ ---
function editNote(id) {
    var item = savedTracks.find(function(t) { return String(t.id) === String(id); });
    if (!item) return;
    document.getElementById('note-modal-title').innerText = fxLanguage === 'en' ? 'Edit card' : 'Редактировать карточку';
    document.getElementById('note-edit-id').value = item.id;
    document.getElementById('note-name').value = item.title || '';
    document.getElementById('note-status').value = item.status || (item.done ? 'done' : 'plan');
    document.getElementById('note-score').value = item.score || '';
    document.getElementById('note-tag').value = item.artist || '';
    document.getElementById('note-link').value = item.url || '';
    document.getElementById('note-review').value = item.review || '';
    document.getElementById('note-kind').value = item.collectionType === 'external_album' ? 'playlist' : (item.collectionType || 'artist');
    document.getElementById('note-youtube-channel-id').value = item.youtubeChannelId || '';
    document.getElementById('note-youtube-handle').value = item.youtubeHandle || '';
    document.getElementById('note-youtube-description').value = item.youtubeDescription || '';
    setNoteAdditionalSources(item);
    updateNoteSourcePreview();
    setNoteCoverUrl(item.cover || '');
    document.getElementById('note-modal').style.display = 'flex';
    updateNoteKindControls();
    applyLanguage(fxLanguage);
}

function saveNote() {
    var editId = document.getElementById('note-edit-id').value;
    var name = document.getElementById('note-name').value.trim();
    var status = document.getElementById('note-status').value;
    var score = document.getElementById('note-score').value;
    var tag = document.getElementById('note-tag').value.trim();
    var collectionType = document.getElementById('note-kind').value || 'artist';
    var youtubeChannelId = document.getElementById('note-youtube-channel-id').value.trim();
    var youtubeHandle = document.getElementById('note-youtube-handle').value.trim();
    var youtubeDescription = document.getElementById('note-youtube-description').value.trim();
    var sourceEntries = collectNoteSourceEntriesFromForm();
    var link = sourceEntries.length ? sourceEntries[0].url : '';
    var coverInput = document.getElementById('note-cover-url');
    var cover = String((coverInput && coverInput.value) || document.getElementById('note-cover').value || '').trim();
    var review = document.getElementById('note-review').value.trim();
    var isYouTubeChannel = collectionType === 'youtube_channel';
    var isYouTubeVideo = collectionType === 'youtube_video';
    var sourceInfo = sourceEntries.length ? getCollectionSourceInfo(sourceEntries[0].url, sourceEntries[0].provider) : null;

    if (!name) {
        alert(fxLanguage === 'en' ? 'Enter a name or title!' : 'Введи имя артиста или название!');
        return;
    }
    if (cover && !/^https:\/\/\S+$/i.test(cover)) {
        alert(fxLanguage === 'en'
            ? 'The cover URL must be a direct HTTPS image link.'
            : 'Укажи прямую HTTPS-ссылку на изображение обложки.');
        return;
    }
    if (sourceEntries.some(function(source) { return !/^https:\/\/\S+$/i.test(source.url); })) {
        alert(fxLanguage === 'en'
            ? 'Every source must be an HTTPS link.'
            : 'Каждый источник должен быть HTTPS-ссылкой.');
        return;
    }

    if (isYouTubeVideo) {
        var existingVideo = editId ? savedTracks.find(function(item) {
            return item && String(item.id) === String(editId) &&
                item.collectionType === 'youtube_video' &&
                /^[A-Za-z0-9_-]{11}$/.test(String(item.youtubeVideoId || ''));
        }) : null;
        if (!existingVideo) {
            alert(fxLanguage === 'en'
                ? 'Save a video from the New videos section on Home first.'
                : 'Сначала сохрани видео из блока «Новые видео» на Главной.');
            return;
        }
        sourceEntries = getCollectionSourceEntries(existingVideo);
        link = existingVideo.url || link;
        cover = existingVideo.cover || cover;
        sourceInfo = getCollectionSourceInfo(link, 'youtube');
    }

    if (isYouTubeChannel) {
        var existingItem = editId ? savedTracks.find(function(item) {
            return item && String(item.id) === String(editId);
        }) : null;
        var isNewChannelCard = !existingItem || existingItem.collectionType !== 'youtube_channel';
        var followedChannelCount = savedTracks.filter(function(item) {
            return item && item.type === 'note' && item.collectionType === 'youtube_channel';
        }).length;
        if (isNewChannelCard && followedChannelCount >= 20) {
            alert(fxLanguage === 'en'
                ? 'You can follow up to 20 YouTube channels in the current version.'
                : 'В текущей версии можно отслеживать не более 20 YouTube-каналов.');
            return;
        }
        if (!/^UC[A-Za-z0-9_-]{22}$/.test(youtubeChannelId)) {
            alert(fxLanguage === 'en'
                ? 'First paste the YouTube channel link and tap “Find channel”.'
                : 'Сначала вставь ссылку на YouTube-канал и нажми «Найти канал».');
            return;
        }
        if (!/^https:\/\/www\.youtube\.com\/channel\/UC[A-Za-z0-9_-]{22}$/i.test(link)) {
            alert(fxLanguage === 'en'
                ? 'Resolve the YouTube channel before saving it.'
                : 'Сначала определи YouTube-канал перед сохранением.');
            return;
        }
        var duplicate = savedTracks.find(function(item) {
            return item && item.type === 'note' &&
                item.collectionType === 'youtube_channel' &&
                String(item.youtubeChannelId || '') === youtubeChannelId &&
                String(item.id) !== String(editId || '');
        });
        if (duplicate) {
            alert(fxLanguage === 'en'
                ? 'This YouTube channel is already in your Collection.'
                : 'Этот YouTube-канал уже есть в твоей Коллекции.');
            return;
        }
        status = 'follow';
        score = '';
        tag = '';
        review = '';
        sourceEntries = [{ url: link, provider: 'youtube' }];
        sourceInfo = getCollectionSourceInfo(link, 'youtube');
    }

    var now = Date.now();
    if (editId) {
        savedTracks.forEach(function(t) {
            if (String(t.id) !== String(editId)) return;
            t.title = name;
            t.status = status;
            t.score = score;
            t.artist = tag;
            t.url = link;
            t.sources = sourceEntries;
            t.cover = cover;
            t.review = review;
            t.collectionType = collectionType;
            t.sourceProvider = sourceInfo ? sourceInfo.id : '';
            t.visibility = t.visibility || 'private';
            if (isYouTubeChannel) {
                t.youtubeChannelId = youtubeChannelId;
                t.youtubeHandle = youtubeHandle;
                t.youtubeDescription = youtubeDescription;
            } else if (isYouTubeVideo) {
                t.youtubeVideoDescription = review;
            } else {
                delete t.youtubeChannelId;
                delete t.youtubeHandle;
                delete t.youtubeDescription;
            }
            t.updatedAt = now;
        });
    } else {
        var newItem = {
            id: now,
            type: 'note',
            collectionType: collectionType,
            title: name,
            status: status,
            score: score,
            artist: tag,
            pl: 'notes',
            url: link,
            sources: sourceEntries,
            cover: cover,
            review: review,
            sourceProvider: sourceInfo ? sourceInfo.id : '',
            visibility: 'private',
            createdAt: now,
            updatedAt: now
        };
        if (isYouTubeChannel) {
            newItem.youtubeChannelId = youtubeChannelId;
            newItem.youtubeHandle = youtubeHandle;
            newItem.youtubeDescription = youtubeDescription;
        }
        savedTracks.unshift(newItem);
    }
    saveCloudTracks();
    scheduleServerBackup();
    tracks = tgMediaTracks.concat(myMusic, savedTracks);
    closeNoteModal();
    renderNotesList();
    if (activeTab === 'home') loadHomeYouTubeVideos(true);
}

function closeConfirmModal() {
    document.getElementById('confirm-modal').style.display = 'none';
}

function deleteNote(id) {
    var item = savedTracks.find(function(t) { return String(t.id) === String(id); });
    var title = item ? cleanName(item.title) : (fxLanguage === 'en' ? 'this card' : 'эту карточку');

    document.getElementById('confirm-text').textContent = fxLanguage === 'en'
        ? 'Delete “' + title + '”?'
        : 'Точно удалить «' + title + '»?';
    document.getElementById('confirm-modal').style.display = 'flex';

    document.getElementById('confirm-ok-btn').onclick = function() {
        savedTracks = savedTracks.filter(function(t) { return String(t.id) !== String(id); });
        saveCloudTracks();
        scheduleServerBackup();
        tracks = tgMediaTracks.concat(myMusic, savedTracks);
        renderNotesList();
        closeConfirmModal();
    };
}

// --- УДАЛЕНИЕ ЗАМЕТКИ ИЗ КАРТОЧКИ RYM ---
function deleteNoteFromDetails() {
    // 1. Закрываем карточку
    closeReleaseDetails(); 
    
    // 2. Вызываем существующую функцию удаления (она покажет окно подтверждения "Точно удалить?")
    deleteNote(currentReleaseId); 
}

function deleteVideo(vid) { savedTracks = savedTracks.filter(function(t) { return t.ytId !== vid; }); saveCloudTracks(); tracks = tracks = tgMediaTracks.concat(myMusic, savedTracks); selectMediaSection(currentPl, document.getElementById('media-sub-title').innerText); }

function saveYtVideo() {
    var url = document.getElementById('yt-url-input').value.trim(), title = document.getElementById('yt-title-input').value.trim() || (fxLanguage === 'en' ? 'VK Video' : 'ВК Видео');
    var match = url.match(/video(-?\d+_\d+)/), videoId = match ? match.pop() : null;
    if (!videoId) { alert(fxLanguage === 'en' ? 'Could not recognize the link.' : 'Не удалось распознать ссылку!'); return; }
    savedTracks.push({ type: 'yt', title: title, artist: fxLanguage === 'en' ? 'VK Video' : 'ВК Видео', pl: 'youtube', ytId: videoId, custom: true });
    saveCloudTracks(); tracks = tracks = tgMediaTracks.concat(myMusic, savedTracks);
    document.getElementById('yt-url-input').value = ''; document.getElementById('yt-title-input').value = '';
    closeVideoModal(); selectMediaSection(currentPl, document.getElementById('media-sub-title').innerText);
}

// --- ПЕРЕКЛЮЧЕНИЕ ВИДА ЗАМЕТОК (Список / Сетка) ---
function toggleNoteView() {
    noteGrid = !noteGrid;
    try { localStorage.setItem('fx_collection_grid', noteGrid ? '1' : '0'); } catch (e) {}
    document.getElementById('notes-list').classList.toggle('grid-view', noteGrid);
    document.getElementById('view-btn').innerText = noteGrid ? '☰' : '⊞';
    renderNotesList();
}

function setNoteFilter(st, btn) {
    noteFilter = st;
    document.querySelectorAll('#note-pills .pill').forEach(function(b) { b.classList.remove('active'); });
    if (btn) btn.classList.add('active');
    renderNotesList();
}

var collectionSourceCatalog = {
    spotify: { id: 'spotify', name: 'Spotify', color: '#1DB954' },
    vk: { id: 'vk', name: 'VK Музыка', color: '#0077FF' },
    yandex: { id: 'yandex', name: 'Яндекс Музыка', color: '#F3C623' },
    youtube: { id: 'youtube', name: 'YouTube Music', color: '#FF0033' },
    deezer: { id: 'deezer', name: 'Deezer', color: '#A238FF' },
    soundcloud: { id: 'soundcloud', name: 'SoundCloud', color: '#FF5500' },
    apple: { id: 'apple', name: 'Apple Music', color: '#FA243C' },
    bandcamp: { id: 'bandcamp', name: 'Bandcamp', color: '#629AA9' },
    tidal: { id: 'tidal', name: 'Tidal', color: '#8AA3A8' },
    amazon: { id: 'amazon', name: 'Amazon Music', color: '#00A8E1' },
    other: { id: 'other', name: 'Внешний источник', color: '#8B93A1' }
};

function getCollectionSourceInfo(url, savedProvider) {
    var provider = String(savedProvider || '').toLowerCase();
    if (provider && collectionSourceCatalog[provider]) return collectionSourceCatalog[provider];

    var value = String(url || '').trim();
    if (!value) return null;
    try {
        var host = new URL(value).hostname.toLowerCase().replace(/^www\./, '');
        if (host === 'spotify.com' || host.endsWith('.spotify.com') || host === 'spotify.link') return collectionSourceCatalog.spotify;
        if (host === 'vk.com' || host.endsWith('.vk.com') || host === 'vk.ru' || host.endsWith('.vk.ru')) return collectionSourceCatalog.vk;
        if (host === 'music.yandex.ru' || host === 'music.yandex.com' || host === 'yandex.ru' || host.endsWith('.yandex.ru')) return collectionSourceCatalog.yandex;
        if (host === 'youtube.com' || host.endsWith('.youtube.com') || host === 'youtu.be') return collectionSourceCatalog.youtube;
        if (host === 'deezer.com' || host.endsWith('.deezer.com')) return collectionSourceCatalog.deezer;
        if (host === 'soundcloud.com' || host.endsWith('.soundcloud.com')) return collectionSourceCatalog.soundcloud;
        if (host === 'music.apple.com' || host === 'itunes.apple.com') return collectionSourceCatalog.apple;
        if (host === 'bandcamp.com' || host.endsWith('.bandcamp.com')) return collectionSourceCatalog.bandcamp;
        if (host === 'tidal.com' || host.endsWith('.tidal.com')) return collectionSourceCatalog.tidal;
        if (host === 'music.amazon.com' || host.endsWith('.music.amazon.com') || host === 'amazon.com') return collectionSourceCatalog.amazon;
        return collectionSourceCatalog.other;
    } catch (e) {
        return null;
    }
}

function getCollectionSourceEntries(item) {
    var entries = [];
    var seen = Object.create(null);
    function add(raw, fallbackProvider) {
        var url = '';
        var provider = fallbackProvider || '';
        if (typeof raw === 'string') {
            url = raw.trim();
        } else if (raw && typeof raw === 'object') {
            url = String(raw.url || '').trim();
            provider = raw.provider || provider;
        }
        if (!url) return;
        var key = url.toLowerCase();
        if (seen[key]) return;
        seen[key] = true;
        var info = getCollectionSourceInfo(url, provider);
        entries.push({ url: url, provider: info ? info.id : String(provider || '') });
    }

    if (item && item.url) add(item.url, item.sourceProvider);
    if (item && Array.isArray(item.sources)) {
        item.sources.forEach(function(source) { add(source, ''); });
    }
    return entries.slice(0, 4);
}

function collectNoteSourceEntriesFromForm() {
    var entries = [];
    var seen = Object.create(null);
    function add(url) {
        url = String(url || '').trim();
        if (!url || seen[url.toLowerCase()]) return;
        seen[url.toLowerCase()] = true;
        var info = getCollectionSourceInfo(url);
        entries.push({ url: url, provider: info ? info.id : '' });
    }
    var primary = document.getElementById('note-link');
    add(primary ? primary.value : '');
    var extras = document.querySelectorAll('#note-extra-sources input[data-note-source-url]');
    Array.prototype.forEach.call(extras, function(input) { add(input.value); });
    return entries.slice(0, 4);
}

function clearNoteAdditionalSources() {
    var container = document.getElementById('note-extra-sources');
    if (container) container.innerHTML = '';
    updateNoteSourceControls();
}

function addNoteSourceField(value) {
    var container = document.getElementById('note-extra-sources');
    if (!container) return;
    if (container.querySelectorAll('input[data-note-source-url]').length >= 3) return;

    var row = document.createElement('div');
    row.className = 'note-extra-source-row';
    var input = document.createElement('input');
    input.type = 'url';
    input.maxLength = 2000;
    input.placeholder = fxLanguage === 'en' ? 'Additional playlist link' : 'Дополнительная ссылка на плейлист';
    input.value = String(value || '');
    input.setAttribute('data-note-source-url', '1');
    input.addEventListener('input', updateNoteSourcePreview);

    var remove = document.createElement('button');
    remove.type = 'button';
    remove.textContent = '×';
    remove.setAttribute('aria-label', fxLanguage === 'en' ? 'Remove source' : 'Убрать источник');
    remove.onclick = function() {
        row.remove();
        updateNoteSourcePreview();
        updateNoteSourceControls();
    };
    row.appendChild(input);
    row.appendChild(remove);
    container.appendChild(row);
    updateNoteSourceControls();
    updateNoteSourcePreview();
}

function setNoteAdditionalSources(item) {
    var container = document.getElementById('note-extra-sources');
    if (!container) return;
    container.innerHTML = '';
    var entries = getCollectionSourceEntries(item || {});
    entries.slice(1).forEach(function(source) { addNoteSourceField(source.url); });
    updateNoteSourceControls();
}

function updateNoteSourceControls() {
    var kind = document.getElementById('note-kind');
    var button = document.getElementById('note-add-source-btn');
    var container = document.getElementById('note-extra-sources');
    if (!kind || !button || !container) return;
    var isPlaylist = kind.value === 'playlist' || kind.value === 'external_album';
    button.style.display = isPlaylist && container.querySelectorAll('input[data-note-source-url]').length < 3
        ? 'inline-flex' : 'none';
    container.style.display = isPlaylist ? 'block' : 'none';
}

function updateNoteSourcePreview() {
    var preview = document.getElementById('note-source-preview');
    if (!preview) return;
    var entries = collectNoteSourceEntriesFromForm();
    var names = [];
    var firstInfo = null;
    entries.forEach(function(entry) {
        var info = getCollectionSourceInfo(entry.url, entry.provider);
        if (!info) return;
        if (!firstInfo) firstInfo = info;
        if (names.indexOf(info.name) === -1) names.push(info.name);
    });
    if (!names.length) {
        preview.style.display = 'none';
        preview.textContent = '';
        return;
    }
    preview.style.display = 'flex';
    preview.style.setProperty('--source-color', firstInfo ? firstInfo.color : 'var(--accent)');
    preview.textContent = (fxLanguage === 'en' ? 'Source detected: ' : 'Источник: ') + names.join(' · ');
}

function renderCollectionCategoryCards() {
    var cards = document.querySelectorAll('#collection-category-cards [data-collection-type]');
    Array.prototype.forEach.call(cards, function(card) {
        card.classList.toggle('active', card.getAttribute('data-collection-type') === collectionFilter);
    });
    var channelButton = document.getElementById('collection-channels-shortcut');
    var channelCount = document.getElementById('collection-channel-count');
    var videoButton = document.getElementById('collection-videos-shortcut');
    var videoCount = document.getElementById('collection-video-count');
    var channelTotal = savedTracks.filter(function(item) {
        return item && item.type === 'note' && item.collectionType === 'youtube_channel';
    }).length;
    var videoTotal = savedTracks.filter(function(item) {
        return item && item.type === 'note' && item.collectionType === 'youtube_video';
    }).length;
    if (channelButton) channelButton.classList.toggle('active', collectionFilter === 'youtube_channel');
    if (channelCount) channelCount.textContent = channelTotal ? '(' + channelTotal + ')' : '';
    if (videoButton) videoButton.classList.toggle('active', collectionFilter === 'youtube_video');
    if (videoCount) videoCount.textContent = videoTotal ? '(' + videoTotal + ')' : '';
}

function setCollectionFilter(type) {
    if (['artist', 'album', 'single', 'playlist', 'youtube_channel', 'youtube_video'].indexOf(type) === -1) return;
    collectionFilter = type;
    if (type === 'youtube_channel' || type === 'youtube_video') noteFilter = 'all';
    renderCollectionCategoryCards();
    renderNotesList();
}

function renderCollectionPlaylists(box, query) {
    if (!box) return;
    var message = fxLanguage === 'en'
        ? 'Public playlists from Spotify, YouTube, VK and other services will appear here. Your personal playlists stay in Media.'
        : 'Здесь будут появляться публичные плейлисты из Spotify, YouTube, VK и других сервисов. Личные плейлисты находятся в разделе «Медиа».';
    var placeholder = document.createElement('div');
    placeholder.style.cssText = 'text-align:center;color:var(--text-sub);font-size:13px;line-height:1.5;padding:22px 16px;';
    placeholder.textContent = message;
    box.appendChild(placeholder);
}

function getCollectionStatusPresentation(status, isVideo) {
    var key = status || 'plan';
    var base = statusMap[key] || statusMap.plan;
    if (!isVideo) return base;
    var labels = {
        plan: fxLanguage === 'en' ? '📋 Planned' : '📋 В планах',
        listen: fxLanguage === 'en' ? '▶ Watching' : '▶ Смотрю',
        done: fxLanguage === 'en' ? '✅ Watched' : '✅ Просмотрено',
        fav: fxLanguage === 'en' ? '⭐ Favorites' : '⭐ Любимое',
        drop: fxLanguage === 'en' ? '🗑 Dropped' : '🗑 Брошено'
    };
    return { label: labels[key] || labels.plan, color: base.color };
}

function renderNotesList() {
    var box = document.getElementById('notes-list');
    if (!box) return;
    box.innerHTML = '';
    renderCollectionCategoryCards();

    var filters = document.getElementById('collection-note-filters');
    var queryInput = document.getElementById('search-input');
    var q = queryInput ? queryInput.value.toLowerCase().trim() : '';
    var isVideoCollection = collectionFilter === 'youtube_video';
    if (filters) filters.style.display = collectionFilter === 'youtube_channel' ? 'none' : 'flex';

    var filterLabels = isVideoCollection
        ? {
            all: fxLanguage === 'en' ? 'All' : 'Все',
            plan: fxLanguage === 'en' ? '📋 Planned' : '📋 В планах',
            listen: fxLanguage === 'en' ? '▶ Watching' : '▶ Смотрю',
            fav: fxLanguage === 'en' ? '⭐ Favorites' : '⭐ Любимое',
            done: fxLanguage === 'en' ? '✅ Watched' : '✅ Просмотрено',
            drop: fxLanguage === 'en' ? '🗑 Dropped' : '🗑 Брошено'
        }
        : {
            all: fxLanguage === 'en' ? 'All' : 'Все',
            plan: fxLanguage === 'en' ? '📋 Planned' : '📋 В планах',
            listen: fxLanguage === 'en' ? '🎧 Listening' : '🎧 Слушаю',
            fav: fxLanguage === 'en' ? '⭐ Favorites' : '⭐ Любимое',
            done: fxLanguage === 'en' ? '✅ Played' : '✅ Прослушано',
            drop: fxLanguage === 'en' ? '🗑 Dropped' : '🗑 Брошено'
        };
    document.querySelectorAll('#note-pills .pill').forEach(function(button) {
        var key = button.getAttribute('data-note-filter') || 'all';
        button.textContent = filterLabels[key] || filterLabels.all;
        button.classList.toggle('active', key === noteFilter);
    });

    box.classList.toggle('grid-view', noteGrid);
    var viewButton = document.getElementById('view-btn');
    if (viewButton) viewButton.innerText = noteGrid ? '☰' : '⊞';

    var notes = savedTracks.filter(function(x) {
        if (!x || x.type !== 'note') return false;
        var kind = x.collectionType || 'artist';
        if (kind === 'external_album') kind = 'playlist';
        if (kind !== collectionFilter) return false;
        var st = x.status || (x.done ? 'done' : 'plan');
        if (collectionFilter !== 'youtube_channel' && noteFilter !== 'all' && st !== noteFilter) return false;
        if (q && cleanName(x.title).toLowerCase().indexOf(q) === -1 &&
            (!x.artist || String(x.artist).toLowerCase().indexOf(q) === -1) &&
            (!x.youtubeHandle || String(x.youtubeHandle).toLowerCase().indexOf(q) === -1) &&
            (!x.youtubeChannelTitle || String(x.youtubeChannelTitle).toLowerCase().indexOf(q) === -1)) return false;
        return true;
    });

    notes.forEach(function(x) {
        var isYouTubeChannel = x.collectionType === 'youtube_channel';
        var isYouTubeVideo = x.collectionType === 'youtube_video';
        var stKey = x.status || (x.done ? 'done' : 'plan');
        var stObj = isYouTubeChannel
            ? { label: fxLanguage === 'en' ? 'Following on YouTube' : 'YouTube · Отслеживается', color: '#ff0033' }
            : getCollectionStatusPresentation(stKey, isYouTubeVideo);
        var isPlaylistCard = x.collectionType === 'playlist' || x.collectionType === 'external_album';
        var sourceEntries = getCollectionSourceEntries(x);
        var sourceInfos = sourceEntries.map(function(entry) {
            return getCollectionSourceInfo(entry.url, entry.provider);
        }).filter(Boolean);
        var sourceNames = [];
        sourceInfos.forEach(function(info) {
            if (sourceNames.indexOf(info.name) === -1) sourceNames.push(info.name);
        });

        var d = document.createElement('div');
        d.className = 'track-item';
        if (isYouTubeVideo) d.classList.add('youtube-video-collection-item');
        d.style.borderLeft = '4px solid ' + stObj.color;

        var img = document.createElement('img');
        img.className = 't-img note-cover-img';
        img.src = x.cover || defaultCover;
        img.loading = 'lazy';
        img.onerror = function() { this.src = defaultCover; };
        d.appendChild(img);

        var info = document.createElement('div');
        info.style.cssText = 'flex:1; min-width:0; width:100%; display:flex; flex-direction:column; gap:3px;';
        var top = document.createElement('div');
        top.style.cssText = 'font-weight:700; font-size:14px; margin-bottom:2px;';
        top.textContent = cleanName(x.title) + (x.score ? '  ★ ' + x.score + '/10' : '');
        var sub = document.createElement('div');
        sub.style.cssText = 'font-size:12px; color:var(--text-sub);';
        if (isYouTubeChannel) {
            sub.textContent = fxLanguage === 'en' ? 'YouTube channel · Following' : 'YouTube-канал · Отслеживается';
        } else if (isYouTubeVideo) {
            sub.textContent = stObj.label + (x.youtubeChannelTitle || x.artist ? ' • ' + (x.youtubeChannelTitle || x.artist) : '');
        } else {
            sub.textContent = stObj.label + (x.artist ? ' • ' + x.artist : '') +
                (isPlaylistCard && sourceNames.length ? ' • ' + sourceNames.join(' + ') : '');
        }
        info.append(top, sub);

        var linksToRender = (isPlaylistCard || isYouTubeChannel || isYouTubeVideo) ? sourceEntries : sourceEntries.slice(0, 1);
        if (linksToRender.length) {
            linksToRender.forEach(function(entry) {
                var sourceInfo = getCollectionSourceInfo(entry.url, entry.provider);
                var sourceLink = document.createElement('a');
                sourceLink.className = 'note-source-strip';
                sourceLink.href = entry.url;
                sourceLink.target = '_blank';
                sourceLink.rel = 'noopener noreferrer';
                sourceLink.style.setProperty('--source-color', sourceInfo ? sourceInfo.color : 'var(--accent)');
                sourceLink.textContent = isYouTubeChannel
                    ? (fxLanguage === 'en' ? 'Open YouTube channel' : 'Открыть YouTube-канал')
                    : (isYouTubeVideo
                        ? (fxLanguage === 'en' ? 'Open on YouTube' : 'Открыть на YouTube')
                        : (fxLanguage === 'en' ? 'Open ' : 'Открыть ') +
                            (sourceInfo ? sourceInfo.name : (fxLanguage === 'en' ? 'source' : 'источник')));
                var arrow = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
                arrow.setAttribute('viewBox', '0 0 24 24');
                arrow.setAttribute('aria-hidden', 'true');
                arrow.innerHTML = '<path d="M7 17 17 7M8 7h9v9" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"></path>';
                sourceLink.appendChild(arrow);
                sourceLink.onclick = function(e) { e.stopPropagation(); };
                info.appendChild(sourceLink);
            });
        }

        d.appendChild(info);
        d.onclick = function() { openReleaseDetails(x.id); };
        box.appendChild(d);
    });

    if (!notes.length && (collectionFilter === 'youtube_channel' || collectionFilter === 'youtube_video')) {
        var empty = document.createElement('div');
        empty.className = 'home-empty-state';
        empty.style.marginTop = '8px';
        var emptyIcon = document.createElement('div');
        emptyIcon.className = 'home-empty-icon';
        emptyIcon.textContent = collectionFilter === 'youtube_video' ? '▣' : '▷';
        var emptyCopy = document.createElement('div');
        emptyCopy.className = 'home-empty-copy';
        var emptyTitle = document.createElement('div');
        emptyTitle.className = 'home-empty-title';
        emptyTitle.textContent = collectionFilter === 'youtube_video'
            ? (fxLanguage === 'en' ? 'No saved videos yet' : 'Пока нет сохранённых видео')
            : (fxLanguage === 'en' ? 'No followed YouTube channels yet' : 'Пока нет отслеживаемых каналов');
        var emptyDescription = document.createElement('div');
        emptyDescription.className = 'home-empty-description';
        emptyDescription.textContent = collectionFilter === 'youtube_video'
            ? (fxLanguage === 'en'
                ? 'Save a video from the New videos section on Home. It will stay here while you change its status.'
                : 'Сохраняй видео из блока «Новые видео» на Главной. Оно останется здесь, даже когда ты поменяешь его статус.')
            : (fxLanguage === 'en'
                ? 'Add a channel to see its newest public videos on Home.'
                : 'Добавь канал, чтобы видеть его новые публичные видео на Главной.');
        emptyCopy.append(emptyTitle, emptyDescription);
        empty.append(emptyIcon, emptyCopy);
        box.appendChild(empty);
        if (collectionFilter === 'youtube_channel') {
            var addButton = document.createElement('button');
            addButton.type = 'button';
            addButton.className = 'home-shortcut';
            addButton.style.marginTop = '9px';
            addButton.textContent = fxLanguage === 'en' ? '＋ Add YouTube channel' : '＋ Добавить YouTube-канал';
            addButton.addEventListener('click', openNoteModal);
            box.appendChild(addButton);
        } else {
            var homeButton = document.createElement('button');
            homeButton.type = 'button';
            homeButton.className = 'home-shortcut';
            homeButton.style.marginTop = '9px';
            homeButton.textContent = fxLanguage === 'en' ? 'Open New videos' : 'Открыть Новые видео';
            homeButton.addEventListener('click', function() { switchTab('home'); });
            box.appendChild(homeButton);
        }
    }

    applyLanguage(fxLanguage);
}


function loadTrackDurationCache() {
    try {
        var saved = JSON.parse(localStorage.getItem(FX_DURATION_CACHE_KEY) || '{}');
        return saved && typeof saved === 'object' && !Array.isArray(saved) ? saved : {};
    } catch (e) {
        return {};
    }
}

function getTrackDuration(track) {
    if (!track) return 0;
    var duration = Number(track.duration);
    if (Number.isFinite(duration) && duration > 0) return Math.round(duration);

    var key = trackIdentity(track);
    var cached = key ? Number(fxTrackDurationCache[key]) : 0;
    if (Number.isFinite(cached) && cached > 0) {
        track.duration = Math.round(cached);
        return track.duration;
    }
    return 0;
}

function trackMetaText(track) {
    var artist = track && track.type === 'tg_video'
        ? (fxLanguage === 'en' ? 'Telegram video' : 'Видео ТГ')
        : String((track && track.artist) || (fxLanguage === 'en' ? 'Unknown artist' : 'Неизвестный исполнитель')).trim();
    var duration = getTrackDuration(track);
    return duration ? artist + ' · ' + fmtTime(duration) : artist;
}

function refreshTrackDurationLabels(track) {
    var key = trackIdentity(track);
    if (!key) return;
    var rows = document.querySelectorAll('.track-item');
    Array.prototype.forEach.call(rows, function(row) {
        if (row._fxTrackKey === key && row._fxMetaElement) {
            row._fxMetaElement.textContent = trackMetaText(track);
        }
    });
}

function saveTrackDuration(track, duration) {
    var seconds = Math.round(Number(duration));
    if (!track || !Number.isFinite(seconds) || seconds <= 0) return;
    track.duration = seconds;
    var key = trackIdentity(track);
    if (key) {
        fxTrackDurationCache[key] = seconds;
        try {
            localStorage.setItem(FX_DURATION_CACHE_KEY, JSON.stringify(fxTrackDurationCache));
        } catch (e) {}
    }
    refreshTrackDurationLabels(track);
    updatePlaylistDurationSummary(currentPl);
}

function startTrackDurationProbe(job) {
    fxDurationProbeActive++;
    var media = document.createElement(job.track.type === 'tg_video' ? 'video' : 'audio');
    media.preload = 'metadata';
    var finished = false;
    var timeoutId = window.setTimeout(function() { finish(false); }, 12000);

    function finish(success) {
        if (finished) return;
        finished = true;
        window.clearTimeout(timeoutId);

        var duration = success ? Number(media.duration) : 0;
        if (Number.isFinite(duration) && duration > 0) {
            saveTrackDuration(job.track, duration);
        } else {
            fxDurationProbeFailed[job.key] = true;
        }

        try {
            media.pause();
            media.removeAttribute('src');
            media.load();
        } catch (e) {}

        delete fxDurationProbeJobs[job.key];
        fxDurationProbeActive = Math.max(0, fxDurationProbeActive - 1);
        pumpTrackDurationProbes();
    }

    media.addEventListener('loadedmetadata', function() {
        finish(Number.isFinite(media.duration) && media.duration > 0);
    });
    media.addEventListener('error', function() { finish(false); });

    try {
        media.src = String(job.track.url || '');
        media.load();
    } catch (e) {
        finish(false);
    }
}

function pumpTrackDurationProbes() {
    while (fxDurationProbeActive < 2 && fxDurationProbeQueue.length) {
        var job = fxDurationProbeQueue.shift();
        if (!job || fxDurationProbeJobs[job.key] !== job) continue;
        startTrackDurationProbe(job);
    }
}

function queueTrackDurationProbe(track, metaElement) {
    if (!track || !track.url) return;

    // Telegram audio streams are comparatively expensive to open through the
    // private gateway. Do not fetch them in the background just to read duration:
    // the real player will learn and cache duration when the user starts playback.
    if (track.type === 'tg_audio') {
        if (metaElement) metaElement.textContent = trackMetaText(track);
        return;
    }

    var duration = getTrackDuration(track);
    if (duration) {
        if (metaElement) metaElement.textContent = trackMetaText(track);
        return;
    }

    var key = trackIdentity(track);
    if (!key || fxDurationProbeFailed[key]) return;

    var existing = fxDurationProbeJobs[key];
    if (existing) {
        if (metaElement && existing.elements.indexOf(metaElement) === -1) existing.elements.push(metaElement);
        return;
    }

    var job = { key: key, track: track, elements: metaElement ? [metaElement] : [] };
    fxDurationProbeJobs[key] = job;
    fxDurationProbeQueue.push(job);
    pumpTrackDurationProbes();
}

function getMediaDurationObserver() {
    if (typeof window.IntersectionObserver !== 'function') return null;
    if (!fxDurationObserver) {
        fxDurationObserver = new window.IntersectionObserver(function(entries) {
            entries.forEach(function(entry) {
                if (!entry.isIntersecting && !(entry.intersectionRatio > 0)) return;
                fxDurationObserver.unobserve(entry.target);
                queueTrackDurationProbe(entry.target._fxTrack, entry.target._fxMetaElement);
            });
        }, { root: null, rootMargin: '280px 0px', threshold: 0.01 });
    }
    return fxDurationObserver;
}

function formatTrackCount(count) {
    return String(Math.max(0, Number(count) || 0)).replace(/\B(?=(\d{3})+(?!\d))/g, '.');
}

// --- МЕДИА ---
// --- ОТРИСОВКА СПИСКА ТРЕКОВ ---
function getMediaAddedValue(track) {
    var fields = ['addedAt','added_at','dateAdded','date_added','createdAt','created_at','timestamp'];
    for (var i = 0; i < fields.length; i++) {
        var value = track && track[fields[i]];
        if (value === undefined || value === null || value === '') continue;
        var numeric = Number(value);
        if (Number.isFinite(numeric) && numeric > 0) return numeric < 100000000000 ? numeric * 1000 : numeric;
        var parsed = Date.parse(value);
        if (Number.isFinite(parsed)) return parsed;
    }
    var id = Number(track && track.id);
    return Number.isFinite(id) && id > 0 ? id : 0;
}
function getMediaYearValue(track) {
    var value = track && (track.year || track.releaseYear || track.release_year || track.albumYear);
    var year = Number(String(value || '').slice(0,4));
    return Number.isFinite(year) ? year : 0;
}

// Returning to the main All tracks view must never leave the old video-only
// filter active. Other sort choices still remain available to the user.
function normalizeMediaSortModeForAllTracks(mode) {
    return ['default','date','title','artist','year','video'].indexOf(mode) !== -1
        ? mode : 'default';
}

function sortMediaTracksForDisplay(items, mode, globalSearch) {
    // Default is a neutral view: show every item in the collection's natural
    // order. Sorting and the video-only filter are applied only on request.
    var list = Array.isArray(items) ? items.slice() : [];
    var sortMode = mode || 'default';

    if (sortMode === 'video') {
        if (globalSearch) return list;
        list = list.filter(function(item) {
            return item && (item.type === 'tg_video' || item.type === 'yt' || item.type === 'video');
        });
        return list.sort(function(a,b) { return getMediaAddedValue(b) - getMediaAddedValue(a); });
    }

    if (sortMode === 'date') {
        list.sort(function(a,b) { return getMediaAddedValue(b) - getMediaAddedValue(a); });
    } else if (sortMode === 'title') {
        list.sort(function(a,b) { return cleanName(a.title).localeCompare(cleanName(b.title), undefined, {sensitivity:'base'}); });
    } else if (sortMode === 'artist') {
        list.sort(function(a,b) { return String(a.artist || '').localeCompare(String(b.artist || ''), undefined, {sensitivity:'base'}); });
    } else if (sortMode === 'year') {
        list.sort(function(a,b) { return getMediaYearValue(b) - getMediaYearValue(a); });
    }
    return list;
}

function toggleMediaSortMenu(event) {
    if (event) event.stopPropagation();
    var menu = document.getElementById('media-sort-menu');
    if (menu) menu.classList.toggle('open');
    updateMediaSortMenuSelection();
}
function setMediaSortMode(mode) {
    var modes = ['default','date','title','artist','year','video'];
    if (modes.indexOf(mode) === -1) return;
    fxMediaSortMode = mode;
    try { localStorage.setItem(FX_MEDIA_SORT_STORAGE_KEY, fxMediaSortMode); } catch (e) {}
    var menu = document.getElementById('media-sort-menu');
    if (menu) menu.classList.remove('open');
    if (currentPl !== 'playlists') renderMediaList();
}
function updateMediaSortMenuSelection() {
    var menu = document.getElementById('media-sort-menu');
    if (!menu) return;
    menu.querySelectorAll('[data-sort]').forEach(function(button) {
        button.classList.toggle('active', button.getAttribute('data-sort') === fxMediaSortMode);
    });
}

function fxSearchContainsTrack(track, query) {
    if (!track || track.type === 'note') return false;
    var haystack = [
        cleanName(track.title || ''),
        String(track.artist || ''),
        String(track.fileName || track.file_name || ''),
        String(track.sourceLabel || track.source_label || '')
    ].join(' ').toLowerCase();
    return haystack.indexOf(String(query || '').toLowerCase()) !== -1;
}

function fxSearchSameSource(a, b) {
    if (!a || !b) return false;
    var aIncoming = a.incomingMediaId != null ? String(a.incomingMediaId)
        : (a.type === 'fx_incoming' && a.id != null ? String(a.id) : '');
    var bIncoming = b.incomingMediaId != null ? String(b.incomingMediaId)
        : (b.type === 'fx_incoming' && b.id != null ? String(b.id) : '');
    if (aIncoming || bIncoming) {
        if (aIncoming && bIncoming) return aIncoming === bIncoming;
        var incomingId = aIncoming || bIncoming;
        var other = aIncoming ? b : a;
        return (other.type === 'tg_audio' || other.type === 'fx_incoming') &&
            other.id != null && String(other.id) === incomingId;
    }
    if (a.id != null && b.id != null && String(a.id) === String(b.id) &&
        String(a.type || '') === String(b.type || '')) return true;
    if (a.url && b.url && String(a.url) === String(b.url)) return true;

    // Avoid collapsing distinct stored audio files merely because they share
    // one canonical catalog track. Metadata fallback is used only without IDs.
    var aHasSourceId = a.id != null || a.incomingMediaId != null;
    var bHasSourceId = b.id != null || b.incomingMediaId != null;
    if (aHasSourceId || bHasSourceId) return false;
    if (a.catalogTrackId && b.catalogTrackId &&
        String(a.catalogTrackId) === String(b.catalogTrackId)) return true;

    var aTitle = cleanName(a.title || '').trim().toLowerCase();
    var bTitle = cleanName(b.title || '').trim().toLowerCase();
    var aArtist = String(a.artist || '').trim().toLowerCase();
    var bArtist = String(b.artist || '').trim().toLowerCase();
    return !!aTitle && aTitle === bTitle && aArtist === bArtist;
}

function fxBuildGlobalSearchResults(query) {
    var results = [];
    function add(track, playlistName, serverMatched) {
        if (!track || track.type === 'note' || (!serverMatched && !fxSearchContainsTrack(track, query))) return;
        var existing = null;
        for (var i = 0; i < results.length; i++) {
            var resultItem = results[i];
            var sameCatalogCard = track.catalogTrackId && resultItem.catalogTrackId &&
                String(track.catalogTrackId) === String(resultItem.catalogTrackId);
            if (sameCatalogCard || fxSearchSameSource(resultItem, track)) {
                existing = resultItem;
                break;
            }
        }
        if (!existing) {
            existing = Object.assign({}, track);
            existing.playlistNames = [];
            results.push(existing);
        }
        if (playlistName && existing.playlistNames.indexOf(playlistName) === -1) {
            existing.playlistNames.push(playlistName);
        }
        if (track.type === 'fx_catalog' && existing.type !== 'fx_catalog') {
            // Keep the user's playable personal source, but refresh its canonical
            // display metadata from the matching public catalog card.
            existing.catalogTrackId = existing.catalogTrackId || track.catalogTrackId;
            existing.title = track.title || existing.title;
            existing.artist = track.artist || existing.artist;
            existing.catalogArtistPublicId = track.catalogArtistPublicId || null;
            existing.catalogReleasePublicId = track.catalogReleasePublicId || null;
        }
        if (track.type === 'fx_incoming') {
            var incomingId = track.incomingMediaId || track.id;
            var hasCurrentPersonalSource = tgMediaTracks.some(function(personalTrack) {
                return personalTrack.id != null && String(personalTrack.id) === String(incomingId);
            });
            if (existing.type === 'fx_catalog' ||
                (existing.type === 'tg_audio' && !hasCurrentPersonalSource)) {
                // Prefer a concrete audio source over a metadata-only catalog
                // placeholder, while preserving the canonical FX metadata.
                existing.type = hasCurrentPersonalSource ? 'tg_audio' : 'fx_incoming';
                existing.id = Number(incomingId);
                existing.url = hasCurrentPersonalSource
                    ? (tgMediaTracks.find(function(item) { return String(item.id) === String(incomingId); }) || {}).url || null
                    : null;
                existing.file_id = null;
            }
            existing.incomingMediaId = incomingId;
            existing.sourceLabel = existing.sourceLabel || track.sourceLabel || '';
            existing.catalogTrackId = existing.catalogTrackId || track.catalogTrackId || null;
            existing.isCatalogued = !!(existing.isCatalogued || track.isCatalogued);
        }
        if (!existing.cover && track.cover) existing.cover = track.cover;
        if (!existing.cover_small && track.cover_small) existing.cover_small = track.cover_small;
        if (!existing.cover_large && track.cover_large) existing.cover_large = track.cover_large;
    }

    (Array.isArray(browseList) ? browseList : []).forEach(function(track) {
        add(track, null);
    });
    (Array.isArray(userPlaylists) ? userPlaylists : []).forEach(function(playlist) {
        (Array.isArray(playlist.tracks) ? playlist.tracks : []).forEach(function(track) {
            add(track, String(playlist.name || 'Плейлист'));
        });
    });
    var remote = fxCatalogMediaSearch && fxCatalogMediaSearch.query === query
        ? fxCatalogMediaSearch.items : [];
    remote.forEach(function(track) { add(track, null, true); });
    var publicCatalog = fxPublicCatalogSearch && fxPublicCatalogSearch.query === query
        ? fxPublicCatalogSearch.items : [];
    publicCatalog.forEach(function(track) { add(track, null, true); });
    return results;
}

function normalizeFxSharedPersonalMediaRecords(items) {
    // Older builds could leave "saved" Mix objects in local, Telegram, or
    // server backups even though the user never successfully added the audio.
    // Only records created by the explicit Mix -> My Media action are personal.
    return (Array.isArray(items) ? items : []).filter(function(item) {
        return item && (item.type !== 'fx_shared' || item.personalMediaSource === 'mix');
    });
}

function isTrackInPersonalMedia(track) {
    if (!track) return false;
    var identity = trackIdentity(track);
    if (!identity) return false;

    // The global "tracks" array is an aggregate used by playback and Media.
    // A shared Mix source can also be present in a public/archive cache, so its
    // presence there must never imply that the current user saved it. For
    // fx_shared entries, only the user's personal cloud-backed savedTracks
    // collection is authoritative.
    var personalTracks = track.type === 'fx_shared'
        ? normalizeFxSharedPersonalMediaRecords(savedTracks)
        : (Array.isArray(tracks) ? tracks : []);

    var sameSource = personalTracks.some(function(item) {
        return item && item.type !== 'note' && trackIdentity(item) === identity;
    });
    if (sameSource) return true;

    // A metadata-only catalog card is considered saved when the queried item
    // is also that card. It must not block adding a real audio source later.
    if (track.type === 'fx_catalog' && track.catalogTrackId) {
        return personalTracks.some(function(item) {
            return item && item.type !== 'note' &&
                String(item.catalogTrackId || '') === String(track.catalogTrackId);
        });
    }
    return false;
}

function prepareFxSharedPersonalTrack(copy) {
    if (!copy || copy.type !== 'fx_shared') return copy;

    // This marker is written only after the user explicitly adds a shared
    // Mix track to their own Media. Public/archive presence alone is not enough.
    copy.personalMediaSource = 'mix';

    var archiveId = Number(copy.archiveDiscoveryId);
    if (Number.isFinite(archiveId) && archiveId > 0) {
        copy.id = 'saved:fx-shared:archive:' + String(archiveId);
        return copy;
    }

    var publicId = String(copy.catalogTrackId || copy.sharedPublicId || copy.id || '').trim();
    if (publicId) {
        copy.sharedPublicId = publicId;
        copy.id = 'saved:fx-shared:catalog:' + publicId;
        copy.catalogTrackId = copy.catalogTrackId || publicId;
        return copy;
    }

    // Keep a metadata-derived source key before assigning a private storage ID.
    var sharedIdentity = trackIdentity(copy);
    if (!sharedIdentity) return null;
    copy.sharedSourceIdentity = sharedIdentity;
    copy.id = 'saved:fx-shared:meta:' + encodeURIComponent(sharedIdentity);
    return copy;
}

function revealSavedSharedTrackInMedia(track) {
    if (!track || track.type !== 'fx_shared') return;

    // A Mix entry is audio. If the user had explicitly selected the
    // video-only view, switch back to the full Media list so the saved
    // track is not silently hidden. Other manual sort modes are preserved.
    if (fxMediaSortMode === 'video') {
        fxMediaSortMode = 'default';
        try { localStorage.setItem(FX_MEDIA_SORT_STORAGE_KEY, fxMediaSortMode); } catch (e) {}
    }

    // When the Media list is already open, a search that cannot match the
    // newly saved track should not make a successful save look like a failure.
    if (activeTab !== 'media' || currentPl !== 'all') return;
    var searchInput = document.getElementById('search-input');
    if (!searchInput) return;
    var query = String(searchInput.value || '').trim().toLowerCase();
    if (!query) return;
    var title = cleanName(track.title || '').toLowerCase();
    var artist = String(track.artist || '').toLowerCase();
    if (title.indexOf(query) === -1 && artist.indexOf(query) === -1) {
        searchInput.value = '';
    }
}

function addTrackToPersonalMedia(track) {
    // Discard phantom shared-feed records left by older builds before testing
    // for duplicates, so a stale checkmark cannot block a fresh personal save.
    savedTracks = normalizeFxSharedPersonalMediaRecords(savedTracks);
    if (!track || track.type === 'note' || isTrackInPersonalMedia(track)) return false;

    var copy = Object.assign({}, track);
    copy.pl = 'all';
    copy.addedAt = Date.now();
    copy.updatedAt = copy.addedAt;

    // Give shared-feed entries a collision-safe library record ID. The
    // original public/archive source IDs remain in their dedicated fields
    // and are used to resolve playback URLs after the app is reopened.
    if (copy.type === 'fx_shared') {
        copy = prepareFxSharedPersonalTrack(copy);
        if (!copy) return false;
    }

    // Telegram stream URLs expire. Keep only the stable media ID and resolve a
    // fresh, permission-checked URL when the saved track is played.
    if (copy.type === 'tg_audio' || copy.type === 'tg_video' || copy.type === 'fx_incoming' || copy.type === 'fx_shared') {
        delete copy.url;
    }
    if (copy.type === 'fx_incoming') {
        copy.incomingMediaId = copy.incomingMediaId || copy.id;
        delete copy.file_id;
    }

    // If the user previously saved only the public catalog metadata, promote
    // that entry to the exact audio source instead of creating a second row.
    var metadataIndex = copy.catalogTrackId ? savedTracks.findIndex(function(item) {
        return item && item.type === 'fx_catalog' &&
            String(item.catalogTrackId || '') === String(copy.catalogTrackId);
    }) : -1;
    if (metadataIndex >= 0) {
        var metadata = savedTracks[metadataIndex];
        copy.title = copy.title || metadata.title;
        copy.artist = copy.artist || metadata.artist;
        copy.cover = copy.cover || metadata.cover;
        copy.cover_small = copy.cover_small || metadata.cover_small;
        copy.cover_large = copy.cover_large || metadata.cover_large;
        savedTracks.splice(metadataIndex, 1, copy);
    } else {
        savedTracks.push(copy);
    }

    tracks = (typeof tgMediaTracks !== 'undefined' ? tgMediaTracks : []).concat(myMusic, savedTracks);
    revealSavedSharedTrackInMedia(copy);
    saveCloudTracks();
    scheduleServerBackup();
    refreshCurrentMediaView(true);
    fxHaptic('success');
    return true;
}

function renderMediaList() {
    var box = document.getElementById('media-list');
    if (!box) return;
    if (fxDurationObserver) fxDurationObserver.disconnect();
    box.innerHTML = '';

    var heading = document.getElementById('media-sub-title');
    var searchInput = document.getElementById('search-input');
    var q = searchInput ? searchInput.value.toLowerCase().trim() : '';
    var globalSearch = !!q && currentPl === 'all';
    if (currentPl === 'all' && q.length >= 2) {
        requestFxPublicCatalogSearch(q, false);
        requestFxCatalogMediaSearch(q, false);
    }

    if (heading && currentPl === 'all') {
        heading.textContent = globalSearch
            ? (fxLanguage === 'en' ? 'Search results' : 'Результаты поиска')
            : (fxLanguage === 'en' ? 'All tracks: ' : 'Все треки: ') + formatTrackCount(browseList.length);
    }

    var mediaShuffleButton = document.getElementById('media-shuffle-btn');
    if (mediaShuffleButton) mediaShuffleButton.classList.toggle('active', !!getActiveQueue().shuffleOn);

    var list;
    if (globalSearch) {
        list = fxBuildGlobalSearchResults(q);
    } else {
        list = !q ? browseList.slice() : browseList.filter(function(x) {
            return cleanName(x.title).toLowerCase().indexOf(q) !== -1 ||
                String(x.artist || '').toLowerCase().indexOf(q) !== -1;
        });
    }

    list = sortMediaTracksForDisplay(list, fxMediaSortMode, globalSearch);
    updateMediaSortMenuSelection();

    if (!list || list.length === 0) {
        var emptyMessage = fxLanguage === 'en' ? 'No tracks found.' : 'Треков не найдено.';
        if (globalSearch && (fxPublicCatalogSearch.loading || fxCatalogMediaSearch.loading)) {
            emptyMessage = fxLanguage === 'en'
                ? 'Searching the FX catalog…'
                : 'Ищем в каталоге FX…';
        } else if (globalSearch && fxPublicCatalogSearch.error && fxCatalogMediaSearch.error) {
            emptyMessage = fxLanguage === 'en'
                ? 'Catalog search is temporarily unavailable.'
                : 'Поиск каталога временно недоступен.';
        } else if (globalSearch && fxPublicCatalogSearch.error && !fxCatalogMediaSearch.items.length) {
            emptyMessage = fxLanguage === 'en'
                ? 'Public catalog search is temporarily unavailable.'
                : 'Общий поиск временно недоступен.';
        } else if (globalSearch && fxCatalogMediaSearch.error && !fxPublicCatalogSearch.items.length) {
            emptyMessage = fxLanguage === 'en'
                ? 'Incoming search is temporarily unavailable.'
                : 'Поиск поступлений временно недоступен.';
        }
        box.innerHTML = '<div style="text-align:center; color:var(--text-sub); padding:20px;"></div>';
        box.firstChild.textContent = emptyMessage;
        applyLanguage(fxLanguage);
        return;
    }

    var observer = getMediaDurationObserver();
    list.forEach(function(x, visibleIndex) {
        var rIdx = browseList.indexOf(x), d = document.createElement('div');
        var isCur = isTrackPlaying(x);
        var playlistNames = Array.isArray(x.playlistNames) ? x.playlistNames.slice() : [];
        if (!playlistNames.length) {
            (Array.isArray(userPlaylists) ? userPlaylists : []).forEach(function(playlist) {
                if (isTrackInPlaylist(x, playlist) && playlistNames.indexOf(playlist.name) === -1) {
                    playlistNames.push(playlist.name || 'Плейлист');
                }
            });
        }

        d.className = 'track-item' + (isCur ? ' active' : '');
        d.style.position = 'relative';

        var img = document.createElement('img');
        img.className = 't-img';
        img.loading = 'lazy';
        img.src = x.cover_small || x.cover || defaultCover;
        img.onerror = function() { this.src = defaultCover; };
        d.appendChild(img);

        var textWrap = document.createElement('div');
        textWrap.style.cssText = 'display:flex;flex-direction:column;justify-content:center;flex:1;min-width:0;gap:3px;';

        var title = document.createElement('span');
        title.textContent = cleanName(x.title);
        title.style.cssText = 'font-size:14px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;';
        textWrap.appendChild(title);

        var meta = document.createElement('span');
        meta.textContent = trackMetaText(x);
        meta.style.cssText = 'font-size:11px;color:var(--text-sub);white-space:nowrap;overflow:hidden;text-overflow:ellipsis;';
        if (x.catalogArtistPublicId || String(x.artist || '').trim()) {
            meta.style.cursor = 'pointer';
            meta.style.textDecoration = 'underline';
            meta.style.textDecorationStyle = 'dotted';
            meta.setAttribute('role', 'link');
            meta.setAttribute('aria-label', (fxLanguage === 'en' ? 'Open artist card: ' : 'Открыть карточку исполнителя: ') + x.artist);
            meta.addEventListener('click', function(event) {
                event.stopPropagation();
                fxOpenArtistCardForTrack(x);
            });
        }
        textWrap.appendChild(meta);

        var originText = '';
        if (x.type === 'fx_catalog') {
            originText = fxLanguage === 'en'
                ? 'FX catalog card · no playable source connected'
                : 'Карточка каталога FX · аудиоисточник пока не подключён';
        } else if (x.type === 'fx_incoming') {
            var fileLabel = x.fileName && cleanName(x.fileName).toLowerCase() !== cleanName(x.title).toLowerCase()
                ? ' · ' + x.fileName : '';
            originText = (fxLanguage === 'en' ? 'Incoming' : 'Поступление') +
                (x.sourceLabel ? ' · ' + x.sourceLabel : '') + fileLabel +
                (x.isCatalogued ? (fxLanguage === 'en' ? ' · Catalogued' : ' · В каталоге FX') : '');
        } else if (playlistNames.length) {
            originText = (fxLanguage === 'en' ? 'In playlists: ' : 'В плейлисте: ') + playlistNames.join(', ');
        }
        if (originText) {
            var origin = document.createElement('span');
            origin.className = 'media-search-origin';
            origin.textContent = originText;
            textWrap.appendChild(origin);
        }
        d.appendChild(textWrap);

        d._fxTrackKey = trackIdentity(x);
        d._fxTrack = x;
        d._fxMetaElement = meta;

        if (!getTrackDuration(x) && x.url) {
            if (observer) observer.observe(d);
            else if (visibleIndex < 12) queueTrackDurationProbe(x, meta);
        }

        if (q) {
            var inPersonalMedia = isTrackInPersonalMedia(x);
            var selectButton = document.createElement('button');
            selectButton.type = 'button';
            selectButton.className = 'media-search-add' + (inPersonalMedia ? ' selected' : '');
            selectButton.textContent = inPersonalMedia ? '✓' : '+';
            selectButton.setAttribute('aria-label', inPersonalMedia
                ? (fxLanguage === 'en' ? 'Already in Media' : 'Уже в Медиа')
                : (fxLanguage === 'en' ? 'Add to Media' : 'Добавить в Медиа'));
            selectButton.title = selectButton.getAttribute('aria-label');
            selectButton.setAttribute('aria-pressed', inPersonalMedia ? 'true' : 'false');
            selectButton.onclick = function(event) {
                event.stopPropagation();
                if (!inPersonalMedia) addTrackToPersonalMedia(x);
            };
            d.appendChild(selectButton);
        }

        var dots = document.createElement('button');
        dots.innerHTML = '⋮';
        dots.style.cssText = 'background:none;border:none;color:var(--text-sub);font-size:20px;padding:0 6px;cursor:pointer;font-weight:bold;flex:0 0 auto;';
        dots.onclick = function(event) {
            event.stopPropagation();
            openTrackActions(x, globalSearch ? list : browseList,
                globalSearch ? visibleIndex : rIdx,
                globalSearch ? { sourceName: fxLanguage === 'en' ? 'Search' : 'Поиск' } : {});
        };
        d.appendChild(dots);

        d.onclick = function() {
            if (x.type === 'fx_catalog') {
                alert(fxLanguage === 'en'
                    ? 'This FX catalog card is published, but it does not have a playable audio source yet.'
                    : 'Карточка опубликована в каталоге FX, но для неё пока нет доступного аудиоисточника.');
                return;
            }
            if (globalSearch) {
                startQueueFromList(list, visibleIndex, activeQueueSlot,
                    fxLanguage === 'en' ? 'Search' : 'Поиск');
            } else {
                play(rIdx);
            }
        };
        box.appendChild(d);
    });

    applyLanguage(fxLanguage);
}

function fxCatalogShowSubpageHeader(title) {
    var header = document.querySelector('.header');
    if (header) header.style.display = 'none';
    var playlists = document.getElementById('vmp-playlists');
    if (playlists) playlists.style.display = 'none';
    var mainHeader = document.getElementById('media-main-header');
    if (mainHeader) mainHeader.style.display = 'none';
    var backHeader = document.getElementById('media-back-header');
    if (backHeader) backHeader.style.display = 'flex';
    var backTitle = document.getElementById('media-back-title');
    if (backTitle) backTitle.textContent = title || 'Каталог FX';
}

function fxCatalogCreateText(tagName, className, value) {
    var node = document.createElement(tagName);
    if (className) node.className = className;
    node.textContent = value == null ? '' : String(value);
    return node;
}

function fxCatalogPlayableSource(publicId) {
    if (!publicId) return null;
    return (Array.isArray(tracks) ? tracks : []).find(function(item) {
        return item && item.type !== 'fx_catalog' && item.type !== 'note' &&
            String(item.catalogTrackId || '') === String(publicId);
    }) || null;
}

function fxCatalogTrackCard(track, position, releasePublicId) {
    var publicId = String(track.public_id || '').trim();
    var catalogTrack = {
        id: 'catalog:' + publicId,
        catalogTrackId: publicId,
        type: 'fx_catalog',
        title: track.title || 'Без названия',
        artist: track.artist_names || track.primary_artist_name || '',
        duration: Number(track.duration_ms) > 0 ? Number(track.duration_ms) / 1000 : null,
        cover: track.artwork_url || defaultCover,
        cover_small: track.artwork_url || defaultCover,
        cover_large: track.artwork_url || null,
        catalogArtistPublicId: track.primary_artist_public_id || null,
        catalogReleasePublicId: track.release_public_id || releasePublicId || null,
        releaseTitle: track.release_title || ''
    };
    var source = fxCatalogPlayableSource(publicId);
    var row = document.createElement('div');
    row.className = 'fx-catalog-row';
    var image = document.createElement('img');
    image.loading = 'lazy';
    image.src = catalogTrack.cover;
    image.onerror = function() { this.src = defaultCover; };
    row.appendChild(image);

    var main = document.createElement('div');
    main.className = 'fx-catalog-row-main';
    var title = fxCatalogCreateText('div', 'fx-catalog-row-title',
        (position ? String(position) + '. ' : '') + catalogTrack.title);
    var meta = document.createElement('div');
    meta.className = 'fx-catalog-row-meta';
    if (catalogTrack.artist) {
        if (catalogTrack.catalogArtistPublicId) {
            var artistLink = fxCatalogCreateText('button', 'fx-catalog-nav-action', catalogTrack.artist);
            artistLink.type = 'button';
            artistLink.addEventListener('click', function(event) {
                event.stopPropagation();
                openFxCatalogArtist(catalogTrack.catalogArtistPublicId);
            });
            meta.appendChild(artistLink);
        } else {
            meta.appendChild(document.createTextNode(catalogTrack.artist));
        }
    }
    if (track.version_label) {
        meta.appendChild(document.createTextNode((catalogTrack.artist ? ' · ' : '') + track.version_label));
    }
    if (catalogTrack.releaseTitle && catalogTrack.catalogReleasePublicId) {
        var releaseLink = fxCatalogCreateText('button', 'fx-catalog-nav-action', catalogTrack.releaseTitle);
        releaseLink.type = 'button';
        releaseLink.addEventListener('click', function(event) {
            event.stopPropagation();
            openFxCatalogRelease(catalogTrack.catalogReleasePublicId);
        });
        meta.appendChild(document.createTextNode(' · '));
        meta.appendChild(releaseLink);
    }
    main.append(title, meta);
    row.appendChild(main);

    var action = document.createElement('button');
    action.type = 'button';
    action.className = 'fx-catalog-row-action' + (source ? ' added' : '');
    action.textContent = source ? '▶' : '+';
    action.setAttribute('aria-label', source ? 'Воспроизвести из медиатеки' : 'Добавить карточку в Медиа');
    action.title = action.getAttribute('aria-label');
    action.addEventListener('click', function(event) {
        event.stopPropagation();
        if (source) {
            startQueueFromList([source], 0, activeQueueSlot, 'Каталог FX');
            return;
        }
        addTrackToPersonalMedia(catalogTrack);
        renderFxCatalogEntityPage();
    });
    row.appendChild(action);
    if (source) {
        row.addEventListener('click', function() {
            startQueueFromList([source], 0, activeQueueSlot, 'Каталог FX');
        });
    } else {
        row.addEventListener('click', function() {
            addTrackToPersonalMedia(catalogTrack);
            renderFxCatalogEntityPage();
        });
        row.style.cursor = 'pointer';
    }
    return row;
}

function fxCatalogRenderLinks(parent, links) {
    var valid = Array.isArray(links) ? links : [];
    if (!valid.length) return;
    var mainOrder = ['spotify', 'apple', 'deezer', 'youtube_music', 'youtube', 'wikipedia', 'rym', 'official'];
    var mainLabels = {
        spotify: 'Spotify',
        apple: 'Apple Music',
        deezer: 'Deezer',
        youtube_music: 'YouTube Music',
        youtube: 'YouTube',
        wikipedia: 'Wikipedia',
        rym: 'Rate Your Music',
        official: fxLanguage === 'en' ? 'Official website' : 'Официальный сайт'
    };
    var iconFiles = {
        spotify: 'spotify.svg',
        apple: 'applemusic.svg',
        bandcamp: 'bandcamp.svg',
        deezer: 'deezer.svg',
        tidal: 'tidal.svg',
        soundcloud: 'soundcloud.svg',
        youtube: 'youtube.svg',
        vk: 'vk.svg'
    };
    var main = Object.create(null);
    var more = [];
    var seen = Object.create(null);

    function platformFor(url, provider) {
        var value = String(url || '').toLowerCase();
        var providerText = String(provider || '').toLowerCase();
        if (value.indexOf('spotify.com') !== -1) return 'spotify';
        if (value.indexOf('music.apple.com') !== -1 || value.indexOf('itunes.apple.com') !== -1) return 'apple';
        if (value.indexOf('deezer.com') !== -1) return 'deezer';
        if (value.indexOf('music.youtube.com') !== -1) return 'youtube_music';
        if (value.indexOf('youtube.com') !== -1 || value.indexOf('youtu.be') !== -1) return 'youtube';
        if (value.indexOf('wikipedia.org') !== -1) return 'wikipedia';
        if (value.indexOf('rateyourmusic.com') !== -1) return 'rym';
        if (/official (homepage|website)|official site|homepage/i.test(providerText)) return 'official';
        return '';
    }

    function buildLink(link) {
        var url = String(link && link.url || '').trim();
        if (!/^https:\/\/\S+$/i.test(url)) return null;
        var provider = String(link.provider || '').trim();
        var internalRelation = provider.match(/^MusicBrainz\s*[·:]\s*(.+)$/i);
        var sourceInfo = getCollectionSourceInfo(url);
        var label = provider;
        if (internalRelation) {
            var relation = internalRelation[1].trim();
            if (sourceInfo && sourceInfo.id !== 'other') {
                label = sourceInfo.name;
            } else if (/official (homepage|website)|official site|homepage/i.test(relation)) {
                label = fxLanguage === 'en' ? 'Official website' : 'Официальный сайт';
            } else {
                label = relation.replace(/[_-]+/g, ' ').replace(/\b\w/g, function(ch) { return ch.toUpperCase(); });
            }
        } else if (sourceInfo && sourceInfo.id !== 'other') {
            label = sourceInfo.name;
        }
        if (!label) label = fxLanguage === 'en' ? 'External source' : 'Внешний источник';

        var anchor = document.createElement('a');
        anchor.className = 'fx-catalog-platform-link';
        anchor.href = url;
        anchor.target = '_blank';
        anchor.rel = 'noopener noreferrer';
        anchor.setAttribute('aria-label', (fxLanguage === 'en' ? 'Open ' : 'Открыть ') + label);

        var iconName = sourceInfo && iconFiles[sourceInfo.id] ? sourceInfo.id : '';
        if (iconName) {
            var icon = document.createElement('img');
            icon.className = 'fx-catalog-platform-icon';
            icon.src = 'assets/platform-icons/' + iconFiles[iconName];
            icon.alt = '';
            icon.loading = 'lazy';
            icon.decoding = 'async';
            icon.onerror = function() { this.remove(); };
            anchor.appendChild(icon);
        } else {
            var fallback = document.createElement('span');
            fallback.className = 'fx-catalog-platform-fallback';
            fallback.textContent = '↗';
            fallback.setAttribute('aria-hidden', 'true');
            anchor.appendChild(fallback);
        }

        var name = document.createElement('span');
        name.className = 'fx-catalog-platform-name';
        name.textContent = label;
        anchor.appendChild(name);

        var arrow = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
        arrow.setAttribute('viewBox', '0 0 24 24');
        arrow.setAttribute('width', '14');
        arrow.setAttribute('height', '14');
        arrow.setAttribute('aria-hidden', 'true');
        arrow.innerHTML = '<path d="M7 17 17 7M8 7h9v9" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"></path>';
        anchor.appendChild(arrow);
        return anchor;
    }

    valid.forEach(function(link) {
        var url = String(link && link.url || '').trim();
        if (!/^https:\/\/\S+$/i.test(url) || seen[url.toLowerCase()]) return;
        seen[url.toLowerCase()] = true;
        var provider = String(link.provider || '').trim();
        var platform = platformFor(url, provider);
        if (platform && !main[platform]) {
            main[platform] = { url: url, provider: mainLabels[platform] };
        } else {
            more.push(link);
        }
    });

    var box = document.createElement('div');
    box.className = 'fx-catalog-links fx-catalog-platform-grid';
    mainOrder.forEach(function(key) {
        if (!main[key]) return;
        var link = buildLink({ url: main[key].url, provider: main[key].provider });
        if (link) box.appendChild(link);
    });
    if (box.childElementCount) parent.appendChild(box);

    if (more.length) {
        var details = document.createElement('details');
        details.className = 'fx-catalog-more-links';
        var summary = document.createElement('summary');
        summary.textContent = fxLanguage === 'en'
            ? 'More sources (' + more.length + ')'
            : 'Ещё источники (' + more.length + ')';
        var moreBox = document.createElement('div');
        moreBox.className = 'fx-catalog-links fx-catalog-platform-grid fx-catalog-extra-links';
        more.forEach(function(item) {
            var link = buildLink(item);
            if (link) moreBox.appendChild(link);
        });
        details.append(summary, moreBox);
        parent.appendChild(details);
    }
}

function fxCatalogSection(parent, title) {
    var section = document.createElement('section');
    section.className = 'fx-catalog-section';
    section.appendChild(fxCatalogCreateText('h3', '', title));
    parent.appendChild(section);
    return section;
}

function fxCatalogReleaseCollectionKind(release) {
    return String(release && release.release_type || '').toLowerCase() === 'single'
        ? 'single' : 'album';
}

function fxCatalogReleaseSources(release) {
    var links = Array.isArray(release && release.external_links) ? release.external_links : [];
    var entries = [];
    var seen = Object.create(null);
    links.forEach(function(link) {
        var url = String(link && link.url || '').trim();
        if (!/^https:\/\/\S+$/i.test(url) || seen[url.toLowerCase()]) return;
        seen[url.toLowerCase()] = true;
        var info = getCollectionSourceInfo(url, link.provider || '');
        entries.push({
            url: url,
            provider: info ? info.id : String(link.provider || '')
        });
    });
    return entries.slice(0, 4);
}

function fxFindCollectionReleaseEntry(release) {
    if (!release || !release.public_id) return null;
    var publicId = String(release.public_id);
    var exact = savedTracks.find(function(item) {
        return item && item.type === 'note' &&
            String(item.catalogReleasePublicId || '') === publicId;
    });
    if (exact) return { item: exact, linked: true, sourceMatch: false };

    var kind = fxCatalogReleaseCollectionKind(release);
    var title = cleanName(release.title).trim().toLocaleLowerCase();
    if (!title) return null;
    var sourceUrls = fxCatalogReleaseSources(release).map(function(source) {
        return source.url.toLowerCase();
    });
    if (!sourceUrls.length) return null;

    var sourceMatch = savedTracks.find(function(item) {
        if (!item || item.type !== 'note' || item.collectionType !== kind) return false;
        if (cleanName(item.title).trim().toLocaleLowerCase() !== title) return false;
        return getCollectionSourceEntries(item).some(function(source) {
            return sourceUrls.indexOf(String(source.url || '').toLowerCase()) !== -1;
        });
    });
    return sourceMatch ? { item: sourceMatch, linked: false, sourceMatch: true } : null;
}

function fxSaveCatalogReleaseToCollection(release) {
    if (!release || !release.public_id) return null;

    var match = fxFindCollectionReleaseEntry(release);
    var artists = Array.isArray(release.artists) ? release.artists.filter(function(item) {
        return item && item.name;
    }) : [];
    var artistNames = artists.map(function(item) { return String(item.name); }).join(', ');
    var artistPublicIds = artists.map(function(item) {
        return String(item.public_id || '').trim();
    }).filter(Boolean);
    var sources = fxCatalogReleaseSources(release);
    var now = Date.now();

    if (match && match.item) {
        var existing = match.item;
        existing.catalogReleasePublicId = String(release.public_id);
        existing.catalogArtistPublicId = existing.catalogArtistPublicId ||
            (artistPublicIds[0] || null);
        existing.catalogArtistPublicIds = Array.from(new Set(
            (Array.isArray(existing.catalogArtistPublicIds) ? existing.catalogArtistPublicIds : [])
                .concat(artistPublicIds)
        ));
        if (!existing.artist && artistNames) existing.artist = artistNames;
        if (!existing.cover && release.artwork_url) existing.cover = release.artwork_url;

        var merged = getCollectionSourceEntries(existing).concat(sources);
        var mergedSources = [];
        var mergedSeen = Object.create(null);
        merged.forEach(function(source) {
            var url = String(source && source.url || '').trim();
            var key = url.toLowerCase();
            if (!url || mergedSeen[key] || mergedSources.length >= 4) return;
            mergedSeen[key] = true;
            var info = getCollectionSourceInfo(url, source.provider || '');
            mergedSources.push({ url: url, provider: info ? info.id : String(source.provider || '') });
        });
        if (mergedSources.length) {
            existing.sources = mergedSources;
            existing.url = mergedSources[0].url;
            existing.sourceProvider = mergedSources[0].provider;
        }
        existing.releaseDate = existing.releaseDate || release.release_date || '';
        existing.releaseType = existing.releaseType || release.release_type || '';
        existing.recordLabel = existing.recordLabel || release.label || '';
        existing.updatedAt = now;
        saveCloudTracks();
        scheduleServerBackup();
        tracks = tgMediaTracks.concat(myMusic, savedTracks);
        return { item: existing, linked: true, added: false };
    }

    var collectionType = fxCatalogReleaseCollectionKind(release);
    var item = {
        id: now,
        type: 'note',
        collectionType: collectionType,
        title: String(release.title || 'Без названия'),
        status: 'plan',
        score: '',
        artist: artistNames,
        pl: 'notes',
        url: sources.length ? sources[0].url : '',
        sources: sources,
        cover: String(release.artwork_url || ''),
        review: '',
        sourceProvider: sources.length ? sources[0].provider : '',
        visibility: 'private',
        catalogReleasePublicId: String(release.public_id),
        catalogArtistPublicId: artistPublicIds[0] || null,
        catalogArtistPublicIds: artistPublicIds,
        releaseDate: String(release.release_date || ''),
        releaseType: String(release.release_type || ''),
        recordLabel: String(release.label || ''),
        createdAt: now,
        updatedAt: now
    };
    savedTracks.unshift(item);
    saveCloudTracks();
    scheduleServerBackup();
    tracks = tgMediaTracks.concat(myMusic, savedTracks);
    return { item: item, linked: false, added: true };
}

function fxRenderReleaseCollectionAction(parent, release) {
    var wrap = document.createElement('div');
    wrap.className = 'fx-catalog-collection-action-wrap';

    var button = document.createElement('button');
    button.type = 'button';
    button.className = 'fx-catalog-collection-action';

    var hint = document.createElement('div');
    hint.className = 'fx-catalog-collection-hint';
    hint.setAttribute('role', 'status');

    function updateState(entry) {
        if (entry && entry.item) {
            button.disabled = !!entry.linked;
            button.classList.toggle('added', !!entry.linked);
            if (entry.linked) {
                button.textContent = fxLanguage === 'en' ? '✓ In Collection' : '✓ Уже в Коллекции';
                var state = statusMap[entry.item.status || 'plan'];
                hint.textContent = fxLanguage === 'en'
                    ? 'Your personal status: ' + (state ? state.label : 'Planned') + '.'
                    : 'Ваш статус: ' + (state ? state.label : '📋 В планах') + '.';
            } else {
                button.textContent = fxLanguage === 'en' ? 'Link my Collection card' : 'Связать с моей карточкой';
                hint.textContent = fxLanguage === 'en'
                    ? 'This release is already in your Collection. Linking will preserve your status, rating and review.'
                    : 'Этот релиз уже есть в Коллекции. Связь сохранит ваш статус, оценку и рецензию.';
            }
            return;
        }
        button.disabled = false;
        button.classList.remove('added');
        button.textContent = fxLanguage === 'en' ? '＋ Add to Collection' : '＋ Добавить в Коллекцию';
        hint.textContent = fxLanguage === 'en'
            ? 'It will be added as Planned. You can rate it later.'
            : 'Добавится со статусом «В планах». Оценку можно поставить позже.';
    }

    updateState(fxFindCollectionReleaseEntry(release));
    button.addEventListener('click', function() {
        var result = fxSaveCatalogReleaseToCollection(release);
        if (!result || !result.item) return;
        updateState({ item: result.item, linked: true, sourceMatch: false });
        renderPersonalCollectionEntry();
    });

    wrap.append(button, hint);
    parent.appendChild(wrap);

    function renderPersonalCollectionEntry() {
        var match = fxFindCollectionReleaseEntry(release);
        var previous = parent.querySelector('[data-fx-personal-collection]');
        if (previous) previous.remove();
        if (!match || !match.item) return;
        var item = match.item;
        var section = document.createElement('section');
        section.className = 'fx-catalog-section';
        section.setAttribute('data-fx-personal-collection', '1');
        section.appendChild(fxCatalogCreateText('h3', '',
            fxLanguage === 'en' ? 'Your Collection entry' : 'Твоя карточка в Коллекции'));
        var status = getCollectionStatusPresentation(item.status || 'plan', false);
        section.appendChild(fxCatalogCreateText('div', 'fx-catalog-description',
            status.label + (item.score
                ? ' · ★ ' + item.score + '/10'
                : ' · ' + (fxLanguage === 'en' ? 'Not rated' : 'Без оценки'))));
        if (item.review) {
            section.appendChild(fxCatalogCreateText('div', 'fx-catalog-description', item.review));
        }
        var edit = fxCatalogCreateText('button', 'fx-catalog-collection-action',
            fxLanguage === 'en' ? 'Edit my Collection card' : 'Редактировать карточку Коллекции');
        edit.type = 'button';
        edit.addEventListener('click', function() { editNote(item.id); });
        section.appendChild(edit);
        parent.appendChild(section);
    }

    renderPersonalCollectionEntry();
}

function fxFindCollectionArtistEntry(artist) {
    if (!artist || !artist.public_id) return null;
    var publicId = String(artist.public_id);
    var entries = (Array.isArray(savedTracks) ? savedTracks : []).filter(function(item) {
        return item && item.type === 'note' &&
            String(item.collectionType || 'artist') === 'artist';
    });
    var exact = entries.find(function(item) {
        return String(item.catalogArtistPublicId || '') === publicId;
    });
    if (exact) return { item: exact, linked: true };

    var name = String(artist.name || '').trim().toLocaleLowerCase();
    if (!name) return null;
    var byName = entries.find(function(item) {
        var existingId = String(item.catalogArtistPublicId || '');
        return (!existingId || existingId === publicId) &&
            String(item.title || '').trim().toLocaleLowerCase() === name;
    });
    return byName ? { item: byName, linked: false } : null;
}

function fxSaveCatalogArtistToCollection(artist) {
    if (!artist || !artist.public_id || !artist.name) return null;
    var match = fxFindCollectionArtistEntry(artist);
    var sources = [];
    (Array.isArray(artist.external_links) ? artist.external_links : []).forEach(function(link) {
        var url = String(link && link.url || '').trim();
        if (!/^https:\/\/\S+$/i.test(url)) return;
        var providerInfo = getCollectionSourceInfo(url, link.provider || '');
        sources.push({
            url: url,
            provider: providerInfo ? providerInfo.id : String(link.provider || '')
        });
    });
    sources = sources.slice(0, 4);
    var now = Date.now();

    if (match && match.item) {
        var existing = match.item;
        existing.catalogArtistPublicId = String(artist.public_id);
        if (!existing.artist) existing.artist = String(artist.name);
        if (!existing.cover && artist.image_url) existing.cover = String(artist.image_url);

        var merged = getCollectionSourceEntries(existing).concat(sources);
        var mergedSources = [];
        var seen = Object.create(null);
        merged.forEach(function(source) {
            var url = String(source && source.url || '').trim();
            var key = url.toLowerCase();
            if (!url || seen[key] || mergedSources.length >= 4) return;
            seen[key] = true;
            var providerInfo = getCollectionSourceInfo(url, source.provider || '');
            mergedSources.push({
                url: url,
                provider: providerInfo ? providerInfo.id : String(source.provider || '')
            });
        });
        if (mergedSources.length) {
            existing.sources = mergedSources;
            existing.url = mergedSources[0].url;
            existing.sourceProvider = mergedSources[0].provider;
        }
        existing.updatedAt = now;
        saveCloudTracks();
        scheduleServerBackup();
        tracks = tgMediaTracks.concat(myMusic, savedTracks);
        return { item: existing, linked: true, added: false };
    }

    var firstSource = sources[0] || null;
    var item = {
        id: now,
        type: 'note',
        collectionType: 'artist',
        title: String(artist.name),
        status: 'plan',
        score: '',
        artist: String(artist.name),
        pl: 'notes',
        url: firstSource ? firstSource.url : '',
        sources: sources,
        cover: String(artist.image_url || ''),
        review: '',
        sourceProvider: firstSource ? firstSource.provider : '',
        visibility: 'private',
        catalogArtistPublicId: String(artist.public_id),
        createdAt: now,
        updatedAt: now
    };
    savedTracks.unshift(item);
    saveCloudTracks();
    scheduleServerBackup();
    tracks = tgMediaTracks.concat(myMusic, savedTracks);
    return { item: item, linked: true, added: true };
}

function fxRenderArtistCollectionStats(parent, artist) {
    if (!parent || !artist) return;
    var section = parent.querySelector('[data-fx-artist-collection-stats]');
    if (!section) {
        section = document.createElement('div');
        section.className = 'fx-catalog-artist-stats';
        section.setAttribute('data-fx-artist-collection-stats', '1');
        var hero = parent.querySelector('.fx-catalog-artist-hero');
        if (hero && hero.nextSibling) parent.insertBefore(section, hero.nextSibling);
        else parent.appendChild(section);
    }
    section.replaceChildren();

    var match = fxFindCollectionArtistEntry(artist);
    var item = match && match.item ? match.item : null;
    var status = item
        ? getCollectionStatusPresentation(item.status || 'plan', false)
        : { label: fxLanguage === 'en' ? 'Not in Collection' : 'Не в Коллекции', color: 'var(--text-sub)' };

    var ratingCard = document.createElement('div');
    ratingCard.className = 'fx-catalog-artist-stat';
    ratingCard.appendChild(fxCatalogCreateText('div', 'fx-catalog-artist-stat-label',
        fxLanguage === 'en' ? 'RATING' : 'ОЦЕНКА'));
    var ratingValue = fxCatalogCreateText('div', 'fx-catalog-artist-stat-value',
        item && item.score ? '★ ' + item.score + '/10' : (fxLanguage === 'en' ? 'Not rated' : 'Без оценки'));
    ratingValue.style.color = item && item.score ? '#f59e0b' : 'var(--text-sub)';
    ratingCard.appendChild(ratingValue);

    var statusCard = document.createElement('div');
    statusCard.className = 'fx-catalog-artist-stat';
    statusCard.appendChild(fxCatalogCreateText('div', 'fx-catalog-artist-stat-label',
        fxLanguage === 'en' ? 'STATUS' : 'СТАТУС'));
    var statusValue = fxCatalogCreateText('div', 'fx-catalog-artist-stat-value', status.label);
    statusValue.style.color = status.color || 'var(--text-sub)';
    statusCard.appendChild(statusValue);

    section.append(ratingCard, statusCard);
}

function fxRenderArtistCollectionAction(parent, artist) {
    var wrap = document.createElement('div');
    wrap.className = 'fx-catalog-collection-action-wrap';
    var button = document.createElement('button');
    button.type = 'button';
    button.className = 'fx-catalog-collection-action';
    var hint = document.createElement('div');
    hint.className = 'fx-catalog-collection-hint';
    hint.setAttribute('role', 'status');

    function updateState(entry) {
        if (entry && entry.item) {
            button.disabled = !!entry.linked;
            button.classList.toggle('added', !!entry.linked);
            if (entry.linked) {
                button.textContent = fxLanguage === 'en' ? '✓ In Collection' : '✓ Уже в Коллекции';
                var state = statusMap[entry.item.status || 'plan'];
                hint.textContent = fxLanguage === 'en'
                    ? 'Your status, rating and comment stay in your Collection.'
                    : 'Твой статус, оценка и комментарий сохраняются в Коллекции.';
            } else {
                button.textContent = fxLanguage === 'en' ? 'Link my Collection card' : 'Связать с моей карточкой';
                hint.textContent = fxLanguage === 'en'
                    ? 'The existing status, rating and comment will be preserved.'
                    : 'Существующие статус, оценка и комментарий сохранятся.';
            }
            return;
        }
        button.disabled = false;
        button.classList.remove('added');
        button.textContent = fxLanguage === 'en' ? '＋ Add to Collection' : '＋ Добавить в Коллекцию';
        hint.textContent = fxLanguage === 'en'
            ? 'Add this artist to your personal Collection.'
            : 'Добавить этого исполнителя в личную Коллекцию.';
    }

    updateState(fxFindCollectionArtistEntry(artist));
    button.addEventListener('click', function() {
        var result = fxSaveCatalogArtistToCollection(artist);
        if (!result || !result.item) return;
        updateState({ item: result.item, linked: true });
        fxRenderArtistCollectionStats(parent, artist);
        fxHaptic('success');
    });
    wrap.append(button, hint);
    parent.appendChild(wrap);
}

function fxCatalogArtistTypeLabel(type) {
    var key = String(type || '').toLowerCase();
    var labels = {
        person: fxLanguage === 'en' ? 'Artist' : 'Исполнитель',
        group: fxLanguage === 'en' ? 'Group' : 'Группа',
        orchestra: fxLanguage === 'en' ? 'Orchestra' : 'Оркестр',
        project: fxLanguage === 'en' ? 'Music project' : 'Музыкальный проект',
        other: fxLanguage === 'en' ? 'Artist' : 'Исполнитель'
    };
    return labels[key] || (fxLanguage === 'en' ? 'Artist' : 'Исполнитель');
}

function fxCatalogArtistCountryName(code) {
    var value = String(code || '').trim().toUpperCase();
    if (!/^[A-Z]{2}$/.test(value)) return '';
    try {
        if (typeof Intl !== 'undefined' && Intl.DisplayNames) {
            var names = new Intl.DisplayNames([fxLanguage === 'en' ? 'en' : 'ru'], { type: 'region' });
            var resolved = names.of(value);
            if (resolved && resolved !== value) return resolved;
        }
    } catch (e) {}
    var fallback = {
        DE: 'Германия', US: 'США', GB: 'Великобритания', RU: 'Россия',
        FR: 'Франция', JP: 'Япония', KR: 'Южная Корея', CA: 'Канада',
        AU: 'Австралия', SE: 'Швеция', NO: 'Норвегия', FI: 'Финляндия',
        PL: 'Польша', UA: 'Украина', IT: 'Италия', ES: 'Испания',
        NL: 'Нидерланды', BR: 'Бразилия', MX: 'Мексика'
    };
    if (fxLanguage === 'en') {
        var english = { DE: 'Germany', US: 'United States', GB: 'United Kingdom', RU: 'Russia',
            FR: 'France', JP: 'Japan', KR: 'South Korea', CA: 'Canada', AU: 'Australia',
            SE: 'Sweden', NO: 'Norway', FI: 'Finland', PL: 'Poland', UA: 'Ukraine',
            IT: 'Italy', ES: 'Spain', NL: 'Netherlands', BR: 'Brazil', MX: 'Mexico' };
        return english[value] || value;
    }
    return fallback[value] || value;
}

function fxCatalogRussianYears(value) {
    var number = Math.abs(Number(value) || 0);
    var lastTwo = number % 100;
    var last = number % 10;
    if (lastTwo >= 11 && lastTwo <= 14) return 'лет';
    if (last === 1) return 'год';
    if (last >= 2 && last <= 4) return 'года';
    return 'лет';
}

function fxCatalogArtistTimeline(artist) {
    var type = String(artist && artist.artist_type || '').toLowerCase();
    var startText = String(artist && artist.begin_date || '').trim();
    var endText = String(artist && artist.end_date || '').trim();
    var start = startText.match(/^(\d{4})(?:-(\d{2})(?:-(\d{2}))?)?/);
    var end = endText.match(/^(\d{4})(?:-(\d{2})(?:-(\d{2}))?)?/);
    var startYear = start ? Number(start[1]) : 0;
    var endYear = end ? Number(end[1]) : 0;
    if (!startYear && !endYear) return '';

    if (type === 'person') {
        if (!startYear) return endYear ? (fxLanguage === 'en' ? 'Died ' + endYear : 'Умер в ' + endYear) : '';
        if (endYear) {
            var ageAtDeath = Math.max(0, endYear - startYear);
            return fxLanguage === 'en'
                ? 'Lived ' + startYear + '–' + endYear + (ageAtDeath ? ' · ' + ageAtDeath + ' years' : '')
                : 'Жил: ' + startYear + '–' + endYear + (ageAtDeath ? ' · ' + ageAtDeath + ' ' + fxCatalogRussianYears(ageAtDeath) : '');
        }
        var age = new Date().getFullYear() - startYear;
        if (start[2] && Number(start[2]) > 0) {
            var month = Number(start[2]);
            var day = Number(start[3]) > 0 ? Number(start[3]) : 1;
            var birthday = new Date(new Date().getFullYear(), month - 1, day);
            if (Date.now() < birthday.getTime()) age -= 1;
        }
        return fxLanguage === 'en'
            ? 'Born ' + startYear + (age >= 0 ? ' · ' + age + ' years old' : '')
            : 'Родился: ' + startYear + (age >= 0 ? ' · ' + age + ' ' + fxCatalogRussianYears(age) : '');
    }

    if (startYear && endYear) {
        return fxLanguage === 'en'
            ? 'Active ' + startYear + '–' + endYear
            : 'Деятельность: ' + startYear + '–' + endYear;
    }
    if (startYear) {
        return fxLanguage === 'en' ? 'Since ' + startYear : 'С ' + startYear + ' года';
    }
    return fxLanguage === 'en' ? 'Until ' + endYear : 'До ' + endYear + ' года';
}

function renderFxCatalogEntityPage() {
    var box = document.getElementById('media-list');
    if (!box || !fxCatalogPage) return;
    if (fxDurationObserver) fxDurationObserver.disconnect();
    box.replaceChildren();
    fxCatalogShowSubpageHeader(
        fxCatalogPage.data && fxCatalogPage.data.name
            ? fxCatalogPage.data.name
            : fxCatalogPage.data && fxCatalogPage.data.title
                ? fxCatalogPage.data.title : 'Каталог FX'
    );

    if (fxCatalogPage.loading) {
        box.appendChild(fxCatalogCreateText('div', 'fx-catalog-empty',
            fxLanguage === 'en' ? 'Loading catalog card…' : 'Загружаем карточку каталога…'));
        return;
    }
    if (fxCatalogPage.error || !fxCatalogPage.data) {
        box.appendChild(fxCatalogCreateText('div', 'fx-catalog-empty',
            fxCatalogPage.error || 'Карточка не найдена или больше не опубликована.'));
        return;
    }

    var data = fxCatalogPage.data;
    var isArtistPage = fxCatalogPage.type === 'artist';
    var page = document.createElement('div');
    page.className = 'fx-catalog-page' + (isArtistPage ? ' fx-catalog-artist-page' : '');

    var hero = document.createElement('div');
    hero.className = isArtistPage ? 'fx-catalog-hero fx-catalog-artist-hero' : 'fx-catalog-hero';
    var image = document.createElement('img');
    var primaryImageUrl = String(data.image_url || data.artwork_url || '').trim();
    var fallbackImageUrl = String(data.fallback_image_url || '').trim();
    var imageUrl = primaryImageUrl || fallbackImageUrl;
    image.src = imageUrl || defaultCover;
    image.alt = data.name || data.title || 'FX Catalog';
    image.loading = 'eager';
    image.decoding = 'async';
    image.className = isArtistPage ? 'fx-catalog-artist-avatar' : '';
    image.onerror = function() {
        if (fallbackImageUrl && fallbackImageUrl !== this.src && fallbackImageUrl !== primaryImageUrl) {
            this.src = fallbackImageUrl;
            return;
        }
        this.onerror = null;
        this.src = defaultCover;
        this.classList.add('is-placeholder');
    };
    if (isArtistPage && !primaryImageUrl) {
        fxSetCatalogArtistImage(data, image, { eager: true, fallbackUrl: fallbackImageUrl });
    }
    if (imageUrl || isArtistPage) {
        image.classList.add('is-zoomable');
        image.setAttribute('role', 'button');
        image.setAttribute('tabindex', '0');
        image.setAttribute('aria-label', fxLanguage === 'en' ? 'Open artist image' : 'Открыть фотографию');
        image.addEventListener('click', function(event) {
            event.stopPropagation();
            if (image.src && image.src !== defaultCover) openImageViewer(image.src);
        });
        image.addEventListener('keydown', function(event) {
            if (event.key === 'Enter' || event.key === ' ') {
                event.preventDefault();
                if (image.src && image.src !== defaultCover) openImageViewer(image.src);
            }
        });
    }

    if (isArtistPage) {
        image.loading = 'eager';
        hero.appendChild(image);

        var identity = document.createElement('div');
        identity.className = 'fx-catalog-artist-identity';
        identity.appendChild(fxCatalogCreateText('div', 'fx-catalog-artist-kind',
            fxCatalogArtistTypeLabel(data.artist_type)));
        identity.appendChild(fxCatalogCreateText('h1', 'fx-catalog-artist-name',
            data.name || (fxLanguage === 'en' ? 'Unknown artist' : 'Неизвестный исполнитель')));
        if (fxIsCatalogAdmin && typeof window.fxCreateArtistEditButton === 'function') {
            var artistEditButton = window.fxCreateArtistEditButton(data.public_id || fxCatalogPage.id);
            if (artistEditButton) {
                artistEditButton.classList.add('fx-catalog-detail-edit');
                artistEditButton.textContent = fxLanguage === 'en' ? 'Edit artist card' : 'Редактировать карточку';
                identity.appendChild(artistEditButton);
            }
        }

        var artistMeta = [
            fxCatalogArtistCountryName(data.country_code),
            fxCatalogArtistTimeline(data)
        ].filter(Boolean).join(' · ');
        if (artistMeta) {
            identity.appendChild(fxCatalogCreateText('div', 'fx-catalog-artist-subtitle', artistMeta));
        }
        if (data.disambiguation) {
            identity.appendChild(fxCatalogCreateText('div', 'fx-catalog-artist-disambiguation', data.disambiguation));
        }
    } else {
        hero.appendChild(image);
        hero.appendChild(fxCatalogCreateText('h2', '', data.name || data.title || 'Без названия'));
        var releaseSubtitle = fxCatalogCreateText('div', 'fx-catalog-subtitle',
            [data.release_type, data.release_date, data.label].filter(Boolean).join(' · '));
        hero.appendChild(releaseSubtitle);
        if (fxCatalogPage.type === 'release') {
            var heroAppleBadge = fxCreateAppleMusicBadge(data.artwork_store_url);
            if (heroAppleBadge) hero.appendChild(heroAppleBadge);
        }
        if (data.disambiguation) {
            hero.appendChild(fxCatalogCreateText('div', 'fx-catalog-subtitle', data.disambiguation));
        }
    }
    if (isArtistPage) {
        hero.appendChild(identity);
        if (data.description) {
            var summaryWrap = document.createElement('div');
            summaryWrap.className = 'fx-catalog-artist-summary-wrap';
            var summary = fxCatalogCreateText('div', 'fx-catalog-artist-summary is-collapsed', data.description);
            summaryWrap.appendChild(summary);
            if (String(data.description).length > 190) {
                var more = document.createElement('button');
                more.type = 'button';
                more.className = 'fx-catalog-artist-summary-toggle';
                more.textContent = fxLanguage === 'en' ? 'Read more' : 'Читать полностью';
                more.setAttribute('aria-expanded', 'false');
                more.addEventListener('click', function() {
                    var expanded = summary.classList.toggle('is-expanded');
                    summary.classList.toggle('is-collapsed', !expanded);
                    more.setAttribute('aria-expanded', expanded ? 'true' : 'false');
                    more.textContent = expanded
                        ? (fxLanguage === 'en' ? 'Show less' : 'Свернуть')
                        : (fxLanguage === 'en' ? 'Read more' : 'Читать полностью');
                });
                summaryWrap.appendChild(more);
            } else {
                summary.classList.remove('is-collapsed');
            }
            hero.appendChild(summaryWrap);
        }
    }
    page.appendChild(hero);

    if (isArtistPage) {
        fxRenderArtistCollectionStats(page, data);
        fxRenderArtistCollectionAction(page, data);
    }

    if (data.description && !isArtistPage) {
        page.appendChild(fxCatalogCreateText('div', 'fx-catalog-description', data.description));
    }

    if (isArtistPage && Array.isArray(data.genres) && data.genres.length) {
        var genres = fxCatalogSection(page, fxLanguage === 'en' ? 'Genres' : 'Жанры');
        data.genres.forEach(function(genre) {
            genres.appendChild(fxCatalogCreateText('span', 'fx-catalog-pill', genre.name));
        });
    }

    if (isArtistPage && Array.isArray(data.external_links) && data.external_links.length) {
        var profiles = fxCatalogSection(page, fxLanguage === 'en' ? 'Profiles and links' : 'Профили и ссылки');
        fxCatalogRenderLinks(profiles, data.external_links);
    } else if (!isArtistPage) {
        fxCatalogRenderLinks(page, data.external_links);
    }

    if (fxCatalogPage.type === 'release') {
        fxRenderReleaseCollectionAction(page, data);
    }

    if (isArtistPage) {
        if (Array.isArray(data.aliases) && data.aliases.length) {
            var aliases = fxCatalogSection(page, fxLanguage === 'en' ? 'Also known as' : 'Другие имена');
            data.aliases.forEach(function(alias) {
                aliases.appendChild(fxCatalogCreateText('span', 'fx-catalog-pill', alias.alias));
            });
        }

        var releases = fxCatalogSection(page, fxLanguage === 'en' ? 'Releases' : 'Релизы');
        if (Array.isArray(data.releases) && data.releases.length) {
            data.releases.forEach(function(release) {
                var row = document.createElement('button');
                row.type = 'button';
                row.className = 'fx-catalog-row';
                var cover = document.createElement('img');
                cover.loading = 'lazy';
                cover.src = release.artwork_url || defaultCover;
                cover.onerror = function() { this.src = defaultCover; };
                var main = document.createElement('div');
                main.className = 'fx-catalog-row-main';
                main.append(
                    fxCatalogCreateText('div', 'fx-catalog-row-title', release.title),
                    fxCatalogCreateText('div', 'fx-catalog-row-meta',
                        [release.release_type, release.release_date, String(release.track_count || 0) + ' треков'].filter(Boolean).join(' · '))
                );
                row.append(cover, main);
                row.addEventListener('click', function() { openFxCatalogRelease(release.public_id); });
                var releaseRow = document.createElement('div');
                releaseRow.className = 'fx-catalog-release-row';
                releaseRow.appendChild(row);
                var releaseAppleBadge = fxCreateAppleMusicBadge(release.artwork_store_url);
                if (releaseAppleBadge) releaseRow.appendChild(releaseAppleBadge);
                releases.appendChild(releaseRow);
            });
        } else {
            releases.appendChild(fxCatalogCreateText('div', 'fx-catalog-empty',
                fxLanguage === 'en' ? 'No public releases yet.' : 'Публичных релизов пока нет.'));
        }

        var tracksSection = fxCatalogSection(page, fxLanguage === 'en' ? 'Tracks' : 'Композиции');
        if (Array.isArray(data.tracks) && data.tracks.length) {
            data.tracks.forEach(function(track, index) {
                tracksSection.appendChild(fxCatalogTrackCard(track, index + 1, track.release_public_id || null));
            });
        } else {
            tracksSection.appendChild(fxCatalogCreateText('div', 'fx-catalog-empty',
                fxLanguage === 'en' ? 'No published tracks yet.' : 'Опубликованных треков пока нет.'));
        }
    } else {
        var artists = fxCatalogSection(page, fxLanguage === 'en' ? 'Artists' : 'Исполнители');
        if (Array.isArray(data.artists) && data.artists.length) {
            data.artists.forEach(function(artist) {
                var button = fxCatalogCreateText('button', 'fx-catalog-pill', artist.name);
                button.type = 'button';
                button.disabled = !artist.public_id;
                if (artist.public_id) button.addEventListener('click', function() {
                    openFxCatalogArtist(artist.public_id);
                });
                artists.appendChild(button);
            });
        } else {
            artists.appendChild(fxCatalogCreateText('div', 'fx-catalog-empty',
                fxLanguage === 'en' ? 'Artist information is not linked yet.' : 'Исполнители пока не связаны с релизом.'));
        }

        var tracksSection = fxCatalogSection(page, fxLanguage === 'en' ? 'Track list' : 'Трек-лист');
        if (Array.isArray(data.tracks) && data.tracks.length) {
            data.tracks.forEach(function(track, index) {
                var releaseTrack = Object.assign({}, track);
                if (!releaseTrack.artwork_url && data.artwork_url) {
                    releaseTrack.artwork_url = data.artwork_url;
                }
                tracksSection.appendChild(fxCatalogTrackCard(
                    releaseTrack, String(track.disc_number || 1) + '.' + String(track.track_number || index + 1),
                    fxCatalogPage.id
                ));
            });
        } else {
            tracksSection.appendChild(fxCatalogCreateText('div', 'fx-catalog-empty',
                fxLanguage === 'en' ? 'No published tracks in this release.' : 'В релизе пока нет опубликованных треков.'));
        }
    }

    box.appendChild(page);
    applyLanguage(fxLanguage);
}

function openFxCatalogEntity(type, publicId) {
    if (!publicId || !SYNC_URL) return;
    if (fxCatalogPage) {
        fxCatalogPageStack.push(fxCatalogPage);
    } else {
        fxCatalogReturnSection = currentPl;
        fxCatalogPageStack = [];
    }
    var cacheKey = String(type) + ':' + String(publicId);
    var cached = fxCatalogEntityCache[cacheKey];
    var cacheFresh = !!(cached && cached.data && Date.now() - cached.loadedAt < 5 * 60 * 1000);
    fxCatalogPage = {
        type: type,
        id: String(publicId),
        loading: !cached,
        data: cached ? cached.data : null,
        error: ''
    };
    currentPl = 'catalog-entity';
    fxCatalogShowSubpageHeader('Каталог FX');
    renderFxCatalogEntityPage();
    if (cacheFresh) return;

    var path = type === 'artist' ? '/api/catalog/artists/' : '/api/catalog/releases/';
    var page = fxCatalogPage;
    fetch(SYNC_URL.replace(/\/$/, '') + path + encodeURIComponent(publicId), {
        method: 'GET',
        cache: 'default'
    }).then(function(response) {
        return response.json().catch(function() { return {}; }).then(function(result) {
            if (!response.ok || !result || result.status !== 'ok' || !result.item) {
                throw new Error((result && result.message) || ('HTTP ' + response.status));
            }
            return result.item;
        });
    }).then(function(item) {
        fxCatalogEntityCache[cacheKey] = { data: item, loadedAt: Date.now() };
        if (fxCatalogPage !== page) return;
        page.loading = false;
        page.data = item;
        renderFxCatalogEntityPage();
    }).catch(function(error) {
        if (fxCatalogPage !== page) return;
        page.loading = false;
        if (!page.data) {
            page.error = String(error && error.message ? error.message : error);
        } else {
            // Keep the cached artist card visible if a background refresh fails.
            console.warn('FX catalog card refresh failed:', error);
        }
        renderFxCatalogEntityPage();
    });
}

function openFxCatalogArtist(publicId) {
    openFxCatalogEntity('artist', publicId);
}

function openFxCatalogRelease(publicId) {
    openFxCatalogEntity('release', publicId);
}

// --- ВОЗВРАТ ИЗ ПОДСТРАНИЦЫ МЕДИА ---
function backToMainMedia() {
    selectMediaSection('all', 'Все треки');
}

function backFromMediaSubpage() {
    if (fxCatalogPage) {
        if (fxCatalogPageStack.length) {
            fxCatalogPage = fxCatalogPageStack.pop();
            currentPl = 'catalog-entity';
            renderFxCatalogEntityPage();
            return;
        }
        var previousSection = fxCatalogReturnSection || 'all';
        var previousTab = fxCatalogReturnTab;
        fxCatalogReturnTab = null;
        fxCatalogPage = null;
        fxCatalogPageStack = [];
        fxCatalogReturnSection = null;
        if (previousTab === 'home') {
            var previousHomeView = fxCatalogReturnHomeView || 'home';
            fxCatalogReturnHomeView = 'home';
            switchTab('home');
            if (previousHomeView !== 'home') setHomeDirectoryView(previousHomeView);
            return;
        }
        if (previousTab === 'notes') {
            switchTab('notes');
            return;
        }
        var openedPlaylist = userPlaylists.find(function(pl) {
            return String(pl.id) === String(previousSection);
        });
        if (openedPlaylist) {
            selectMediaSection(openedPlaylist.id, openedPlaylist.name || 'Плейлист');
        } else if (previousSection === 'recent') {
            selectMediaSection('recent', fxLanguage === 'en' ? 'Recently played' : 'Недавно прослушано');
        } else if (previousSection === 'playlists') {
            selectMediaSection('playlists', fxLanguage === 'en' ? 'Playlists' : 'Плейлисты');
        } else {
            selectMediaSection('all', fxLanguage === 'en' ? 'All tracks' : 'Все треки');
        }
        return;
    }

    var openedPlaylist = userPlaylists.find(function(pl) {
        return String(pl.id) === String(currentPl);
    });
    if (openedPlaylist) {
        selectMediaSection('playlists', 'Плейлисты');
        return;
    }
    backToMainMedia();
}

function selectMediaSection(id, name) {
    if (id !== 'catalog-entity') {
        fxCatalogReturnTab = null;
        fxCatalogPage = null;
        fxCatalogPageStack = [];
        fxCatalogReturnSection = null;
    }
    currentPl = id;
    if (id === 'all') {
        fxMediaSortMode = normalizeMediaSortModeForAllTracks(fxMediaSortMode);
        try { localStorage.setItem(FX_MEDIA_SORT_STORAGE_KEY, fxMediaSortMode); } catch (e) {}
    }
    var box = document.getElementById('media-list'); 
    if(box) box.innerHTML = '';
    
    var isSubPage = (id === 'playlists' || id === 'recent');
    
    if (isSubPage) {
        document.querySelector('.header').style.display = 'none'; // Прячем главную шапку "Медиа"
        document.getElementById('vmp-playlists').style.display = 'none';
        document.getElementById('media-main-header').style.display = 'none';
        
        document.getElementById('media-back-header').style.display = 'flex'; // Показываем шапку подстраницы
        document.getElementById('media-back-title').innerText = name;
    } else {
        document.querySelector('.header').style.display = 'flex'; // Возвращаем главную шапку
        document.getElementById('vmp-playlists').style.display = 'grid';
        document.getElementById('media-main-header').style.display = 'flex';
        
        document.getElementById('media-back-header').style.display = 'none';
        document.getElementById('media-sub-title').innerText = name;
    }
    syncTelegramPlayerBackButton();
    
    if (id === 'recent') {
        if (recentTracks.length === 0) {
            if (box) box.innerHTML = '<div style="text-align:center; color:var(--text-sub); padding:20px;">' +
                (fxLanguage === 'en' ? 'You have not listened to anything yet.' : 'Вы пока ничего не слушали.') + '</div>';
            applyLanguage(fxLanguage);
            return;
        }
        browseList = recentTracks.slice(); 
        renderMediaList(); 
        return;
    } 
    
    if (id === 'playlists') { 
        renderPlaylistsGrid(); 
        return; 
    }
    
    browseList = (id === 'all') ? tracks.filter(function(x) { return x.type !== 'note'; }) : tracks.filter(function(x) { return x.pl === id; });
    renderMediaList();
}

function refreshCurrentMediaView(rebuildPlaylistDetails) {
    if (fxCatalogPage || currentPl === 'catalog-entity') {
        renderFxCatalogEntityPage();
        return;
    }
    if (currentPl === 'all') {
        browseList = tracks.filter(function(x) { return x && x.type !== 'note'; });
        renderMediaList();
        return;
    }
    if (currentPl === 'playlists') {
        renderPlaylistsGrid();
        return;
    }
    if (currentPl === 'recent') {
        browseList = recentTracks.slice();
        renderMediaList();
        return;
    }

    var openedPlaylist = userPlaylists.find(function(pl) {
        return String(pl.id) === String(currentPl);
    });
    if (openedPlaylist) {
        if (rebuildPlaylistDetails) {
            openPlaylistDetails(openedPlaylist.id);
        } else {
            // При старте трека обновляем только активную строку, не перерисовывая экран и не сбрасывая прокрутку.
            var rows = document.querySelectorAll('#media-list .track-item');
            Array.prototype.forEach.call(rows, function(row) {
                if (row._fxTrack) row.classList.toggle('active', isTrackPlaying(row._fxTrack));
            });
            updatePlaylistDurationSummary(openedPlaylist.id);
        }
        return;
    }
    renderMediaList();
}

// --- ЗАКРЕПЛЕНИЕ ПЛЕЙЛИСТОВ ---
function isPlaylistPinned(playlist) {
    return !!(playlist && (playlist.pinned === true || Number(playlist.pinnedAt) > 0));
}

function togglePlaylistPin(id) {
    var pl = userPlaylists.find(function(item) { return String(item.id) === String(id); });
    if (!pl) return;

    if (isPlaylistPinned(pl)) {
        pl.pinned = false;
        delete pl.pinnedAt;
    } else {
        var pinnedCount = userPlaylists.filter(isPlaylistPinned).length;
        if (pinnedCount >= 2) {
            alert('Можно закрепить не более двух плейлистов. Сначала открепите один из закреплённых.');
            return;
        }
        pl.pinned = true;
        pl.pinnedAt = Date.now();
    }

    persistPlaylistsLocal();
    if (currentPl === 'playlists') renderPlaylistsGrid();
}

// --- ПОДСЧЁТ ПРОДОЛЖИТЕЛЬНОСТИ ПЛЕЙЛИСТА ---
function getPlaylistDurationSummary(playlist) {
    var items = playlist && Array.isArray(playlist.tracks) ? playlist.tracks : [];
    if (!items.length) return fxLanguage === 'en' ? '0 min.' : '0 мин.';

    var total = 0;
    var known = 0;
    items.forEach(function(track) {
        var duration = getTrackDuration(track);
        if (duration > 0) {
            total += duration;
            known++;
        }
    });

    if (!known) return fxLanguage === 'en' ? 'calculating' : 'рассчитывается';
    var estimatedTotal = total / known * items.length;
    return (known < items.length ? '~' : '') + formatDuration(estimatedTotal);
}

function updatePlaylistDurationSummary(id) {
    var pl = userPlaylists.find(function(item) { return String(item.id) === String(id); });
    var summary = document.getElementById('playlist-duration-summary');
    if (!pl || !summary || String(currentPl) !== String(id)) return;

    var count = Array.isArray(pl.tracks) ? pl.tracks.length : 0;
    summary.textContent = fxLanguage === 'en'
        ? count + ' tracks · Playlist time: ' + getPlaylistDurationSummary(pl)
        : count + ' треков · Время плейлиста: ' + getPlaylistDurationSummary(pl);
}

// --- ОТРИСОВКА СЕТКИ ПЛЕЙЛИСТОВ ---
function renderPlaylistsGrid() {
    var box = document.getElementById('media-list');
    if (!box) return;
    box.innerHTML = '';
    if (!userPlaylists) userPlaylists = [];
    var searchInput = document.getElementById('search-input');
    var query = searchInput ? searchInput.value.toLowerCase().trim() : '';
    var filtered = userPlaylists.filter(function(pl) {
        return !query || String(pl.name || '').toLowerCase().indexOf(query) !== -1;
    }).slice().sort(function(a, b) {
        var aPinned = isPlaylistPinned(a), bPinned = isPlaylistPinned(b);
        if (aPinned !== bPinned) return aPinned ? -1 : 1;
        if (aPinned && bPinned) {
            var orderA = Number(a.pinnedAt) || 0, orderB = Number(b.pinnedAt) || 0;
            if (orderA !== orderB) return orderA - orderB;
        }
        return userPlaylists.indexOf(a) - userPlaylists.indexOf(b);
    });
    if (!filtered.length) {
        box.innerHTML = '<div style="text-align:center;color:var(--text-sub);font-size:13px;padding-top:20px;">Плейлистов не найдено.</div>';
        applyLanguage(fxLanguage);
        return;
    }
    var grid = document.createElement('div');
    grid.className = 'playlists-grid';
    filtered.forEach(function(pl) {
        var card = document.createElement('div');
        card.className = 'playlist-grid-item';
        var coverWrap = document.createElement('div');
        coverWrap.style.cssText = 'position:relative;width:100%;';
        var image = document.createElement('img');
        image.src = pl.cover || defaultCover;
        image.loading = 'lazy';
        image.alt = pl.name || 'Обложка плейлиста';
        coverWrap.appendChild(image);
        var moodEmoji = playlistMoodEmoji(pl.mood);
        if (moodEmoji) {
            var moodBadge = document.createElement('span');
            moodBadge.className = 'playlist-mood-badge';
            moodBadge.textContent = moodEmoji;
            coverWrap.appendChild(moodBadge);
        }
        card.appendChild(coverWrap);
        var title = document.createElement('div');
        title.className = 'pl-title';
        title.textContent = pl.name || 'Без названия';
        card.appendChild(title);
        var subtitle = document.createElement('div');
        subtitle.className = 'pl-sub';
        subtitle.textContent = (Array.isArray(pl.tracks) ? pl.tracks.length : 0) + (fxLanguage === 'en' ? ' tracks' : ' треков');
        card.appendChild(subtitle);
        if (isPlaylistPinned(pl)) {
            var pin = document.createElement('span');
            pin.textContent = '📌';
            pin.className = 'playlist-pin-marker';
            pin.setAttribute('aria-label', 'Закреплённый плейлист');
            card.appendChild(pin);
        }
        card.onclick = function() { openPlaylistDetails(pl.id); };
        grid.appendChild(card);
    });
    box.appendChild(grid);
    applyLanguage(fxLanguage);
}

// --- ПЛЕЕР И ДВЕ НЕЗАВИСИМЫЕ ОЧЕРЕДИ ---
// Public play(index): starts a NEW queue from the currently browsed list.
function play(i) {
    var playlist = userPlaylists.find(function(pl) {
        return String(pl.id) === String(currentPl);
    });
    var sourceName = 'Медиатека';
    if (currentPl === 'all') sourceName = 'Все треки';
    else if (currentPl === 'recent') sourceName = 'Недавние треки';
    else if (playlist) sourceName = playlist.name || 'Плейлист';
    else if (currentPl) sourceName = String(currentPl);
    return startQueueFromList(browseList, i, activeQueueSlot, sourceName);
}

// Internal playback: moves inside the already active queue without replacing it.
function deferCurrentMediaViewRefresh(session) {
    window.setTimeout(function() {
        if (session !== fxPlaybackSession || session.slot !== activeQueueSlot) return;
        refreshCurrentMediaView();
    }, 0);
}


function requestFxSharedTrackStreamUrl(track) {
    var archiveId = track && Number(track.archiveDiscoveryId);
    var publicId = track && (track.catalogTrackId || (!archiveId ? track.id : ''));
    if (!SYNC_URL || (!archiveId && !publicId)) {
        return Promise.reject(new Error('Не удалось определить трек из общей ленты.'));
    }
    var path = archiveId
        ? '/api/catalog/discovery/archive/' + encodeURIComponent(archiveId) + '/stream-url'
        : '/api/catalog/discovery/tracks/' + encodeURIComponent(publicId) + '/stream-url';
    return fetch(SYNC_URL.replace(/\/$/, '') + path, {
        method: 'GET',
        cache: 'no-store'
    }).then(function(response) {
        return response.json().catch(function() { return {}; }).then(function(result) {
            if (!response.ok || !result || result.status !== 'ok' || !result.url) {
                throw new Error((result && result.message) || ('HTTP ' + response.status));
            }
            return result.url;
        });
    });
}

function playQueueTrack(i, options) {
    options = options || {};
    window._fxPlaybackQueueSlot = activeQueueSlot;
    syncActiveQueueAliases();
    if (i < 0 || i >= currentList.length) return;
    idx = i;
    var q = getActiveQueue();
    updateFullPlayerSourceLabel();
    q.index = idx;
    if (q.index > 20) {
        var trimHistory = q.index - 20;
        q.tracks.splice(0, trimHistory);
        q.index -= trimHistory;
        idx = q.index;
        syncActiveQueueAliases();
    }
    var x = currentList[idx];
    if (!x || x.type === 'note') return;
    updateFullPlayerPrimaryAction(x);


    if (x.type === 'fx_shared' && !options.sharedUrlReady) {
        var sharedSlot = activeQueueSlot;
        var sharedIndex = idx;
        var sharedKey = trackIdentity(x);
        q.isPlaying = false;
        q.playbackState = 'loading';
        syncBtns('⏳');
        requestFxSharedTrackStreamUrl(x).then(function(url) {
            var targetQueue = queueSlots[sharedSlot];
            var targetTrack = targetQueue && targetQueue.tracks[sharedIndex];
            if (activeQueueSlot !== sharedSlot || !targetTrack ||
                targetQueue.index !== sharedIndex || trackIdentity(targetTrack) !== sharedKey) return;
            targetTrack.url = url;
            playQueueTrack(sharedIndex, {
                resume: !!options.resume,
                sharedUrlReady: true
            });
        }).catch(function(error) {
            var targetQueue = queueSlots[sharedSlot];
            var targetTrack = targetQueue && targetQueue.tracks[sharedIndex];
            if (activeQueueSlot !== sharedSlot || !targetTrack ||
                targetQueue.index !== sharedIndex || trackIdentity(targetTrack) !== sharedKey) return;
            targetQueue.isPlaying = false;
            targetQueue.playbackState = 'error';
            persistDualQueues();
            syncBtns('!');
            alert((fxLanguage === 'en' ? 'Could not play this shared track: ' : 'Не удалось воспроизвести трек из общей ленты: ') +
                String(error && error.message ? error.message : error));
        });
        return;
    }

    if (x.type === 'fx_incoming' && !options.incomingUrlReady) {
        var pendingSlot = activeQueueSlot;
        var pendingIndex = idx;
        var pendingKey = trackIdentity(x);
        q.isPlaying = false;
        q.playbackState = 'loading';
        syncBtns('⏳');
        requestFxIncomingMediaStreamUrl(x).then(function(url) {
            var targetQueue = queueSlots[pendingSlot];
            var targetTrack = targetQueue && targetQueue.tracks[pendingIndex];
            if (activeQueueSlot !== pendingSlot || !targetTrack ||
                targetQueue.index !== pendingIndex || trackIdentity(targetTrack) !== pendingKey) return;
            targetTrack.url = url;
            playQueueTrack(pendingIndex, { resume: !!options.resume, incomingUrlReady: true });
        }).catch(function(error) {
            var targetQueue = queueSlots[pendingSlot];
            var targetTrack = targetQueue && targetQueue.tracks[pendingIndex];
            if (activeQueueSlot !== pendingSlot || !targetTrack ||
                targetQueue.index !== pendingIndex || trackIdentity(targetTrack) !== pendingKey) return;
            targetQueue.isPlaying = false;
            targetQueue.playbackState = 'error';
            persistDualQueues();
            syncBtns('!');
            alert((fxLanguage === 'en' ? 'Could not open this incoming track: ' : 'Не удалось открыть поступление: ') +
                String(error && error.message ? error.message : error));
        });
        return;
    }

    window._fxPlaybackKind = (x.type === 'fx_incoming' || x.type === 'fx_shared') ? 'audio' : (x.type || 'audio');
    var playbackSession = beginPlaybackSession(x);
    q.isPlaying = false;
    q.playbackState = 'loading';
    if ((x.type === 'tg_audio' || x.type === 'tg_video') && !x.url) {
        setPlaybackState('error', playbackSession);
        alert(fxLanguage === 'en'
            ? 'The link for this Telegram file has not refreshed yet. Check your connection and try again.'
            : 'Ссылка на этот Telegram-файл ещё не обновилась. Проверьте подключение и повторите запуск.');
        return;
    }
    var resumeAt = options.resume ? Math.max(0, Number(q.position) || 0) : 0;
    if (!options.resume) q.position = 0;
    q.insertCursor = idx + 1;
    q.isPlaying = false;
    addToRecent(x);
    var tc = cleanName(x.title);
    document.getElementById('mini-player').classList.add('visible');
    applyTrackCovers(x);
    document.getElementById('mini-title').textContent = tc;
    var miniArtistEl = document.getElementById('mini-artist');
    var videoLabel = fxLanguage === 'en' ? 'Telegram video' : 'Видео ТГ';
    if (miniArtistEl) miniArtistEl.textContent = x.type === 'tg_video' ? videoLabel : (x.artist || 'FXMusic');
    updateMediaSessionMetadata(x);
    document.getElementById('big-title').textContent = tc;
    document.getElementById('big-artist').textContent = x.type === 'tg_video' ? videoLabel : (x.artist || '');
    updateFullPlayerArtistLink(x);
    var fullPlayerEl = document.getElementById('full-player');
    if (fullPlayerEl && fullPlayerEl.classList.contains('open')) resolveTelegramLargeCover(x);
    var mp = document.getElementById('mini-progress');
    if (mp) mp.style.width = '0%';
    var bufferLine = document.getElementById('big-buffer-line');
    var playedLine = document.getElementById('big-played-line');
    if (bufferLine) bufferLine.style.width = '0%';
    if (playedLine) playedLine.style.width = '0%';

    var tgVidBox = document.getElementById('tg-vid-box');
    var tgVid = document.getElementById('tg-video');
    if (x.type === 'tg_video' && tgVidBox && tgVid) {
        configureFullPlayerMedia('tg_video', true);
        tgVid.controls = false;
        audio.pause();
        if (ytBox) { ytBox.style.display = 'none'; ytFrame.src = ''; }
        tgVid.src = x.url;
        tgVid.addEventListener('loadedmetadata', function onFxVideoMetadata() {
    fitTelegramVideoStage();
    updatePlaybackTimeline(tgVid.currentTime || 0, tgVid.duration || 0);
}, { once: true });
tgVid.load();
        tgVid.load();
        if (resumeAt > 0) {
            tgVid.addEventListener('loadedmetadata', function restoreVideoPosition() {
                try { tgVid.currentTime = Math.min(resumeAt, Math.max(0, tgVid.duration - 1)); } catch (e) {}
                tgVid.play().catch(function() { setPlaybackState('error', playbackSession); });
            }, { once: true });
        } else {
            tgVid.play().catch(function() { setPlaybackState('error', playbackSession); });
        }
        deferCurrentMediaViewRefresh(playbackSession);
        document.getElementById('mini-player').classList.add('visible');
        document.getElementById('mini-title').textContent = x.title || (fxLanguage === 'en' ? 'Video' : 'Видео');
        document.getElementById('mini-artist').textContent = fxLanguage === 'en' ? 'Telegram video' : 'Видео ТГ';
        syncBtns('⏳');
        persistDualQueues();
        renderQueueList();
        return;
    } else if (tgVidBox && tgVid) {
        tgVid.pause();
        tgVid.removeAttribute('src');
        tgVid.load();
        tgVidBox.style.display = 'none';
    }

    if (x.type === 'yt') {
    audio.pause();
    audio.src = '';
    configureFullPlayerMedia('yt', true);
        var ids = String(x.ytId || '').split('_');
        ytFrame.onload = function() {
            if (window.VK && VK.VideoPlayer) {
                vkPlayerObj = VK.VideoPlayer(ytFrame);
                var applyFxVolumeToVk = function() {
    var savedMasterVolume = localStorage.getItem('fx_vol');
    var masterVolume = savedMasterVolume !== null ? Number(savedMasterVolume) : Math.round(audio.volume * 100);
    setVolume(Number.isFinite(masterVolume) ? masterVolume : 100);
};
applyFxVolumeToVk();
    vkPlayerObj.on('started', function() {
    applyFxVolumeToVk();
    setPlaybackState('playing', playbackSession);
});
                vkPlayerObj.on('timeupdate', function(state) {
    if (fxPlaybackSession !== playbackSession || window._fxPlaybackQueueSlot !== activeQueueSlot || window._fxPlaybackKind !== 'yt') return;

    var current = state && Number(state.time);
    var duration = state && Number(state.duration);
    try {
        if (!Number.isFinite(current) && typeof vkPlayerObj.getCurrentTime === 'function') current = Number(vkPlayerObj.getCurrentTime());
        if ((!Number.isFinite(duration) || duration <= 0) && typeof vkPlayerObj.getDuration === 'function') duration = Number(vkPlayerObj.getDuration());
    } catch (e) {}

    if (Number.isFinite(current)) {
        var q = getActiveQueue();
        q.position = Math.max(0, current);
        updatePlaybackTimeline(current, duration);
        if (!window._fxVideoQueueSaveAt || Date.now() - window._fxVideoQueueSaveAt > 15000) {
            window._fxVideoQueueSaveAt = Date.now();
            persistDualQueues();
        }
    }
});

vkPlayerObj.on('paused', function() {
    if (fxPlaybackSession === playbackSession && window._fxPlaybackQueueSlot === activeQueueSlot && window._fxPlaybackKind === 'yt') {
        setPlaybackState('paused', playbackSession);
        persistDualQueues();
    }
});
                setTimeout(applyFxVolumeToVk, 700);
                vkPlayerObj.on('ended', function() {
                    if (repeatMode === 2) playQueueTrack(idx, { resume: false }); else nextTrack();
                });
            }
        };
        ytFrame.src = vkPrefix + ids.shift() + '&id=' + ids.shift() + '&hd=2&autoplay=1&js_api=1';
        deferCurrentMediaViewRefresh(playbackSession);
        persistDualQueues();
        renderQueueList();
        return;
    }

    configureFullPlayerMedia('audio', false);
    if (ytBox) { ytBox.style.display = 'none'; ytFrame.src = ''; }
    syncBtns('⏳');
    audio.pause();
    audio.preload = 'auto';
    // Request CORS mode only for the Telegram Worker stream so the browser can
    // expose this media element's own Resource Timing / Server-Timing values.
    if (x.type === 'tg_audio') {
        audio.crossOrigin = 'anonymous';
    } else {
        audio.removeAttribute('crossorigin');
    }
    audio.src = x.url || '';
    audio.load();
    var startAudio = function() {
        if (resumeAt > 0 && isFinite(audio.duration)) {
            try { audio.currentTime = Math.min(resumeAt, Math.max(0, audio.duration - 1)); } catch (e) {}
        }
        var playPromise = audio.play();
        if (playPromise !== undefined) {
            playPromise.then(function() {
                // The actual 'playing' event, not the Promise alone, changes the UI to pause.
                if (fxPlaybackSession === playbackSession && audio.paused) setPlaybackState('loading', playbackSession);
            }).catch(function() {
                if (fxPlaybackSession === playbackSession) {
                    setPlaybackState(audio.error ? 'error' : 'paused', playbackSession);
                    persistDualQueues();
                }
            });
        }
    };
    if (resumeAt > 0 && audio.readyState < 1) {
        audio.addEventListener('loadedmetadata', startAudio, { once: true });
    } else {
        startAudio();
    }
    deferCurrentMediaViewRefresh(playbackSession);
    persistDualQueues();
    renderQueueList();
}

function syncBtns(ic) {
    var mini = document.getElementById('mini-play-btn');
    var big = document.getElementById('big-play-btn');
    var svg = ic === '❚❚'
        ? '<svg viewBox="0 0 24 24" fill="currentColor"><path d="M6 5h4v14H6zM14 5h4v14h-4z"/></svg>'
        : (ic === '⏳'
            ? '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="8" stroke-dasharray="31 20"/></svg>'
            : (ic === '!' ? '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 3 22 21H2zM12 9v5m0 3v.1"/></svg>'
                : '<svg viewBox="0 0 24 24" fill="currentColor"><path d="M7 4.8v14.4L19 12z"/></svg>'));
    if (mini) mini.innerHTML = svg;
    if (big) big.innerHTML = svg;
}


function showPlaybackStartupDiagnostic(session, startupMs, mediaElement) {
    var resource = null;
    var networkMs = null;
    var telegramMs = null;
    var mediaBodyMs = null;
    var mediaBytes = null;
    var mediaUrl = (mediaElement && (mediaElement.currentSrc || mediaElement.src))
        || session.mediaCurrentSrc || session.url || '';

    try {
        if (window.performance && mediaUrl) {
            var entries = window.performance.getEntriesByName(mediaUrl, 'resource');
            // Ignore the diagnostic fetch probe. We want the HTML media element's
            // own request, not the separate Range fetch.
            var mediaEntries = entries ? entries.filter(function(entry) {
                return entry && entry.initiatorType !== 'fetch' && entry.initiatorType !== 'xmlhttprequest';
            }) : [];
            resource = mediaEntries.length ? mediaEntries[mediaEntries.length - 1] : null;

            // currentSrc is absolute, while the original queue URL can be relative.
            // Fall back to normalized URL matching in the retained resource entries.
            if (!resource) {
                var expectedUrl = new URL(mediaUrl, document.baseURI).href;
                var allEntries = window.performance.getEntriesByType('resource');
                for (var i = allEntries.length - 1; i >= 0; i--) {
                    try {
                        var candidate = allEntries[i];
                        if (
                            candidate.initiatorType !== 'fetch' &&
                            candidate.initiatorType !== 'xmlhttprequest' &&
                            new URL(candidate.name, document.baseURI).href === expectedUrl
                        ) {
                            resource = candidate;
                            break;
                        }
                    } catch (e) {}
                }
            }
        }
        if (resource && resource.responseStart > resource.startTime) {
            networkMs = Math.max(0, Math.round(resource.responseStart - resource.startTime));
        }
        if (resource && resource.responseEnd > resource.responseStart && resource.responseStart > 0) {
            mediaBodyMs = Math.max(0, Math.round(resource.responseEnd - resource.responseStart));
        }
        if (resource && Number.isFinite(Number(resource.encodedBodySize)) && resource.encodedBodySize > 0) {
            mediaBytes = Math.round(resource.encodedBodySize);
        }
        if (resource && Array.isArray(resource.serverTiming)) {
            var telegramTiming = resource.serverTiming.find(function(item) {
                return item && item.name === 'telegram';
            });
            if (telegramTiming && Number.isFinite(Number(telegramTiming.duration))) {
                telegramMs = Math.max(0, Math.round(Number(telegramTiming.duration)));
            }
        }
    } catch (e) {}

    var seconds = (Math.max(0, startupMs) / 1000).toFixed(1);
    var parts = [
        (fxLanguage === 'en' ? 'Start: ' : 'Запуск: ') + seconds + (fxLanguage === 'en' ? ' s' : ' с')
    ];
    if (Number.isFinite(session.loadStartElapsedMs)) {
        parts.push((fxLanguage === 'en' ? 'Request: +' : 'Запрос: +')
            + (session.loadStartElapsedMs / 1000).toFixed(1) + (fxLanguage === 'en' ? ' s' : ' с'));
    }
    if (Number.isFinite(session.metadataElapsedMs)) {
        parts.push((fxLanguage === 'en' ? 'Metadata: +' : 'Метаданные: +')
            + (session.metadataElapsedMs / 1000).toFixed(1) + (fxLanguage === 'en' ? ' s' : ' с'));
    }
    if (Number.isFinite(session.firstProgressElapsedMs)) {
        parts.push((fxLanguage === 'en' ? 'Progress: +' : 'Прогресс: +')
            + (session.firstProgressElapsedMs / 1000).toFixed(1) + (fxLanguage === 'en' ? ' s' : ' с'));
    } else {
        parts.push(fxLanguage === 'en' ? 'Progress: n/a' : 'Прогресс: нет');
    }
    if (Number.isFinite(session.loadedDataElapsedMs)) {
        parts.push((fxLanguage === 'en' ? 'First data: +' : 'Первый фрагмент: +')
            + (session.loadedDataElapsedMs / 1000).toFixed(1) + (fxLanguage === 'en' ? ' s' : ' с'));
    }
    if (Number.isFinite(session.firstWaitingElapsedMs)) {
        parts.push((fxLanguage === 'en' ? 'Waiting: +' : 'Ожидание: +')
            + (session.firstWaitingElapsedMs / 1000).toFixed(1) + (fxLanguage === 'en' ? ' s' : ' с'));
    }
    if (Number.isFinite(session.firstStalledElapsedMs)) {
        parts.push((fxLanguage === 'en' ? 'Stalled: +' : 'Застой: +')
            + (session.firstStalledElapsedMs / 1000).toFixed(1) + (fxLanguage === 'en' ? ' s' : ' с'));
    }
    if (Number.isFinite(session.progressEventCount)) {
        parts.push((fxLanguage === 'en' ? 'Progress events: ' : 'Событий прогресса: ')
            + session.progressEventCount);
    }
    if (session.gatewayProbe) {
        var probe = session.gatewayProbe;
        if (probe.error) {
            parts.push(fxLanguage === 'en' ? 'Probe: failed' : 'Проба: ошибка');
        } else {
            parts.push((fxLanguage === 'en' ? 'Probe TTFB: ' : 'Проба TTFB: ')
                + probe.ttfbMs + (fxLanguage === 'en' ? ' ms' : ' мс'));
            parts.push((fxLanguage === 'en' ? 'Worker: ' : 'Шлюз: ')
                + (probe.workerMs === null ? (fxLanguage === 'en' ? 'n/a' : 'нет данных') : probe.workerMs + (fxLanguage === 'en' ? ' ms' : ' мс')));
            if (probe.workerMs !== null) {
                parts.push((fxLanguage === 'en' ? 'Outside Worker: ' : 'Вне шлюза: ')
                    + Math.max(0, probe.ttfbMs - probe.workerMs) + (fxLanguage === 'en' ? ' ms' : ' мс'));
            }
            parts.push((fxLanguage === 'en' ? 'HTTP: ' : 'HTTP: ') + probe.status);
            if (probe.rangeRejected) {
                parts.push(fxLanguage === 'en' ? 'Range not honored' : 'Range не поддержан');
            } else if (Number.isFinite(probe.bodyMs)) {
                parts.push((fxLanguage === 'en' ? '256 KB body: ' : 'Тело 256 КБ: ')
                    + probe.bodyMs + (fxLanguage === 'en' ? ' ms' : ' мс')
                    + (Number.isFinite(probe.bytes) ? ' (' + Math.round(probe.bytes / 1024) + ' КБ)' : ''));
            }
        }
    }
    parts.push((fxLanguage === 'en' ? 'Media network: ' : 'Сеть аудио: ')
        + (networkMs === null ? (fxLanguage === 'en' ? 'n/a' : 'нет данных') : networkMs + (fxLanguage === 'en' ? ' ms' : ' мс')));
    parts.push((fxLanguage === 'en' ? 'Media Telegram: ' : 'Telegram аудио: ')
        + (telegramMs === null ? (fxLanguage === 'en' ? 'n/a' : 'нет данных') : telegramMs + (fxLanguage === 'en' ? ' ms' : ' мс')));
    parts.push((fxLanguage === 'en' ? 'Media body: ' : 'Тело аудио: ')
        + (mediaBodyMs === null ? (fxLanguage === 'en' ? 'pending' : 'не завершено') : mediaBodyMs + (fxLanguage === 'en' ? ' ms' : ' мс'))
        + (mediaBytes === null ? '' : ' · ' + Math.round(mediaBytes / 1024) + ' КБ'));

    var diagnostic = document.getElementById('fx-playback-startup-diagnostic');
    if (!diagnostic) {
        diagnostic = document.createElement('div');
        diagnostic.id = 'fx-playback-startup-diagnostic';
        diagnostic.setAttribute('role', 'status');
        diagnostic.setAttribute('aria-live', 'polite');
        diagnostic.style.cssText = [
            'position:fixed',
            'left:50%',
            'top:calc(12px + var(--fx-content-safe-top, 0px))',
            'transform:translateX(-50%)',
            'z-index:700',
            'max-width:calc(100vw - 24px)',
            'padding:9px 13px',
            'border:1px solid rgba(255,255,255,.16)',
            'border-radius:12px',
            'background:rgba(18,20,26,.96)',
            'color:#fff',
            'font:600 12px/1.35 system-ui,sans-serif',
            'text-align:center',
            'box-shadow:0 6px 24px rgba(0,0,0,.32)',
            'pointer-events:none',
            'opacity:0',
            'transition:opacity .18s ease'
        ].join(';');
        document.body.appendChild(diagnostic);
    }

    diagnostic.textContent = parts.join(' · ');
    diagnostic.style.opacity = '1';
    if (window.fxPlaybackDiagnosticTimer) window.clearTimeout(window.fxPlaybackDiagnosticTimer);
    window.fxPlaybackDiagnosticTimer = window.setTimeout(function() {
        diagnostic.style.opacity = '0';
    }, 10000);
}

function setPlaybackState(state, session, mediaElement) {
    var activeSession = session || fxPlaybackSession;
    if (!activeSession || activeSession !== fxPlaybackSession || activeSession.slot !== activeQueueSlot) return;
    if (mediaElement) {
        try {
            activeSession.mediaCurrentSrc = mediaElement.currentSrc || mediaElement.src || activeSession.url || '';
            activeSession.diagnosticMediaElement = mediaElement;
        } catch (e) {}
    }
    var q = queueSlots[activeSession.slot];
    if (!q) return;

    q.playbackState = state;
    q.isPlaying = (state === 'playing' || state === 'buffering');
    syncHomeMixPlaybackState(q, state);
    updateMediaSessionPlaybackState(state);
    var icons = {
        loading: '⏳',
        buffering: '⏳',
        playing: '❚❚',
        paused: '▶',
        error: '!',
        idle: '▶'
    };
    syncBtns(icons[state] || '▶');
    updateQueueTabsDisplay();

    if (state === 'playing') {
        if (!activeSession.firstPlayingAt) {
            activeSession.firstPlayingAt = Date.now();
            var startupMs = activeSession.firstPlayingAt - activeSession.startedAt;
            console.info('[FX playback] first playing', {
                slot: activeSession.slot + 1,
                mediaId: activeSession.trackId || null,
                startupMs: startupMs,
                type: activeSession.type
            });
            showPlaybackStartupDiagnostic(activeSession, startupMs, mediaElement);
            try {
                var entries = window.performance && window.performance.getEntriesByName(activeSession.url, 'resource');
                var resource = entries && entries.length ? entries[entries.length - 1] : null;
                if (resource) {
                    console.info('[FX playback] network timing', {
                        ttfbMs: Math.max(0, Math.round(resource.responseStart - resource.startTime)),
                        bodyMs: resource.responseEnd > 0
                            ? Math.max(0, Math.round(resource.responseEnd - resource.responseStart))
                            : null,
                        bytes: resource.encodedBodySize || null,
                        serverTiming: (resource.serverTiming || []).map(function(item) {
                            return { name: item.name, durationMs: Math.round(item.duration) };
                        })
                    });
                }
            } catch (e) {}
        } else if (activeSession.bufferingStartedAt) {
            console.info('[FX playback] buffering ended', {
                slot: activeSession.slot + 1,
                mediaId: activeSession.trackId || null,
                bufferingMs: Date.now() - activeSession.bufferingStartedAt
            });
            activeSession.bufferingStartedAt = 0;
        }
        scheduleNextTrackPreflight(activeSession);
    } else if (state === 'buffering') {
        activeSession.waitingCount = (activeSession.waitingCount || 0) + 1;
        activeSession.bufferingStartedAt = Date.now();
        console.warn('[FX playback] buffering', {
            slot: activeSession.slot + 1,
            mediaId: activeSession.trackId || null,
            count: activeSession.waitingCount
        });
    } else if (state === 'error') {
        console.error('[FX playback] media error', {
            slot: activeSession.slot + 1,
            mediaId: activeSession.trackId || null
        });
    }
}

function beginPlaybackSession(track) {
    try {
        if (window.performance && typeof window.performance.setResourceTimingBufferSize === 'function') {
            window.performance.setResourceTimingBufferSize(2000);
        }
    } catch (e) {}
    if (fxNextPreflightTimer) {
        clearTimeout(fxNextPreflightTimer);
        fxNextPreflightTimer = null;
    }
    if (fxNextPreflightController) {
        try { fxNextPreflightController.abort(); } catch (e) {}
        fxNextPreflightController = null;
    }
    fxPlaybackSessionId++;
    fxPlaybackSession = {
        id: fxPlaybackSessionId,
        slot: activeQueueSlot,
        type: track && track.type ? track.type : 'audio',
        url: track && track.url ? track.url : '',
        trackId: track && track.id !== undefined ? track.id : null,
        trackKey: trackIdentity(track),
        startedAt: Date.now(),
        firstPlayingAt: 0,
        bufferingStartedAt: 0,
        waitingCount: 0,
        progressEventCount: 0
    };
    window._fxPlaybackSession = fxPlaybackSession;
    setPlaybackState('loading', fxPlaybackSession);
    return fxPlaybackSession;
}

// A metadata-only HEAD check for the single next Telegram item. It does not
// download audio bytes and is skipped on data-saver / very slow connections.
function scheduleNextTrackPreflight(session) {
    if (!session || session !== fxPlaybackSession || session.slot !== activeQueueSlot) return;
    var connection = navigator.connection || navigator.mozConnection || navigator.webkitConnection;
    if (connection && (connection.saveData || connection.effectiveType === '2g' || connection.effectiveType === 'slow-2g')) return;

    if (fxNextPreflightTimer) clearTimeout(fxNextPreflightTimer);
    fxNextPreflightTimer = setTimeout(function() {
        fxNextPreflightTimer = null;
        if (session !== fxPlaybackSession || session.slot !== activeQueueSlot) return;
        var q = queueSlots[session.slot];
        var next = q && q.tracks[q.index + 1];
        if (!next || (next.type !== 'tg_audio' && next.type !== 'tg_video') || !next.url) return;

        var key = String(session.slot) + '|' + trackIdentity(next);
        if (fxPreflightedTracks[key]) return;
        fxPreflightedTracks[key] = true;

        if (typeof AbortController === 'undefined') return;
        var controller = new AbortController();
        fxNextPreflightController = controller;
        var started = Date.now();
        var timeoutId = setTimeout(function() { controller.abort(); }, 8000);

        fetch(next.url, {
            method: 'HEAD',
            cache: 'no-store',
            credentials: 'omit',
            signal: controller.signal
        }).then(function(response) {
            console.info('[FX playback] next-track preflight', {
                slot: session.slot + 1,
                status: response.status,
                elapsedMs: Date.now() - started,
                mediaId: next.id || null
            });
        }).catch(function(error) {
            if (error && error.name !== 'AbortError') {
                console.warn('[FX playback] next-track preflight failed', {
                    slot: session.slot + 1,
                    elapsedMs: Date.now() - started,
                    mediaId: next.id || null,
                    error: error.name || 'NetworkError'
                });
            }
        }).then(function() {
            clearTimeout(timeoutId);
            if (fxNextPreflightController === controller) fxNextPreflightController = null;
        });
    }, 1400);
}

function mediaEventMatchesSession(mediaElement, expectedType) {
    var session = fxPlaybackSession;
    if (!session || session.slot !== activeQueueSlot) return false;
    if (expectedType && session.type !== expectedType) return false;
    if (session.url) {
        var current = mediaElement.currentSrc || mediaElement.src || '';
        try { current = new URL(current, document.baseURI).href; } catch (e) {}
        var expected = session.url;
        try { expected = new URL(expected, document.baseURI).href; } catch (e) {}
        if (current && current !== expected) return false;
    }
    return true;
}

function recordMediaStartupMilestone(mediaElement, expectedType, name) {
    if (!mediaEventMatchesSession(mediaElement, expectedType)) return;
    var session = fxPlaybackSession;
    if (!session) return;
    var key = name + 'ElapsedMs';
    if (!Number.isFinite(session[key])) session[key] = Date.now() - session.startedAt;
    if (name === 'firstProgress') session.progressEventCount = (session.progressEventCount || 0) + 1;
}

function bindMediaPlaybackEvents(mediaElement, expectedType) {
    if (!mediaElement || mediaElement.dataset.fxQueueEventsBound === '1') return;
    mediaElement.dataset.fxQueueEventsBound = '1';
    mediaElement.addEventListener('loadstart', function() {
        if (mediaEventMatchesSession(mediaElement, expectedType)) {
            var session = fxPlaybackSession;
            if (session && !Number.isFinite(session.loadStartElapsedMs)) {
                session.loadStartElapsedMs = Date.now() - session.startedAt;
            }
            setPlaybackState('loading', session, mediaElement);
        }
    });
    mediaElement.addEventListener('playing', function() {
        if (mediaEventMatchesSession(mediaElement, expectedType)) setPlaybackState('playing', fxPlaybackSession, mediaElement);
    });
    mediaElement.addEventListener('waiting', function() {
        recordMediaStartupMilestone(mediaElement, expectedType, 'firstWaiting');
        if (!mediaElement.paused && mediaEventMatchesSession(mediaElement, expectedType)) setPlaybackState('buffering', fxPlaybackSession, mediaElement);
    });
    mediaElement.addEventListener('stalled', function() {
        recordMediaStartupMilestone(mediaElement, expectedType, 'firstStalled');
        if (!mediaElement.paused && mediaEventMatchesSession(mediaElement, expectedType)) setPlaybackState('buffering', fxPlaybackSession, mediaElement);
    });
    mediaElement.addEventListener('pause', function() {
        // Android may pause HTML media when headphones are unplugged or when
        // a system media control sends a pause command. Keep FX's queue state in sync.
        if (!mediaElement.ended && mediaEventMatchesSession(mediaElement, expectedType)) {
            var q = getActiveQueue();
            q.position = Math.max(0, Number(mediaElement.currentTime) || 0);
            setPlaybackState('paused', fxPlaybackSession);
            persistDualQueues();
        }
    });
    mediaElement.addEventListener('progress', function() {
        if (mediaEventMatchesSession(mediaElement, expectedType)) {
            recordMediaStartupMilestone(mediaElement, expectedType, 'firstProgress');
            updateBufferedTimeline(mediaElement, Number(mediaElement.currentTime) || 0, Number(mediaElement.duration) || 0);
        }
    });
    mediaElement.addEventListener('loadedmetadata', function() {
        if (mediaEventMatchesSession(mediaElement, expectedType)) {
            var session = fxPlaybackSession;
            if (session && !Number.isFinite(session.metadataElapsedMs)) {
                session.metadataElapsedMs = Date.now() - session.startedAt;
            }
            updateBufferedTimeline(mediaElement, Number(mediaElement.currentTime) || 0, Number(mediaElement.duration) || 0);
        }
    });
    mediaElement.addEventListener('loadeddata', function() {
        recordMediaStartupMilestone(mediaElement, expectedType, 'loadedData');
    });
    mediaElement.addEventListener('canplay', function() {
        if (mediaEventMatchesSession(mediaElement, expectedType)) {
            var session = fxPlaybackSession;
            if (session && !Number.isFinite(session.canPlayElapsedMs)) {
                session.canPlayElapsedMs = Date.now() - session.startedAt;
            }
        }
    });
    mediaElement.addEventListener('error', function() {
        if (mediaEventMatchesSession(mediaElement, expectedType)) setPlaybackState('error', fxPlaybackSession);
    });
}

bindMediaPlaybackEvents(audio, null);
bindMediaPlaybackEvents(document.getElementById('tg-video'), 'tg_video');

function updateMediaSessionMetadata(track) {
    if (!('mediaSession' in navigator)) return;
    try {
        if (!track || !fxShowTrackInfo) {
            navigator.mediaSession.metadata = null;
            return;
        }
        var artworkUrl = track.cover_large || track.cover || track.cover_small || '';
        var artwork = [];
        if (artworkUrl && /^(https?:|data:)/i.test(artworkUrl)) {
            artwork.push({ src: artworkUrl, sizes: '512x512' });
        }
        var source = getActiveQueue() && getActiveQueue().source || 'FX Music';
        if (typeof window.MediaMetadata === 'function') {
            navigator.mediaSession.metadata = new MediaMetadata({
                title: cleanName(track.title || 'FX Music'),
                artist: track.artist || 'Unknown artist',
                album: source,
                artwork: artwork
            });
        }
    } catch (e) {
        console.warn('[FX media session] metadata update failed', e);
    }
}

function updateMediaSessionPlaybackState(state) {
    if (!('mediaSession' in navigator)) return;
    try {
        if (state === 'playing' || state === 'buffering') navigator.mediaSession.playbackState = 'playing';
        else if (state === 'paused' || state === 'loading' || state === 'error' || state === 'idle') {
            navigator.mediaSession.playbackState = state === 'idle' ? 'none' : 'paused';
        }
    } catch (e) {}
}

function updateMediaSessionPosition(current, duration) {
    if (!('mediaSession' in navigator) || typeof navigator.mediaSession.setPositionState !== 'function') return;
    if (!Number.isFinite(current) || !Number.isFinite(duration) || duration <= 0) return;
    try {
        navigator.mediaSession.setPositionState({
            duration: duration,
            playbackRate: 1,
            position: Math.max(0, Math.min(current, duration))
        });
    } catch (e) {}
}

function seekMediaSessionTo(time) {
    var value = Math.max(0, Number(time) || 0);
    var kind = window._fxPlaybackKind || 'audio';
    var video = document.getElementById('tg-video');
    if (kind === 'tg_video' && video && video.src) {
        try { video.currentTime = Math.min(value, Number(video.duration) || value); } catch (e) {}
    } else if (kind === 'yt' && vkPlayerObj && typeof vkPlayerObj.seek === 'function') {
        try { vkPlayerObj.seek(value); } catch (e) {}
    } else if (audio) {
        try { audio.currentTime = Math.min(value, Number(audio.duration) || value); } catch (e) {}
    }
}

function initializeMediaSessionControls() {
    if (!('mediaSession' in navigator) || typeof navigator.mediaSession.setActionHandler !== 'function') return;
    var session = navigator.mediaSession;
    function handler(action, callback) {
        try { session.setActionHandler(action, callback); } catch (e) {}
    }
    handler('play', function() { togglePlay(true); });
    handler('pause', function() {
        pauseCurrentMediaAndRememberPosition();
        setPlaybackState('paused', fxPlaybackSession);
        syncBtns('▶');
    });
    handler('previoustrack', function() { prevTrack(); });
    handler('nexttrack', function() { nextTrack(); });
    handler('seekto', function(details) {
        if (details && Number.isFinite(Number(details.seekTime))) seekMediaSessionTo(details.seekTime);
    });
    handler('seekbackward', function(details) {
        var offset = details && Number(details.seekOffset) || 10;
        var current = window._fxPlaybackKind === 'tg_video'
            ? Number(document.getElementById('tg-video').currentTime) || 0
            : Number(audio.currentTime) || 0;
        seekMediaSessionTo(Math.max(0, current - offset));
    });
    handler('seekforward', function(details) {
        var offset = details && Number(details.seekOffset) || 10;
        var video = document.getElementById('tg-video');
        var current = window._fxPlaybackKind === 'tg_video'
            ? Number(video.currentTime) || 0 : Number(audio.currentTime) || 0;
        seekMediaSessionTo(current + offset);
    });
    handler('stop', function() {
        pauseCurrentMediaAndRememberPosition();
        seekMediaSessionTo(0);
        var q = getActiveQueue();
        q.position = 0;
        setPlaybackState('paused', fxPlaybackSession);
        syncBtns('▶');
        persistDualQueues();
    });
    handler('enterpictureinpicture', function() {
        var video = document.getElementById('tg-video');
        if (video && document.pictureInPictureEnabled &&
            typeof video.requestPictureInPicture === 'function' &&
            !document.pictureInPictureElement) {
            video.requestPictureInPicture().catch(function() {});
        }
    });
}

function enterVideoPictureInPicture() {
    var video = document.getElementById('tg-video');
    if (!video || !document.pictureInPictureEnabled ||
        typeof video.requestPictureInPicture !== 'function') {
        alert(fxLanguage === 'en'
            ? 'Picture-in-picture is not supported in this Telegram WebView.'
            : 'Картинка в картинке не поддерживается в этом окне Telegram.');
        return;
    }
    video.requestPictureInPicture().catch(function() {
        alert(fxLanguage === 'en'
            ? 'Android did not allow picture-in-picture. Start the video and try again.'
            : 'Android не разрешил режим «картинка в картинке». Запустите видео и попробуйте ещё раз.');
    });
}

function togglePlay(fromMediaSession) {
    if (!fromMediaSession) fxHaptic('light');
    var q = getActiveQueue();
    var video = document.getElementById('tg-video');
    if (ytBox && ytBox.style.display === 'block') {
        try {
            if (vkPlayerObj && typeof vkPlayerObj.pause === 'function' && q.isPlaying) vkPlayerObj.pause();
            else if (vkPlayerObj && typeof vkPlayerObj.play === 'function') vkPlayerObj.play();
        } catch (e) {}
        q.isPlaying = !q.isPlaying;
        setPlaybackState(q.isPlaying ? 'playing' : 'paused', fxPlaybackSession);
        persistDualQueues();
        return;
    }
    if (video && document.getElementById('tg-vid-box') && document.getElementById('tg-vid-box').style.display === 'block' && video.src) {
        if (video.paused) {
            setPlaybackState('loading', fxPlaybackSession);
            video.play().catch(function() { setPlaybackState('error', fxPlaybackSession); });
        } else {
            q.position = video.currentTime || 0;
            video.pause();
            setPlaybackState('paused', fxPlaybackSession);
        }
        persistDualQueues();
        return;
    }
    if (!audio.src && currentList.length) {
        playQueueTrack(idx, { resume: true });
        return;
    }
    if (audio.paused) {
        setPlaybackState('loading', fxPlaybackSession);
        audio.play().then(function() {}).catch(function() {
            setPlaybackState(audio.error ? 'error' : 'paused', fxPlaybackSession);
        });
    } else {
        q.position = audio.currentTime || 0;
        audio.pause();
        setPlaybackState('paused', fxPlaybackSession);
        persistDualQueues();
    }
}

function nextTrack() {
    syncActiveQueueAliases();
    if (!currentList.length) return;
    if (idx + 1 < currentList.length) playQueueTrack(idx + 1, { resume: false });
    else if (repeatMode === 1) playQueueTrack(0, { resume: false });
    else {
        var q = getActiveQueue();
        q.position = 0;
        q.isPlaying = false;
        q.playbackState = 'paused';
        updateMediaSessionPlaybackState('paused');
        audio.pause();
        var video = document.getElementById('tg-video');
        if (video) video.pause();
        syncBtns('▶');
        updateQueueTabsDisplay();
        persistDualQueues();
        renderQueueList();
    }
}

function prevTrack() {
    syncActiveQueueAliases();
    if (!currentList.length) return;

    var video = document.getElementById('tg-video');
    var kind = window._fxPlaybackKind || 'audio';
    var pos = 0;

    if (kind === 'tg_video' && video && video.src) {
        pos = Number(video.currentTime) || 0;
    } else if (kind === 'yt' && vkPlayerObj && typeof vkPlayerObj.getCurrentTime === 'function') {
        try { pos = Number(vkPlayerObj.getCurrentTime()) || 0; } catch (e) {}
    } else {
        pos = Number(audio.currentTime) || 0;
    }

    if (pos > 3) {
        if (kind === 'tg_video' && video) {
            try { video.currentTime = 0; } catch (e) {}
        } else if (kind === 'yt' && vkPlayerObj && typeof vkPlayerObj.seek === 'function') {
            try { vkPlayerObj.seek(0); } catch (e) {}
        } else if (audio) {
            try { audio.currentTime = 0; } catch (e) {}
        }
        return;
    }

    playQueueTrack(Math.max(0, idx - 1), { resume: false });
}

function shuffleMediaAndPlay() {
    var shuffled = (Array.isArray(browseList) ? browseList : []).filter(function(track) {
        return track && track.type !== 'note';
    });
    if (!shuffled.length) {
        alert('В этом списке нет композиций для воспроизведения.');
        return false;
    }

    // Shuffle a copy so the visible media library keeps its original order.
    for (var i = shuffled.length - 1; i > 0; i--) {
        var j = Math.floor(Math.random() * (i + 1));
        var tmp = shuffled[i];
        shuffled[i] = shuffled[j];
        shuffled[j] = tmp;
    }

    var sourceName = currentPl === 'all' ? 'Все треки' : (currentPl === 'recent' ? 'Недавние треки' : 'Медиатека');
    return startQueueFromList(shuffled, 0, activeQueueSlot, sourceName, {
        keepAll: true,
        shuffleOn: true
    });
}

function shuffleQueue() {
    syncActiveQueueAliases();
    var q = getActiveQueue();
    if (currentList.length <= 1) return;
    var upcoming = currentList.slice(idx + 1);
    for (var i = upcoming.length - 1; i > 0; i--) {
        var j = Math.floor(Math.random() * (i + 1));
        var tmp = upcoming[i]; upcoming[i] = upcoming[j]; upcoming[j] = tmp;
    }
    q.tracks = currentList.slice(0, idx + 1).concat(upcoming);
    q.shuffleOn = true;
    q.insertCursor = idx + 1;
    syncActiveQueueAliases();
    persistDualQueues();
    renderQueueList();
}

function toggleShuffle() {
    var q = getActiveQueue();
    q.shuffleOn = !q.shuffleOn;
    var button = document.getElementById('btn-shuffle');
    if (q.shuffleOn) shuffleQueue();
    else renderQueueList();
    if (button) button.classList.toggle('active', q.shuffleOn);
    persistDualQueues();
}

function toggleRepeat() {
    repeatMode = (repeatMode + 1) % 3;
    var q = getActiveQueue();
    q.repeatMode = repeatMode;
    var b = document.getElementById('btn-repeat');
    if (b) {
        b.innerHTML = repeatMode === 2
            ? '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="m17 2 4 4-4 4M3 11V9a3 3 0 0 1 3-3h15M7 22l-4-4 4-4M21 13v2a3 3 0 0 1-3 3H3"/><path d="M12 9v6m-2-2 2 2 2-2"/></svg>'
            : '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="m17 2 4 4-4 4M3 11V9a3 3 0 0 1 3-3h15M7 22l-4-4 4-4M21 13v2a3 3 0 0 1-3 3H3"/></svg>';
        b.classList.toggle('active', repeatMode > 0);
    }
    persistDualQueues();
}

audio.addEventListener('ended', function() {
    if (window._fxPlaybackQueueSlot !== activeQueueSlot) return;
    if (repeatMode === 2) {
        audio.currentTime = 0;
        audio.play().catch(function() {});
    } else nextTrack();
});
var dualQueueVideo = document.getElementById('tg-video');
if (dualQueueVideo) {
    dualQueueVideo.addEventListener('loadedmetadata', function() {
        if (window._fxPlaybackKind === 'tg_video') {
            fitTelegramVideoStage();
            updatePlaybackTimeline(dualQueueVideo.currentTime || 0, dualQueueVideo.duration || 0);
        }
    });
    dualQueueVideo.addEventListener('durationchange', function() {
        if (window._fxPlaybackKind === 'tg_video') {
            updatePlaybackTimeline(dualQueueVideo.currentTime || 0, dualQueueVideo.duration || 0);
        }
    });
    dualQueueVideo.addEventListener('timeupdate', function() {
        var slotIndex = (typeof window._fxPlaybackQueueSlot === 'number') ? window._fxPlaybackQueueSlot : activeQueueSlot;
        var q = queueSlots[slotIndex];
        if (!q || window._fxPlaybackKind !== 'tg_video') return;

        q.position = Math.max(0, Number(dualQueueVideo.currentTime) || 0);
        if (slotIndex === activeQueueSlot) {
            updatePlaybackTimeline(dualQueueVideo.currentTime, dualQueueVideo.duration);
        }
        if (!window._fxVideoQueueSaveAt || Date.now() - window._fxVideoQueueSaveAt > 15000) {
            window._fxVideoQueueSaveAt = Date.now();
            persistDualQueues();
        }
    });
}    

audio.addEventListener('timeupdate', function() {
    if (window._fxPlaybackQueueSlot !== activeQueueSlot || window._fxPlaybackKind === 'tg_video' || window._fxPlaybackKind === 'yt') return;
    if (!Number.isFinite(audio.duration) || audio.duration <= 0) return;

    var activeQueue = getActiveQueue();
    activeQueue.position = Math.max(0, Number(audio.currentTime) || 0);
    updatePlaybackTimeline(audio.currentTime, audio.duration);

    if (!window._fxQueueSaveAt || Date.now() - window._fxQueueSaveAt > 15000) {
        window._fxQueueSaveAt = Date.now();
        persistDualQueues();
    }
});

// --- ОБЪЕДИНЁННЫЙ ПОИСК: ITUNES + DEEZER + MUSICBRAINZ ---
var searchTimer = null;
var apiBase = atob('aHR0cHM6Ly9pdHVuZXMuYXBwbGUuY29tL3NlYXJjaD90ZXJtPQ==');

function renderSearchItems(items, box) {
    box.innerHTML = '';
    if (!items.length) { box.style.display = 'none'; return; }
    box.style.display = 'block';
    items.forEach(function(it) {
        var row = document.createElement('div');
        row.style.cssText = 'display:flex; align-items:center; gap:8px; padding:8px; border-bottom:1px solid var(--border); cursor:pointer;';
        if (it.thumb || it.cover) {
            var im = document.createElement('img');
            im.src = it.thumb || it.cover;
            im.style.cssText = 'width:36px; height:36px; border-radius:6px; object-fit:cover;';
            im.onerror = function() { this.style.display = 'none'; };
            row.appendChild(im);
        }
        var inf = document.createElement('div');
        inf.style.cssText = 'min-width:0; flex:1;';
        var meta = [it.source, it.artist, it.year, it.genre].filter(Boolean).join(' • ');
        inf.innerHTML = '<div style="font-size:13px; font-weight:bold; white-space:nowrap; overflow:hidden; text-overflow:ellipsis;">' + it.title + '</div><div style="font-size:11px; color:var(--text-sub); white-space:nowrap; overflow:hidden; text-overflow:ellipsis;">' + meta + '</div>';
        row.appendChild(inf);
        row.onclick = function() {
            document.getElementById('note-name').value = it.fullName;
            document.getElementById('note-tag').value = it.genre || it.artist || '';
            setNoteCoverUrl(it.cover || '');
            if (it.collectionType) document.getElementById('note-kind').value = it.collectionType;
            window.lastFoundLink = it.link || '';
            fillNoteLink(localStorage.getItem('fx_link_svc') || 'vk');
            box.style.display = 'none';
        };
        box.appendChild(row);
    });
}

function searchCatalog(q) {
    clearTimeout(searchTimer);
    var box = document.getElementById('api-results');
    if (q.trim().length < 2) { box.style.display = 'none'; return; }

    searchTimer = setTimeout(function() {
        var all = [], seen = {};
        function addUnique(obj) {
            var k = (obj.fullName || obj.title).toLowerCase();
            if (seen[k]) return null;
            seen[k] = true;
            all.push(obj);
            renderSearchItems(all, box);
            return obj;
        }

        // 1. iTunes Search API
        fetch(apiBase + encodeURIComponent(q) + '&entity=album,musicArtist&limit=4&country=ru')
            .then(function(r) { return r.json(); })
            .then(function(data) {
                (data.results || []).forEach(function(item) {
                    var title = item.collectionName || item.artistName;
                    if (!title) return;
                    var artistResult = !item.collectionName;
                    var resultItem = addUnique({
                        source: 'iTunes',
                        title: title,
                        artist: item.artistName || '',
                        year: (item.releaseDate || '').slice(0, 4),
                        genre: item.primaryGenreName || '',
                        fullName: item.collectionName ? (item.artistName + ' - ' + item.collectionName) : item.artistName,
                        thumb: item.artworkUrl100 || '',
                        cover: item.artworkUrl100 ? item.artworkUrl100.replace('100x100bb', '600x600bb') : '',
                        collectionType: artistResult ? 'artist' : (String(item.collectionType || '').toLowerCase() === 'single' ? 'single' : 'album'),
                        link: item.collectionViewUrl || item.artistLinkUrl || ''
                    });
                    if (artistResult && resultItem && !resultItem.cover && item.artistId) {
                        fetch('https://itunes.apple.com/lookup?id=' + encodeURIComponent(item.artistId) + '&entity=album&limit=8&country=ru')
                            .then(function(r) { return r.json(); })
                            .then(function(lookup) {
                                var album = (lookup.results || []).find(function(entry) {
                                    return entry.wrapperType === 'collection' && entry.artworkUrl100;
                                });
                                if (!album) return;
                                resultItem.cover = album.artworkUrl100.replace('100x100bb', '600x600bb');
                                resultItem.thumb = album.artworkUrl100;
                                renderSearchItems(all, box);
                            }).catch(function() {});
                    }
                });
            }).catch(function() {});

        // 2. Deezer album search through the AllOrigins CORS proxy.
        var dzUrl = 'https://api.deezer.com/search/album?q=' + encodeURIComponent(q) + '&limit=4';
        fetch('https://api.allorigins.win/raw?url=' + encodeURIComponent(dzUrl))
            .then(function(r) { return r.json(); })
            .then(function(data) {
                (data.data || []).forEach(function(alb) {
                    if (!alb.title) return;
                    var art = (alb.artist && alb.artist.name) ? alb.artist.name : '';
                    addUnique({
                        source: '🎧 Deezer',
                        title: alb.title,
                        artist: art,
                        year: '',
                        genre: '',
                        fullName: art ? (art + ' - ' + alb.title) : alb.title,
                        thumb: alb.cover_medium || '',
                        cover: alb.cover_xl || alb.cover_big || alb.cover_medium || '',
                        collectionType: String(alb.record_type || '').toLowerCase() === 'single' ? 'single' : 'album',
                        link: alb.link || ''
                    });
                });
            }).catch(function() {});

        // 3. MusicBrainz release-group search + Cover Art Archive.
        fetch('https://musicbrainz.org/ws/2/release-group/?query=' + encodeURIComponent(q) + '&inc=artist-credits&fmt=json&limit=4')
            .then(function(r) { return r.json(); })
            .then(function(data) {
                (data['release-groups'] || []).forEach(function(rg) {
                    if (!rg.title) return;
                    var ac = rg['artist-credit'] || [];
                    var firstCredit = ac.length ? ac[0] : null;
                    var art = firstCredit
                        ? (firstCredit.name || (firstCredit.artist && firstCredit.artist.name) || '')
                        : '';
                    var tags = (rg.tags || []).slice(0, 2).map(function(t) { return t.name; }).join(', ');
                    var mbid = rg.id || '';
                    addUnique({
                        source: '🎼 MB',
                        title: rg.title,
                        artist: art,
                        year: (rg['first-release-date'] || '').slice(0, 4),
                        genre: tags,
                        fullName: art ? (art + ' - ' + rg.title) : rg.title,
                        thumb: mbid ? ('https://coverartarchive.org/release-group/' + mbid + '/front-250') : '',
                        cover: mbid ? ('https://coverartarchive.org/release-group/' + mbid + '/front-500') : '',
                        collectionType: String(rg['primary-type'] || '').toLowerCase() === 'single' ? 'single' : 'album',
                        link: mbid ? ('https://musicbrainz.org/release-group/' + mbid) : ''
                    });
                });
            }).catch(function() {});
    }, 450);
}

// --- ПРОФИЛЬ ПОЛЬЗОВАТЕЛЯ ---
var fxBuildRevisionState = { loading: false, loaded: false };

function refreshFxBuildRevision() {
    var target = document.getElementById('fx-build-revision');
    if (!target || fxBuildRevisionState.loading || fxBuildRevisionState.loaded) return;
    fxBuildRevisionState.loading = true;
    target.textContent = fxLanguage === 'en' ? 'checking…' : 'проверяем…';

    fetch('https://api.github.com/repos/FXEGOR/TG-music-player-test/commits/main', {
        method: 'GET',
        headers: { 'Accept': 'application/vnd.github+json' },
        cache: 'no-store'
    }).then(function(response) {
        if (!response.ok) throw new Error('GITHUB_API_' + response.status);
        return response.json();
    }).then(function(commit) {
        var sha = commit && String(commit.sha || '') || '';
        if (!/^[a-f0-9]{40}$/i.test(sha)) throw new Error('REVISION_NOT_FOUND');
        target.textContent = sha.slice(0, 7);
        target.title = sha;
        fxBuildRevisionState.loaded = true;
    }).catch(function() {
        var match = String(window.location.search || '').match(/[?&]fxv=([a-f0-9]{7,40})/i);
        target.textContent = match ? match[1].slice(0, 7) : (fxLanguage === 'en' ? 'unavailable' : 'недоступно');
    }).finally(function() {
        fxBuildRevisionState.loading = false;
    });
}

function renderProfile() {
    refreshFxBuildRevision();
    var ownView = document.getElementById('account-profile-view');
    var settingsView = document.getElementById('account-settings-view');
    var friendsView = document.getElementById('account-friends-view');
    var publicView = document.getElementById('account-public-view');
    var browserGate = document.getElementById('account-browser-gate');
    var showingSettings = !!(settingsView && settingsView.style.display === 'block');
    var showingFriendsView = !!(friendsView && friendsView.style.display === 'block');
    var showingPublicProfile = !!(publicView && publicView.style.display === 'block');
    var hasTelegramAuth = fxHasAccountAuth();
    if (!hasTelegramAuth && !showingPublicProfile) {
        if (ownView) ownView.style.display = 'none';
        if (settingsView) settingsView.style.display = 'none';
        if (friendsView) friendsView.style.display = 'none';
        if (browserGate) browserGate.style.display = 'block';
        return;
    }
    if (browserGate) browserGate.style.display = 'none';
    if (ownView) ownView.style.display = (showingSettings || showingFriendsView || showingPublicProfile) ? 'none' : 'block';

    var nameEl = document.getElementById('prof-name');
    var avatarEl = document.getElementById('prof-avatar');
    var usernameEl = document.getElementById('account-username');

    var webApp = (window.Telegram && Telegram.WebApp) ? Telegram.WebApp : null;
    var user = (webApp && webApp.initDataUnsafe) ? webApp.initDataUnsafe.user : null;
    var accountProfile = fxAccountSocialState.profile;

    if (user) {
        var fullName = ((user.first_name || '') + (user.last_name ? ' ' + user.last_name : '')).trim();
        if (nameEl) nameEl.textContent = fullName || user.username || (fxLanguage === 'en' ? 'Telegram user' : 'Пользователь Telegram');
        if (usernameEl) usernameEl.textContent = user.username
            ? (fxLanguage === 'en' ? 'Telegram username: @' : 'Юзернейм Telegram: @') + user.username
            : (fxLanguage === 'en' ? 'Telegram username: not set' : 'Юзернейм Telegram: не указан');
        if (avatarEl) {
            fxSetSocialAvatar(
                avatarEl,
                user.photo_url || (fxAccountSocialState.profile && fxAccountSocialState.profile.avatar_url),
                fxAccountSocialState.profile && fxAccountSocialState.profile.fx_id
            );
        }
    } else if (accountProfile) {
        if (nameEl) nameEl.textContent = accountProfile.display_name || (fxLanguage === 'en' ? 'Telegram user' : 'Пользователь Telegram');
        if (usernameEl) usernameEl.textContent = accountProfile.telegram_username
            ? (fxLanguage === 'en' ? 'Telegram username: @' : 'Юзернейм Telegram: @') + accountProfile.telegram_username
            : (fxLanguage === 'en' ? 'Signed in with Telegram' : 'Вход через Telegram');
        if (avatarEl) fxSetSocialAvatar(avatarEl, accountProfile.avatar_url, accountProfile.fx_id);
    } else {
        if (nameEl) nameEl.textContent = fxLanguage === 'en' ? 'Telegram user' : 'Пользователь Telegram';
        if (usernameEl) usernameEl.textContent = fxLanguage === 'en'
            ? 'Telegram username: unavailable outside Telegram'
            : 'Юзернейм Telegram: недоступен вне Telegram';
        if (avatarEl) avatarEl.src = 'https://ui-avatars.com/api/?name=FX&background=252832&color=fff&rounded=true';
    }

    var collectionCards = savedTracks.filter(function(item) {
        return item && item.type === 'note' &&
            item.collectionType !== 'youtube_channel' &&
            item.collectionType !== 'youtube_video';
    });
    var statusKeys = ['plan', 'listen', 'fav', 'done', 'drop'];
    var statusCounts = { plan: 0, listen: 0, fav: 0, done: 0, drop: 0 };

    collectionCards.forEach(function(item) {
        var status = String(item.status || (item.done ? 'done' : 'plan')).toLowerCase();
        if (statusKeys.indexOf(status) === -1) status = 'plan';
        statusCounts[status] += 1;
    });

    var audioCount = tracks.filter(function(item) {
        return item && (item.type === 'audio' || item.type === 'tg_audio');
    }).length;

    var countAudio = document.getElementById('account-audio-count');
    var countCards = document.getElementById('account-card-count');
    var countPlaylists = document.getElementById('account-playlist-count');
    var statusTotal = document.getElementById('account-status-total');
    if (countAudio) countAudio.textContent = audioCount.toLocaleString(fxLanguage === 'en' ? 'en-US' : 'ru-RU');
    if (countCards) countCards.textContent = collectionCards.length.toLocaleString(fxLanguage === 'en' ? 'en-US' : 'ru-RU');
    if (countPlaylists) countPlaylists.textContent = (Array.isArray(userPlaylists) ? userPlaylists.length : 0)
        .toLocaleString(fxLanguage === 'en' ? 'en-US' : 'ru-RU');
    if (statusTotal) statusTotal.textContent = fxLanguage === 'en'
        ? collectionCards.length + ' cards'
        : collectionCards.length + ' карточек';

    var total = collectionCards.length;
    statusKeys.forEach(function(key) {
        var count = statusCounts[key];
        var percent = total ? (count / total * 100) : 0;
        var row = document.querySelector('[data-account-status="' + key + '"]');
        var countEl = document.getElementById('account-status-' + key + '-count');
        var percentEl = document.getElementById('account-status-' + key + '-percent');
        var segment = document.getElementById('account-status-bar-' + key);
        if (countEl) countEl.textContent = count.toLocaleString(fxLanguage === 'en' ? 'en-US' : 'ru-RU');
        if (percentEl) percentEl.textContent = percent.toFixed(1).replace('.', fxLanguage === 'en' ? '.' : ',') + '%';
        if (segment) {
            segment.style.width = percent.toFixed(3) + '%';
            segment.style.display = count ? 'block' : 'none';
            segment.setAttribute('aria-label', key + ': ' + count + ' (' + percent.toFixed(1) + '%)');
        }
        if (row) row.setAttribute('aria-label', key + ': ' + count + ', ' + percent.toFixed(1) + '%');
    });
    fxLoadAccountSocialProfile();
}

// --- СИНХРОНИЗАЦИЯ ЧЕРЕЗ PYTHONANYWHERE (ТЕСТОВЫЙ КОНТУР) ---
var SYNC_URL = window.FX_CONFIG ? window.FX_CONFIG.SYNC_URL : '';

// Mini App initData stays the primary auth inside Telegram. Browser sessions use
// a revocable opaque bearer token; Telegram Client Secret never reaches this file.
var FX_AUTH_SESSION_STORAGE_KEY = 'fx_telegram_session_v1';

function fxGetAuthSession() {
    try {
        var raw = window.localStorage.getItem(FX_AUTH_SESSION_STORAGE_KEY);
        if (!raw) return null;
        var session = JSON.parse(raw);
        if (!session || typeof session.token !== 'string' ||
            !session.token || !Number.isFinite(Number(session.expires_at)) ||
            Number(session.expires_at) <= Date.now()) {
            window.localStorage.removeItem(FX_AUTH_SESSION_STORAGE_KEY);
            return null;
        }
        return session;
    } catch (error) {
        return null;
    }
}

function fxHasAccountAuth() {
    var initData = (window.Telegram && Telegram.WebApp) ? Telegram.WebApp.initData : '';
    return !!initData || !!fxGetAuthSession();
}

function fxStartTelegramLogin() {
    if (!SYNC_URL) {
        fxShowAccountToast(fxLanguage === 'en' ? 'FX server is not configured.' : 'Сервер FX не настроен.', true);
        return;
    }
    window.location.assign(SYNC_URL.replace(/\/$/, '') + '/api/auth/telegram/start');
}

function fxUpdateAuthControls() {
    var logoutButton = document.getElementById('fx-account-logout');
    if (logoutButton) logoutButton.style.display = fxGetAuthSession() ? 'inline-flex' : 'none';
}

function telegramAuthHeaders(extraHeaders) {
    var headers = Object.assign({}, extraHeaders || {});
    var initData = (window.Telegram && Telegram.WebApp) ? Telegram.WebApp.initData : '';
    if (initData) {
        headers['X-Telegram-Init-Data'] = initData;
    } else {
        var session = fxGetAuthSession();
        if (session) headers.Authorization = 'Bearer ' + session.token;
    }
    return headers;
}

var fxAccountSocialState = {
    profile: null,
    loading: false,
    publicProfileId: '',
    publicPlaylistId: '',
    publicOwnerId: '',
    publicPlaylistData: null,
    returnToFriends: false
};

function fxAccountApi(path, options) {
    var opts = options || {};
    if (!SYNC_URL) return Promise.reject(new Error(fxLanguage === 'en' ? 'FX server is not configured.' : 'Сервер FX не настроен.'));
    var requestOptions = {
        method: opts.method || 'GET',
        headers: telegramAuthHeaders(opts.body !== undefined ? { 'Content-Type': 'application/json' } : {}),
        cache: 'no-store'
    };
    if (opts.body !== undefined) requestOptions.body = JSON.stringify(opts.body);
    return fetch(SYNC_URL.replace(/\/$/, '') + path, requestOptions).then(function(response) {
        return response.json().catch(function() { return {}; }).then(function(data) {
            if (!response.ok || !data || data.status !== 'ok') {
                throw new Error((data && data.message) || ('HTTP ' + response.status));
            }
            return data;
        });
    });
}

function fxConsumeTelegramLoginHandoff() {
    if (!SYNC_URL || !window.location) return;
    var params = new URLSearchParams(window.location.search || '');
    var handoffCode = params.get('fx_login_code');
    var loginError = params.get('fx_login_error');
    if (!handoffCode && !loginError) return;

    params.delete('fx_login_code');
    params.delete('fx_login_error');
    var cleanQuery = params.toString();
    var cleanUrl = window.location.pathname + (cleanQuery ? '?' + cleanQuery : '') + (window.location.hash || '');
    try {
        window.history.replaceState(window.history.state, '', cleanUrl);
    } catch (error) {
        console.warn('Could not remove Telegram login parameters from the address bar:', error);
    }

    if (loginError) {
        fxShowAccountToast(
            fxLanguage === 'en'
                ? 'Telegram sign-in could not be completed. Please try again.'
                : 'Не удалось завершить вход через Telegram. Попробуй ещё раз.',
            true
        );
        return;
    }

    fetch(SYNC_URL.replace(/\/$/, '') + '/api/auth/telegram/exchange', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ code: handoffCode }),
        cache: 'no-store'
    }).then(function(response) {
        return response.json().catch(function() { return {}; }).then(function(data) {
            if (!response.ok || !data || data.status !== 'ok' ||
                typeof data.access_token !== 'string' || !data.access_token) {
                throw new Error((data && data.message) || ('HTTP ' + response.status));
            }
            var expiresIn = Math.max(60, Math.min(Number(data.expires_in) || 0, 30 * 24 * 60 * 60));
            window.localStorage.setItem(FX_AUTH_SESSION_STORAGE_KEY, JSON.stringify({
                token: data.access_token,
                expires_at: Date.now() + expiresIn * 1000
            }));
            fxUpdateAuthControls();
            renderProfile();
            fxLoadAccountSocialProfile();
            fxShowAccountToast(fxLanguage === 'en' ? 'Signed in with Telegram.' : 'Вход через Telegram выполнен.');
        });
    }).catch(function(error) {
        fxShowAccountToast(
            String(error && error.message ? error.message :
                (fxLanguage === 'en' ? 'Telegram sign-in failed.' : 'Ошибка входа через Telegram.')),
            true
        );
    });
}

function fxLogoutTelegram() {
    var session = fxGetAuthSession();
    var logoutRequest = session && SYNC_URL
        ? fetch(SYNC_URL.replace(/\/$/, '') + '/api/auth/telegram/logout', {
            method: 'POST',
            headers: { Authorization: 'Bearer ' + session.token },
            cache: 'no-store'
        }).catch(function(error) {
            console.warn('Server-side logout could not be confirmed:', error);
        })
        : Promise.resolve();

    Promise.resolve(logoutRequest).finally(function() {
        try {
            window.localStorage.removeItem(FX_AUTH_SESSION_STORAGE_KEY);
        } catch (error) {}
        fxAccountSocialState.profile = null;
        fxAccountSocialState.loading = false;
        fxUpdateAuthControls();
        renderProfile();
        fxShowAccountToast(fxLanguage === 'en' ? 'Signed out.' : 'Выход выполнен.');
    });
}

fxConsumeTelegramLoginHandoff();
fxUpdateAuthControls();

function fxProfileAvatarProxyUrl(fxId) {
    var id = String(fxId || '').trim().toUpperCase();
    if (!SYNC_URL || !/^FX-[A-F0-9]{10}$/.test(id)) return '';
    return SYNC_URL.replace(/\/$/, '') + '/api/profiles/' + encodeURIComponent(id) + '/avatar';
}

function fxSetSocialAvatar(image, avatarUrl, fxId) {
    if (!image) return;
    var proxyUrl = fxProfileAvatarProxyUrl(fxId);
    var triedProxy = !proxyUrl || String(avatarUrl || '') === proxyUrl;
    image.onerror = function() {
        if (proxyUrl && !triedProxy) {
            triedProxy = true;
            image.src = proxyUrl;
            return;
        }
        image.onerror = null;
        image.src = defaultCover;
    };
    image.src = avatarUrl || proxyUrl || defaultCover;
}

function fxShowAccountToast(message, isError) {
    var target = document.getElementById('account-copy-toast');
    if (!target) return;
    target.textContent = message || '';
    target.style.color = isError ? '#e16f72' : 'var(--accent)';
    if (target._fxToastTimer) window.clearTimeout(target._fxToastTimer);
    target._fxToastTimer = window.setTimeout(function() {
        target.textContent = '';
    }, 3500);
}

function fxCopyText(text, label) {
    var value = String(text || '');
    if (!value) {
        fxShowAccountToast(fxLanguage === 'en' ? 'The link is not ready yet.' : 'Ссылка ещё не готова.', true);
        return Promise.resolve(false);
    }
    function copied() {
        fxShowAccountToast(label || (fxLanguage === 'en' ? 'Copied' : 'Скопировано'));
        return true;
    }
    function failed() {
        fxShowAccountToast(fxLanguage === 'en' ? 'Could not copy. Select the text manually.' : 'Не удалось скопировать. Выдели ссылку вручную.', true);
        return false;
    }
    if (navigator.clipboard && typeof navigator.clipboard.writeText === 'function') {
        return navigator.clipboard.writeText(value).then(copied).catch(function() {
            return fxCopyFallback(value) ? copied() : failed();
        });
    }
    return Promise.resolve(fxCopyFallback(value) ? copied() : failed());
}

function fxCopyFallback(value) {
    var input = document.createElement('textarea');
    input.value = value;
    input.setAttribute('readonly', '');
    input.style.position = 'fixed';
    input.style.opacity = '0';
    input.style.pointerEvents = 'none';
    document.body.appendChild(input);
    input.select();
    var ok = false;
    try { ok = document.execCommand('copy'); } catch (e) {}
    input.remove();
    return ok;
}

function fxBuildShareUrl(params) {
    var url = new URL(window.location.origin + window.location.pathname);
    Object.keys(params || {}).forEach(function(key) {
        if (params[key] !== undefined && params[key] !== null && String(params[key])) {
            url.searchParams.set(key, String(params[key]));
        }
    });
    return url.toString();
}

function fxEncodeStartParameterValue(value) {
    var binary = unescape(encodeURIComponent(String(value || '')));
    return btoa(binary).replace(/=/g, '').replace(/\+/g, '-').replace(/\//g, '_');
}

function fxDecodeStartParameterValue(value) {
    var normalized = String(value || '').replace(/-/g, '+').replace(/_/g, '/');
    while (normalized.length % 4) normalized += '=';
    try {
        return decodeURIComponent(escape(atob(normalized)));
    } catch (error) {
        return '';
    }
}

function fxBuildMiniAppStartParameter(params) {
    if (params && /^FX-[A-F0-9]{10}$/i.test(String(params.fx_profile || ''))) {
        return 'fxp_' + String(params.fx_profile).toUpperCase();
    }
    if (params && params.fx_playlist && /^FX-[A-F0-9]{10}$/i.test(String(params.owner || ''))) {
        return 'fxl_' + String(params.owner).toUpperCase() + '_' +
            fxEncodeStartParameterValue(params.fx_playlist);
    }
    return '';
}

function fxCopyMiniAppLink(params, label) {
    var startParameter = fxBuildMiniAppStartParameter(params);
    if (!startParameter || !SYNC_URL) return fxCopyText(fxBuildShareUrl(params), label);
    return fetch(SYNC_URL.replace(/\/$/, '') + '/api/telegram/app-info', {
        cache: 'no-store'
    }).then(function(response) {
        return response.json().catch(function() { return {}; }).then(function(data) {
            if (!response.ok || !data || data.status !== 'ok' || !data.bot_username) {
                throw new Error((data && data.message) || 'Telegram bot link is unavailable');
            }
            return 'https://t.me/' + data.bot_username + '?startapp=' + encodeURIComponent(startParameter);
        });
    }).then(function(url) {
        return fxCopyText(url, label);
    }).catch(function() {
        fxShowAccountToast(
            fxLanguage === 'en'
                ? 'Telegram Mini App launch link is unavailable; a web link was copied instead.'
                : 'Ссылка запуска Mini App пока недоступна; скопирована веб-ссылка.',
            true
        );
        return fxCopyText(fxBuildShareUrl(params), label);
    });
}

function fxCopyAccountId() {
    var profile = fxAccountSocialState.profile;
    return fxCopyText(profile && profile.fx_id, fxLanguage === 'en' ? 'FX ID copied' : 'FX ID скопирован');
}

function fxCopyProfileLink() {
    var profile = fxAccountSocialState.profile;
    if (!profile || !profile.fx_id) {
        fxShowAccountToast(fxLanguage === 'en' ? 'Profile is still loading.' : 'Профиль ещё загружается.', true);
        return Promise.resolve(false);
    }
    return fxCopyMiniAppLink({ fx_profile: profile.fx_id },
        fxLanguage === 'en' ? 'Profile link copied' : 'Ссылка на профиль скопирована');
}

function fxCopyCurrentPublicLink() {
    if (fxAccountSocialState.publicPlaylistId && fxAccountSocialState.publicOwnerId) {
        return fxCopyMiniAppLink(
            { fx_playlist: fxAccountSocialState.publicPlaylistId, owner: fxAccountSocialState.publicOwnerId },
            fxLanguage === 'en' ? 'Playlist link copied' : 'Ссылка на плейлист скопирована'
        );
    }
    if (fxAccountSocialState.publicProfileId) {
        return fxCopyMiniAppLink(
            { fx_profile: fxAccountSocialState.publicProfileId },
            fxLanguage === 'en' ? 'Profile link copied' : 'Ссылка на профиль скопирована'
        );
    }
    return Promise.resolve(false);
}

function fxScrollAccountSection(id) {
    var target = document.getElementById(id);
    if (target && typeof target.scrollIntoView === 'function') target.scrollIntoView({ behavior: 'smooth', block: 'start' });
}

function fxFormatSocialDate(value) {
    var date = value ? new Date(value) : null;
    if (!date || isNaN(date.getTime())) return '';
    return date.toLocaleString(fxLanguage === 'en' ? 'en-US' : 'ru-RU', {
        day: 'numeric', month: 'short', year: 'numeric',
        hour: '2-digit', minute: '2-digit'
    });
}

function fxRenderPostList(containerId, posts, allowDelete) {
    var box = document.getElementById(containerId);
    if (!box) return;
    box.replaceChildren();
    if (!Array.isArray(posts) || !posts.length) {
        var empty = document.createElement('div');
        empty.className = 'account-social-empty';
        empty.textContent = fxLanguage === 'en' ? 'No posts yet.' : 'Записей пока нет.';
        box.appendChild(empty);
        return;
    }
    posts.forEach(function(post) {
        var card = document.createElement('article');
        card.className = 'account-post-item';
        var content = document.createElement('div');
        content.className = 'account-post-content';
        var body = document.createElement('p');
        body.textContent = String(post.body || '');
        var date = document.createElement('small');
        date.textContent = fxFormatSocialDate(post.created_at);
        content.append(body, date);
        card.appendChild(content);
        if (allowDelete) {
            var remove = document.createElement('button');
            remove.type = 'button';
            remove.textContent = '×';
            remove.title = fxLanguage === 'en' ? 'Delete post' : 'Удалить запись';
            remove.setAttribute('aria-label', remove.title);
            remove.addEventListener('click', function() { fxDeleteAccountPost(post.id); });
            card.appendChild(remove);
        }
        box.appendChild(card);
    });
}

function fxRenderAccountFriends(profile) {
    var requestsBox = document.getElementById('account-friend-requests');
    var friendsBox = document.getElementById('account-friends-list');
    if (requestsBox) requestsBox.replaceChildren();
    if (friendsBox) friendsBox.replaceChildren();

    var requests = Array.isArray(profile.incoming_requests) ? profile.incoming_requests : [];
    if (requestsBox && requests.length) {
        var heading = document.createElement('div');
        heading.style.cssText = 'font-size:11px;font-weight:700;margin:12px 0 6px;';
        heading.textContent = fxLanguage === 'en' ? 'Friend requests' : 'Заявки в друзья';
        requestsBox.appendChild(heading);
        requests.forEach(function(person) {
            var row = fxCreateSocialPerson(person);
            var actions = document.createElement('div');
            actions.className = 'account-social-actions';
            var accept = document.createElement('button');
            accept.type = 'button';
            accept.textContent = fxLanguage === 'en' ? 'Accept' : 'Принять';
            accept.addEventListener('click', function() { fxAcceptFriendRequest(person.fx_id); });
            var decline = document.createElement('button');
            decline.type = 'button';
            decline.textContent = fxLanguage === 'en' ? 'Decline' : 'Отклонить';
            decline.addEventListener('click', function() { fxRemoveFriend(person.fx_id); });
            actions.append(accept, decline);
            row.appendChild(actions);
            requestsBox.appendChild(row);
        });
    }

    var friends = Array.isArray(profile.friends) ? profile.friends : [];
    if (friendsBox) {
        if (!friends.length) {
            var empty = document.createElement('div');
            empty.className = 'account-social-empty';
            empty.textContent = fxLanguage === 'en' ? 'Your friends will appear here.' : 'Здесь появятся твои друзья.';
            friendsBox.appendChild(empty);
        } else {
            friends.forEach(function(person) {
                var row = fxCreateSocialPerson(person);
                var actions = document.createElement('div');
                actions.className = 'account-social-actions';
                var remove = document.createElement('button');
                remove.type = 'button';
                remove.textContent = fxLanguage === 'en' ? 'Remove' : 'Убрать';
                remove.addEventListener('click', function() { fxRemoveFriend(person.fx_id); });
                var copy = document.createElement('button');
                copy.type = 'button';
                copy.textContent = 'FX ID';
                copy.addEventListener('click', function() { fxCopyText(person.fx_id, fxLanguage === 'en' ? 'Friend ID copied' : 'ID друга скопирован'); });
                actions.append(remove, copy);
                row.appendChild(actions);
                friendsBox.appendChild(row);
            });
        }
    }
}

function fxCreateSocialPerson(person) {
    var row = document.createElement('div');
    row.className = 'account-social-person';
    var personFxId = String(person && person.fx_id || '').trim().toUpperCase();
    if (personFxId) {
        row.classList.add('account-social-person-clickable');
        row.setAttribute('role', 'button');
        row.setAttribute('tabindex', '0');
        row.setAttribute('aria-label', (fxLanguage === 'en' ? 'Open profile of ' : 'Открыть профиль пользователя ') + (person.name || personFxId));
        var openProfile = function(event) {
            if (event && event.target && event.target.closest && event.target.closest('.account-social-actions')) return;
            if (event && event.type === 'keydown') {
                if (event.key !== 'Enter' && event.key !== ' ') return;
                event.preventDefault();
            }
            fxOpenFriendProfile(personFxId);
        };
        row.addEventListener('click', openProfile);
        row.addEventListener('keydown', openProfile);
    }
    var avatar = document.createElement('img');
    fxSetSocialAvatar(avatar, person.avatar_url, personFxId);
    avatar.alt = '';
    var info = document.createElement('div');
    info.className = 'account-social-person-info';
    var name = document.createElement('strong');
    name.textContent = person.name || 'Пользователь FX';
    var id = document.createElement('small');
    id.textContent = person.fx_id || '';
    info.append(name, id);
    row.append(avatar, info);
    return row;
}

function fxOpenFriendProfile(fxId) {
    var targetFxId = String(fxId || '').trim().toUpperCase();
    if (!/^FX-[0-9A-F]{10}$/.test(targetFxId)) return;
    fxAccountSocialState.returnToFriends = true;
    fxLoadPublicFxProfile(targetFxId, { fromFriends: true });
}

function fxOpenFriendsView(focusAdd) {
    if (!fxHasAccountAuth()) {
        var gate = document.getElementById('account-browser-gate');
        if (gate) gate.style.display = 'block';
        return;
    }
    var profileView = document.getElementById('account-profile-view');
    var settingsView = document.getElementById('account-settings-view');
    var friendsView = document.getElementById('account-friends-view');
    var publicView = document.getElementById('account-public-view');
    var browserGate = document.getElementById('account-browser-gate');
    if (profileView) profileView.style.display = 'none';
    if (settingsView) settingsView.style.display = 'none';
    if (publicView) publicView.style.display = 'none';
    if (browserGate) browserGate.style.display = 'none';
    if (friendsView) friendsView.style.display = 'block';
    var title = document.getElementById('page-title');
    if (title) title.textContent = fxLanguage === 'en' ? 'Friends' : 'Друзья';
    var input = document.getElementById('account-friend-fx-id');
    if (focusAdd && input) input.focus();
    fxLoadAccountSocialProfile();
}

function fxCloseFriendsView() {
    var friendsView = document.getElementById('account-friends-view');
    if (friendsView) friendsView.style.display = 'none';
    var title = document.getElementById('page-title');
    if (title) title.textContent = fxLanguage === 'en' ? 'Account' : 'Аккаунт';
    renderProfile();
}

function fxReturnToFriends() {
    if (!fxAccountSocialState.returnToFriends) return;
    fxAccountSocialState.publicProfileId = '';
    fxAccountSocialState.publicPlaylistId = '';
    fxAccountSocialState.publicOwnerId = '';
    fxAccountSocialState.publicPlaylistData = null;
    fxAccountSocialState.returnToFriends = false;
    var publicView = document.getElementById('account-public-view');
    if (publicView) publicView.style.display = 'none';
    fxLastNavPress = '';
    switchTab('account');
    fxOpenFriendsView(false);
}

function fxRenderAccountPlaylists() {
    var box = document.getElementById('account-playlists-list');
    if (!box) return;
    box.replaceChildren();
    var playlists = Array.isArray(userPlaylists) ? userPlaylists : [];
    if (!playlists.length) {
        var empty = document.createElement('div');
        empty.className = 'account-social-empty';
        empty.textContent = fxLanguage === 'en' ? 'You do not have playlists yet.' : 'Плейлистов пока нет.';
        box.appendChild(empty);
        return;
    }
    playlists.forEach(function(pl) {
        var row = document.createElement('div');
        row.className = 'account-playlist-item';
        var image = document.createElement('img');
        image.src = pl.cover || defaultCover;
        image.alt = '';
        image.onerror = function() { this.onerror = null; this.src = defaultCover; };
        var info = document.createElement('div');
        info.className = 'account-playlist-info';
        var title = document.createElement('strong');
        title.textContent = pl.name || (fxLanguage === 'en' ? 'Untitled playlist' : 'Без названия');
        var detail = document.createElement('small');
        var isPublic = String(pl.visibility || 'private') === 'public';
        detail.textContent = (Array.isArray(pl.tracks) ? pl.tracks.length : 0) +
            (fxLanguage === 'en' ? ' tracks · ' : ' треков · ') +
            (isPublic ? (fxLanguage === 'en' ? 'Public' : 'Публичный') : (fxLanguage === 'en' ? 'Private' : 'Приватный'));
        info.append(title, detail);
        row.append(image, info);
        var tools = document.createElement('div');
        tools.className = 'account-playlist-tools';
        var toggle = document.createElement('button');
        toggle.type = 'button';
        toggle.textContent = isPublic
            ? (fxLanguage === 'en' ? 'Make private' : 'Закрыть')
            : (fxLanguage === 'en' ? 'Make public' : 'Открыть доступ');
        toggle.addEventListener('click', function() { fxSetPlaylistVisibility(pl.id, isPublic ? 'private' : 'public'); });
        tools.appendChild(toggle);
        if (isPublic) {
            var share = document.createElement('button');
            share.type = 'button';
            share.textContent = fxLanguage === 'en' ? 'Copy link' : 'Скопировать ссылку';
            share.addEventListener('click', function() { fxSharePlaylist(pl.id); });
            tools.appendChild(share);
        }
        row.appendChild(tools);
        box.appendChild(row);
    });
}

function fxLoadAccountSocialProfile() {
    if (fxAccountSocialState.loading) return;
    var publicIdEl = document.getElementById('fx-account-public-id');
    if (!SYNC_URL || !fxHasAccountAuth()) {
        if (publicIdEl) publicIdEl.textContent = '—';
        fxShowAccountToast(fxLanguage === 'en' ? 'Open FX from its Telegram bot to load your social profile.' : 'Открой FX через Telegram, чтобы загрузить социальный профиль.');
        return;
    }
    fxAccountSocialState.loading = true;
    fxAccountApi('/api/account/profile').then(function(profile) {
        fxAccountSocialState.profile = profile;
        if (publicIdEl) publicIdEl.textContent = profile.fx_id || '—';
        var role = document.getElementById('fx-account-role');
        if (role) {
            role.style.display = profile.is_admin ? 'inline-flex' : 'none';
            role.textContent = fxLanguage === 'en' ? 'Administrator' : 'Администратор';
        }
        var profileName = document.getElementById('prof-name');
        if (profileName && !(window.Telegram && Telegram.WebApp && Telegram.WebApp.initDataUnsafe && Telegram.WebApp.initDataUnsafe.user)) {
            profileName.textContent = profile.display_name || (fxLanguage === 'en' ? 'Telegram user' : 'Пользователь Telegram');
        }
        var avatar = document.getElementById('prof-avatar');
        if (avatar) fxSetSocialAvatar(avatar, profile.avatar_url, profile.fx_id);
        var username = document.getElementById('account-username');
        if (username) username.textContent = profile.telegram_username
            ? (fxLanguage === 'en' ? 'Telegram username: @' : 'Юзернейм Telegram: @') + profile.telegram_username
            : (fxLanguage === 'en' ? 'Telegram username: not set' : 'Юзернейм Telegram: не указан');
        var friendCount = document.getElementById('account-friends-count');
        var postCount = document.getElementById('account-posts-count');
        if (friendCount) friendCount.textContent = String(profile.counts && profile.counts.friends || 0);
        if (postCount) postCount.textContent = String(profile.counts && profile.counts.posts || 0);
        fxRenderAccountFriends(profile);
        fxRenderPostList('account-posts-list', profile.posts, true);
        fxRenderAccountPlaylists();
    }).catch(function(error) {
        fxShowAccountToast(String(error && error.message ? error.message : error), true);
    }).finally(function() {
        fxAccountSocialState.loading = false;
    });
}

function fxSetFriendRequestStatus(target, message, isError) {
    if (!target) return;
    target.textContent = message || '';
    target.classList.toggle('is-info', !!message && !isError);
    target.classList.toggle('is-error', !!message && !!isError);
}

function fxSendFriendRequest() {
    var input = document.getElementById('account-friend-fx-id');
    var status = document.getElementById('account-friend-status');
    var fxId = String(input && input.value || '').trim().toUpperCase();
    if (!fxId) {
        fxSetFriendRequestStatus(status,
            fxLanguage === 'en' ? 'Enter an FX profile ID.' : 'Введи FX ID профиля.',
            true);
        return;
    }
    fxAccountApi('/api/account/friends', { method: 'POST', body: { fx_id: fxId } }).then(function(result) {
        var message = result.already_friends
            ? (fxLanguage === 'en' ? 'You are already friends.' : 'Вы уже друзья.')
            : result.accepted_mutual_request
                ? (fxLanguage === 'en' ? 'The incoming request was accepted. You are now friends.' : 'Встречная заявка принята — теперь вы друзья.')
                : result.already_pending
                    ? (fxLanguage === 'en' ? 'The request has already been sent. Waiting for confirmation.' : 'Заявка уже отправлена. Ожидаем подтверждения пользователя.')
                    : (fxLanguage === 'en' ? 'Request sent. This person will appear in your friends list after accepting it.' : 'Заявка отправлена. Пользователь появится в списке друзей после подтверждения.');
        fxSetFriendRequestStatus(status, message, false);
        if (input) input.value = '';
        fxLoadAccountSocialProfile();
    }).catch(function(error) {
        fxSetFriendRequestStatus(status, String(error && error.message ? error.message : error), true);
    });
}

function fxAcceptFriendRequest(fxId) {
    fxAccountApi('/api/account/friends/' + encodeURIComponent(fxId) + '/accept', { method: 'POST', body: {} })
        .then(function() { fxLoadAccountSocialProfile(); })
        .catch(function(error) { fxShowAccountToast(String(error && error.message ? error.message : error), true); });
}

function fxRemoveFriend(fxId) {
    if (!window.confirm(fxLanguage === 'en' ? 'Remove this friend/request?' : 'Удалить этого друга или заявку?')) return;
    fxAccountApi('/api/account/friends/' + encodeURIComponent(fxId), { method: 'DELETE' })
        .then(function() { fxLoadAccountSocialProfile(); })
        .catch(function(error) { fxShowAccountToast(String(error && error.message ? error.message : error), true); });
}

function fxCreateAccountPost() {
    var input = document.getElementById('account-post-composer');
    var status = document.getElementById('account-post-status');
    var body = String(input && input.value || '').trim();
    if (!body) {
        if (status) status.textContent = fxLanguage === 'en' ? 'Write something first.' : 'Сначала напиши текст записи.';
        return;
    }
    fxAccountApi('/api/account/posts', { method: 'POST', body: { body: body } }).then(function() {
        if (input) input.value = '';
        var count = document.getElementById('account-post-char-count');
        if (count) count.textContent = '0 / 2000';
        if (status) status.textContent = fxLanguage === 'en' ? 'Post published.' : 'Запись опубликована.';
        fxLoadAccountSocialProfile();
    }).catch(function(error) {
        if (status) status.textContent = String(error && error.message ? error.message : error);
    });
}

function fxDeleteAccountPost(postId) {
    if (!window.confirm(fxLanguage === 'en' ? 'Delete this post?' : 'Удалить эту запись?')) return;
    fxAccountApi('/api/account/posts/' + encodeURIComponent(postId), { method: 'DELETE' })
        .then(function() { fxLoadAccountSocialProfile(); })
        .catch(function(error) { fxShowAccountToast(String(error && error.message ? error.message : error), true); });
}

function fxSetPlaylistVisibility(playlistId, visibility) {
    var playlist = userPlaylists.find(function(item) { return String(item.id) === String(playlistId); });
    if (!playlist) return;
    var previousVisibility = String(playlist.visibility || 'private');
    var nextVisibility = visibility === 'public' ? 'public' : 'private';
    if (previousVisibility === nextVisibility) return;
    playlist.visibility = nextVisibility;
    persistPlaylistChanges();
    fxRenderAccountPlaylists();
    syncToBot({ silent: true }).then(function(ok) {
        if (!ok) {
            playlist.visibility = previousVisibility;
            persistPlaylistChanges();
            fxRenderAccountPlaylists();
            fxShowAccountToast(fxLanguage === 'en' ? 'Privacy change was not saved; the previous setting was restored.' : 'Изменение приватности не сохранилось; возвращена предыдущая настройка.', true);
            return;
        }
        fxShowAccountToast(playlist.visibility === 'public'
            ? (fxLanguage === 'en' ? 'Playlist set to public. It is now shareable.' : 'Плейлист стал публичным. Теперь его можно отправить по ссылке.')
            : (fxLanguage === 'en' ? 'Playlist is private.' : 'Плейлист снова приватный.'));
        fxLoadAccountSocialProfile();
    });
}

function fxSharePlaylist(playlistId) {
    var profile = fxAccountSocialState.profile;
    var playlist = userPlaylists.find(function(item) { return String(item.id) === String(playlistId); });
    if (!profile || !profile.fx_id || !playlist || String(playlist.visibility || 'private') !== 'public') return;
    syncToBot({ silent: true }).then(function(ok) {
        if (!ok) {
            fxShowAccountToast(fxLanguage === 'en' ? 'Cloud sync is not verified yet. Try again.' : 'Синхронизация не подтверждена. Попробуй ещё раз.', true);
            return;
        }
        fxCopyMiniAppLink(
            { fx_playlist: playlist.id, owner: profile.fx_id },
            fxLanguage === 'en' ? 'Playlist link copied' : 'Ссылка на плейлист скопирована'
        );
    });
}

function fxShowAccountPublicShell() {
    var tabs = ['home', 'notes', 'media', 'account'];
    tabs.forEach(function(tab) {
        var panel = document.getElementById('tab-' + tab);
        if (panel) panel.style.display = tab === 'account' ? 'block' : 'none';
        var nav = document.getElementById('nav-' + tab);
        if (nav) nav.classList.toggle('active', tab === 'account');
    });
    var header = document.querySelector('.header');
    if (header) header.style.display = 'none';
    var pageTitle = document.getElementById('page-title');
    if (pageTitle) {
        pageTitle.style.display = 'block';
        pageTitle.textContent = fxLanguage === 'en' ? 'FX profile' : 'Профиль FX';
    }
    var headerButtons = document.getElementById('header-btns');
    if (headerButtons) headerButtons.style.display = 'none';
    var profileView = document.getElementById('account-profile-view');
    var settingsView = document.getElementById('account-settings-view');
    var friendsView = document.getElementById('account-friends-view');
    var browserGate = document.getElementById('account-browser-gate');
    var publicView = document.getElementById('account-public-view');
    if (profileView) profileView.style.display = 'none';
    if (settingsView) settingsView.style.display = 'none';
    if (friendsView) friendsView.style.display = 'none';
    if (browserGate) browserGate.style.display = 'none';
    if (publicView) publicView.style.display = 'block';
}

function fxRenderPublicPlaylistSummaries(playlists) {
    var box = document.getElementById('fx-public-playlists');
    if (!box) return;
    box.replaceChildren();
    if (!Array.isArray(playlists) || !playlists.length) {
        var empty = document.createElement('div');
        empty.className = 'account-social-empty';
        empty.textContent = fxLanguage === 'en' ? 'No public playlists.' : 'Публичных плейлистов пока нет.';
        box.appendChild(empty);
        return;
    }
    playlists.forEach(function(pl) {
        var item = document.createElement('button');
        item.type = 'button';
        item.className = 'account-playlist-item';
        item.style.width = '100%';
        item.style.textAlign = 'left';
        var cover = document.createElement('img');
        cover.src = pl.cover || defaultCover;
        cover.alt = '';
        var info = document.createElement('div');
        info.className = 'account-playlist-info';
        var name = document.createElement('strong');
        name.textContent = pl.name || 'Плейлист';
        var count = document.createElement('small');
        count.textContent = String(pl.track_count || 0) + (fxLanguage === 'en' ? ' tracks' : ' треков');
        info.append(name, count);
        item.append(cover, info);
        item.addEventListener('click', function() { fxLoadPublicPlaylist(fxAccountSocialState.publicProfileId, pl.id); });
        box.appendChild(item);
    });
}

function fxLoadPublicFxProfile(fxId, options) {
    var fromFriends = !!(options && options.fromFriends);
    fxAccountSocialState.returnToFriends = fromFriends;
    var backButton = document.getElementById('fx-public-back-to-friends');
    if (backButton) backButton.style.display = fromFriends ? 'inline-flex' : 'none';
    if (!SYNC_URL) {
        fxShowAccountPublicShell();
        var missingStatus = document.getElementById('fx-public-status');
        if (missingStatus) missingStatus.textContent = fxLanguage === 'en' ? 'FX server is not configured.' : 'Сервер FX не настроен.';
        return;
    }
    document.getElementById('fx-public-profile-content').style.display = 'block';
    document.getElementById('fx-public-playlist-content').style.display = 'none';
    fxAccountSocialState.publicProfileId = String(fxId || '').toUpperCase();
    fxAccountSocialState.publicPlaylistId = '';
    fxAccountSocialState.publicOwnerId = fxAccountSocialState.publicProfileId;
    fxAccountSocialState.publicPlaylistData = null;
    fxShowAccountPublicShell();
    var status = document.getElementById('fx-public-status');
    if (status) status.textContent = fxLanguage === 'en' ? 'Loading profile…' : 'Загружаем профиль…';
    fetch(SYNC_URL.replace(/\/$/, '') + '/api/profiles/' + encodeURIComponent(fxAccountSocialState.publicProfileId), { cache: 'no-store' })
        .then(function(response) {
            return response.json().catch(function() { return {}; }).then(function(data) {
                if (!response.ok || !data || data.status !== 'ok') throw new Error((data && data.message) || ('HTTP ' + response.status));
                return data;
            });
        }).then(function(profile) {
            document.getElementById('fx-public-view-title').textContent = fxLanguage === 'en' ? 'FX profile' : 'Профиль FX';
            document.getElementById('fx-public-name').textContent = profile.display_name || 'Пользователь FX';
            document.getElementById('fx-public-id').textContent = profile.fx_id || fxAccountSocialState.publicProfileId;
            var avatar = document.getElementById('fx-public-avatar');
            fxSetSocialAvatar(avatar, profile.avatar_url, profile.fx_id || fxAccountSocialState.publicProfileId);
            var publicRole = document.getElementById('fx-public-role');
            if (publicRole) {
                publicRole.style.display = profile.is_admin ? 'inline-flex' : 'none';
                publicRole.textContent = fxLanguage === 'en' ? 'Administrator' : 'Администратор';
            }
            document.getElementById('fx-public-friends-count').textContent = String(profile.counts && profile.counts.friends || 0);
            document.getElementById('fx-public-posts-count').textContent = String(profile.counts && profile.counts.posts || 0);
            var publicPlaylistCount = document.getElementById('fx-public-playlists-count');
            if (publicPlaylistCount) publicPlaylistCount.textContent = String(profile.counts && profile.counts.public_playlists || 0);
            fxRenderPublicPlaylistSummaries(profile.playlists);
            fxRenderPostList('fx-public-posts', profile.posts, false);
            var addFriend = document.getElementById('fx-public-add-friend');
            if (addFriend) addFriend.style.display = 'none';
            if (fxHasAccountAuth()) {
                var setFriendVisibility = function(ownProfile) {
                    if (ownProfile) fxAccountSocialState.profile = ownProfile;
                    var isOwn = ownProfile && ownProfile.fx_id === profile.fx_id;
                    if (addFriend) addFriend.style.display = isOwn ? 'none' : 'inline-flex';
                };
                if (fxAccountSocialState.profile && fxAccountSocialState.profile.fx_id) {
                    setFriendVisibility(fxAccountSocialState.profile);
                } else {
                    fxAccountApi('/api/account/profile').then(setFriendVisibility).catch(function() {});
                }
            }
            if (status) status.textContent = '';
        }).catch(function(error) {
            if (status) status.textContent = String(error && error.message ? error.message : error);
        });
}

function fxFindLocalTrackForSharedPlaylistTrack(sharedTrack) {
    var catalogTrackId = String(sharedTrack && sharedTrack.catalog_track_id || '').trim();
    var media = (Array.isArray(tracks) ? tracks : []).filter(function(item) {
        return item && item.type !== 'note' && item.type !== 'fx_catalog';
    });
    if (catalogTrackId) {
        var catalogMatches = media.filter(function(item) {
            return String(item.catalogTrackId || '') === catalogTrackId;
        });
        if (catalogMatches.length === 1) return catalogMatches[0];
    }

    var title = cleanName(sharedTrack && sharedTrack.title || '').trim().toLocaleLowerCase();
    var artist = String(sharedTrack && sharedTrack.artist || '').trim().toLocaleLowerCase();
    if (!title) return null;
    var candidates = media.filter(function(item) {
        if (cleanName(item.title || '').trim().toLocaleLowerCase() !== title) return false;
        return String(item.artist || '').trim().toLocaleLowerCase() === artist;
    });
    return candidates.length === 1 ? candidates[0] : null;
}

function fxUpdatePublicPlaylistImportButton() {
    var button = document.getElementById('fx-public-import-playlist');
    if (!button) return;
    var hasAuth = !!(window.Telegram && Telegram.WebApp && Telegram.WebApp.initData);
    var data = fxAccountSocialState.publicPlaylistData;
    var ownerFxId = String(fxAccountSocialState.publicOwnerId || '').toUpperCase();
    var playlistId = String(fxAccountSocialState.publicPlaylistId || '');
    var alreadySaved = (Array.isArray(userPlaylists) ? userPlaylists : []).some(function(item) {
        var source = item && item.sourcePublicPlaylist;
        return source && String(source.ownerFxId || '').toUpperCase() === ownerFxId &&
            String(source.playlistId || '') === playlistId;
    });
    button.style.display = hasAuth && data ? 'inline-flex' : 'none';
    button.disabled = alreadySaved;
    button.textContent = alreadySaved
        ? (fxLanguage === 'en' ? '✓ Added to my playlists' : '✓ Уже в моих плейлистах')
        : (fxLanguage === 'en' ? '＋ Add to my playlists' : '＋ Добавить в мои плейлисты');
}

function fxImportPublicPlaylistToMyAccount() {
    var data = fxAccountSocialState.publicPlaylistData;
    if (!window.Telegram || !Telegram.WebApp || !Telegram.WebApp.initData) {
        fxShowAccountToast(
            fxLanguage === 'en' ? 'Open FX from Telegram to save this playlist.' : 'Открой FX через Telegram, чтобы сохранить плейлист.',
            true
        );
        return;
    }
    if (!data || !data.playlist) return;
    var owner = data.owner || {};
    var playlist = data.playlist || {};
    var ownerFxId = String(owner.fx_id || fxAccountSocialState.publicOwnerId || '').toUpperCase();
    var playlistId = String(playlist.id || fxAccountSocialState.publicPlaylistId || '');
    if (userPlaylists.some(function(item) {
        var source = item && item.sourcePublicPlaylist;
        return source && String(source.ownerFxId || '').toUpperCase() === ownerFxId &&
            String(source.playlistId || '') === playlistId;
    })) {
        fxUpdatePublicPlaylistImportButton();
        return;
    }

    var importedTracks = (Array.isArray(playlist.tracks) ? playlist.tracks : []).map(function(sharedTrack, index) {
        var local = fxFindLocalTrackForSharedPlaylistTrack(sharedTrack);
        if (local) {
            var playableCopy = Object.assign({}, local);
            if (!playableCopy.catalogTrackId && sharedTrack.catalog_track_id) {
                playableCopy.catalogTrackId = sharedTrack.catalog_track_id;
            }
            if (!playableCopy.catalogArtistPublicId && sharedTrack.catalog_artist_public_id) {
                playableCopy.catalogArtistPublicId = sharedTrack.catalog_artist_public_id;
            }
            return playableCopy;
        }
        return {
            id: 'fxshared_' + ownerFxId + '_' + playlistId + '_' + index,
            type: 'fx_catalog',
            title: cleanName(sharedTrack.title || 'Без названия'),
            artist: String(sharedTrack.artist || ''),
            cover: sharedTrack.cover || '',
            cover_small: sharedTrack.cover || '',
            cover_large: sharedTrack.cover || '',
            duration: Number(sharedTrack.duration) || null,
            catalogTrackId: sharedTrack.catalog_track_id || null,
            catalogArtistPublicId: sharedTrack.catalog_artist_public_id || null,
            fxSharedReference: true
        };
    });
    var now = Date.now();
    var imported = {
        id: 'fxsharedlist_' + now + '_' + Math.floor(Math.random() * 100000),
        name: String(playlist.name || 'Публичный плейлист').slice(0, 120),
        cover: String(playlist.cover || ''),
        description: String(playlist.description || ''),
        mood: null,
        createdAt: now,
        updatedAt: now,
        visibility: 'private',
        sourcePublicPlaylist: {
            ownerFxId: ownerFxId,
            playlistId: playlistId,
            ownerName: String(owner.display_name || 'Пользователь FX')
        },
        tracks: importedTracks
    };
    userPlaylists.unshift(imported);
    persistPlaylistChanges();
    fxUpdatePublicPlaylistImportButton();
    syncToBot({ silent: true }).then(function(ok) {
        if (!ok) {
            userPlaylists = userPlaylists.filter(function(item) { return item !== imported; });
            persistPlaylistChanges();
            fxUpdatePublicPlaylistImportButton();
            fxShowAccountToast(
                fxLanguage === 'en'
                    ? 'Playlist was not saved to your account. Try again.'
                    : 'Плейлист не сохранился в аккаунте. Попробуй ещё раз.',
                true
            );
            return;
        }
        fxUpdatePublicPlaylistImportButton();
        fxRenderAccountPlaylists();
        var count = document.getElementById('account-playlist-count');
        if (count) count.textContent = String(userPlaylists.length);
        var playableCount = importedTracks.filter(function(track) { return track && track.type !== 'fx_catalog'; }).length;
        fxShowAccountToast(
            fxLanguage === 'en'
                ? 'Playlist saved. ' + playableCount + ' track(s) matched your own Media library.'
                : 'Плейлист сохранён. Совпадений с твоей Медиатекой: ' + playableCount + ' из ' + importedTracks.length + '.'
        );
    });
}

function fxLoadPublicPlaylist(ownerId, playlistId) {
    if (!SYNC_URL) {
        fxShowAccountPublicShell();
        var missingStatus = document.getElementById('fx-public-status');
        if (missingStatus) missingStatus.textContent = fxLanguage === 'en' ? 'FX server is not configured.' : 'Сервер FX не настроен.';
        return;
    }
    fxAccountSocialState.publicProfileId = String(ownerId || '').toUpperCase();
    fxAccountSocialState.publicOwnerId = fxAccountSocialState.publicProfileId;
    fxAccountSocialState.publicPlaylistId = String(playlistId || '');
    fxAccountSocialState.publicPlaylistData = null;
    fxUpdatePublicPlaylistImportButton();
    fxShowAccountPublicShell();
    var backButton = document.getElementById('fx-public-back-to-friends');
    if (backButton) backButton.style.display = 'none';
    document.getElementById('fx-public-profile-content').style.display = 'none';
    document.getElementById('fx-public-playlist-content').style.display = 'block';
    document.getElementById('fx-public-view-title').textContent = fxLanguage === 'en' ? 'Public playlist' : 'Публичный плейлист';
    fetch(SYNC_URL.replace(/\/$/, '') + '/api/playlists/' +
        encodeURIComponent(fxAccountSocialState.publicOwnerId) + '/' + encodeURIComponent(fxAccountSocialState.publicPlaylistId),
        { cache: 'no-store' })
        .then(function(response) {
            return response.json().catch(function() { return {}; }).then(function(data) {
                if (!response.ok || !data || data.status !== 'ok') throw new Error((data && data.message) || ('HTTP ' + response.status));
                return data;
            });
        }).then(function(data) {
            fxAccountSocialState.publicPlaylistData = data;
            var playlist = data.playlist || {};
            var owner = data.owner || {};
            fxUpdatePublicPlaylistImportButton();
            document.getElementById('fx-public-playlist-name').textContent = playlist.name || 'Плейлист';
            document.getElementById('fx-public-playlist-owner').textContent = (owner.display_name || 'Пользователь FX') + ' · ' + (owner.fx_id || '');
            document.getElementById('fx-public-playlist-description').textContent = playlist.description || '';
            var box = document.getElementById('fx-public-playlist-tracks');
            box.replaceChildren();
            (playlist.tracks || []).forEach(function(track, index) {
                var row = document.createElement('div');
                row.className = 'account-public-playlist-track';
                var cover = document.createElement('img');
                cover.src = track.cover || defaultCover;
                cover.alt = '';
                var info = document.createElement('div');
                var title = document.createElement('strong');
                title.textContent = (index + 1) + '. ' + (track.title || 'Без названия');
                var artist = document.createElement('small');
                artist.textContent = track.artist || '';
                info.append(title, artist);
                row.append(cover, info);
                box.appendChild(row);
            });
        }).catch(function(error) {
            document.getElementById('fx-public-playlist-name').textContent =
                fxLanguage === 'en' ? 'Playlist unavailable' : 'Плейлист недоступен';
            document.getElementById('fx-public-playlist-description').textContent =
                String(error && error.message ? error.message : error);
        });
}

function fxOpenCurrentPublicProfile() {
    var profileId = fxAccountSocialState.publicOwnerId || fxAccountSocialState.publicProfileId;
    if (!profileId) return;
    fxLoadPublicFxProfile(profileId, { fromFriends: !!fxAccountSocialState.returnToFriends });
}

function fxAddPublicProfileAsFriend() {
    var fxId = fxAccountSocialState.publicProfileId;
    if (!fxId) return;
    fxAccountApi('/api/account/friends', { method: 'POST', body: { fx_id: fxId } })
        .then(function(result) {
            var status = document.getElementById('fx-public-status');
            var message = result.already_friends
                ? (fxLanguage === 'en' ? 'You are already friends.' : 'Вы уже друзья.')
                : result.accepted_mutual_request
                    ? (fxLanguage === 'en' ? 'The incoming request was accepted. You are now friends.' : 'Встречная заявка принята — теперь вы друзья.')
                    : result.already_pending
                        ? (fxLanguage === 'en' ? 'The request has already been sent. Waiting for confirmation.' : 'Заявка уже отправлена. Ожидаем подтверждения пользователя.')
                        : (fxLanguage === 'en' ? 'Request sent. This person will appear in your friends list after accepting it.' : 'Заявка отправлена. Пользователь появится в списке друзей после подтверждения.');
            fxSetFriendRequestStatus(status, message, false);
            fxLoadAccountSocialProfile();
        })
        .catch(function(error) {
            var status = document.getElementById('fx-public-status');
            fxSetFriendRequestStatus(status, String(error && error.message ? error.message : error), true);
        });
}

function fxOpenSharedRouteFromUrl() {
    var params = new URLSearchParams(window.location.search || '');
    var playlistId = params.get('fx_playlist');
    var ownerId = params.get('owner');
    var profileId = params.get('fx_profile');
    var startParameter = params.get('tgWebAppStartParam') ||
        (window.Telegram && Telegram.WebApp && Telegram.WebApp.initDataUnsafe
            ? Telegram.WebApp.initDataUnsafe.start_param : '');
    if (startParameter && !profileId && !playlistId) {
        var profileMatch = String(startParameter).match(/^fxp_(FX-[A-F0-9]{10})$/i);
        var playlistMatch = String(startParameter).match(/^fxl_(FX-[A-F0-9]{10})_([A-Za-z0-9_-]+)$/i);
        if (profileMatch) profileId = profileMatch[1];
        if (playlistMatch) {
            ownerId = playlistMatch[1];
            playlistId = fxDecodeStartParameterValue(playlistMatch[2]);
        }
    }
    if (playlistId && ownerId) {
        fxLoadPublicPlaylist(ownerId, playlistId);
        return true;
    }
    if (profileId) {
        fxLoadPublicFxProfile(profileId);
        return true;
    }
    return false;
}

function resetFxPublicCatalogSearch() {
    fxPublicCatalogSearch.requestId += 1;
    fxPublicCatalogSearch.query = '';
    fxPublicCatalogSearch.items = [];
    fxPublicCatalogSearch.loading = false;
    fxPublicCatalogSearch.loaded = false;
    fxPublicCatalogSearch.error = '';
}

function requestFxPublicCatalogSearch(rawQuery, forceRefresh) {
    var query = String(rawQuery || '').trim().slice(0, 120);
    if (query.length < 2) {
        if (fxPublicCatalogSearch.query || fxPublicCatalogSearch.items.length ||
            fxPublicCatalogSearch.loading || fxPublicCatalogSearch.error) {
            resetFxPublicCatalogSearch();
        }
        return;
    }
    if (!SYNC_URL) {
        fxPublicCatalogSearch.error = 'server_not_configured';
        fxPublicCatalogSearch.loaded = true;
        return;
    }
    if (!forceRefresh && fxPublicCatalogSearch.query === query &&
        (fxPublicCatalogSearch.loading || fxPublicCatalogSearch.loaded)) return;

    var requestId = fxPublicCatalogSearch.requestId + 1;
    fxPublicCatalogSearch.requestId = requestId;
    fxPublicCatalogSearch.query = query;
    fxPublicCatalogSearch.items = [];
    fxPublicCatalogSearch.loading = true;
    fxPublicCatalogSearch.loaded = false;
    fxPublicCatalogSearch.error = '';

    fetch(SYNC_URL.replace(/\/$/, '') + '/api/catalog/search?q=' + encodeURIComponent(query), {
        method: 'GET',
        cache: 'no-store'
    }).then(function(response) {
        if (!response.ok) throw new Error('HTTP ' + response.status);
        return response.json();
    }).then(function(result) {
        if (requestId !== fxPublicCatalogSearch.requestId || query !== fxPublicCatalogSearch.query) return;
        fxPublicCatalogSearch.items = (result && result.status === 'ok' && Array.isArray(result.items))
            ? result.items.map(function(item) {
                var publicId = String(item.public_id || '').trim();
                if (!publicId) return null;
                var artist = item.artist_names || item.primary_artist_name || '';
                var artwork = item.artwork_url || defaultCover;
                return {
                    id: 'catalog:' + publicId,
                    catalogTrackId: publicId,
                    type: 'fx_catalog',
                    title: item.title || 'Без названия',
                    artist: artist,
                    duration: Number(item.duration_ms) > 0 ? Number(item.duration_ms) / 1000 : null,
                    cover: artwork,
                    cover_small: artwork,
                    cover_large: artwork,
                    catalogArtistPublicId: item.primary_artist_public_id || null,
                    catalogReleasePublicId: item.release_public_id || null,
                    releaseTitle: item.release_title || '',
                    visibility: 'public',
                    pl: 'catalog'
                };
            }).filter(Boolean)
            : [];
        fxPublicCatalogSearch.loading = false;
        fxPublicCatalogSearch.loaded = true;
        if (activeTab === 'media' && currentPl === 'all') renderMediaList();
    }).catch(function(error) {
        if (requestId !== fxPublicCatalogSearch.requestId || query !== fxPublicCatalogSearch.query) return;
        fxPublicCatalogSearch.loading = false;
        fxPublicCatalogSearch.loaded = true;
        fxPublicCatalogSearch.error = String(error && error.message ? error.message : error);
        console.warn('FX public catalog search failed:', fxPublicCatalogSearch.error);
        if (activeTab === 'media' && currentPl === 'all') renderMediaList();
    });
}

function resetFxCatalogMediaSearch() {
    fxCatalogMediaSearch.requestId += 1;
    fxCatalogMediaSearch.query = '';
    fxCatalogMediaSearch.items = [];
    fxCatalogMediaSearch.loading = false;
    fxCatalogMediaSearch.loaded = false;
    fxCatalogMediaSearch.error = '';
}

function requestFxCatalogMediaSearch(rawQuery, forceRefresh) {
    var query = String(rawQuery || '').trim().slice(0, 120);
    if (query.length < 2) {
        if (fxCatalogMediaSearch.query || fxCatalogMediaSearch.items.length ||
            fxCatalogMediaSearch.loading || fxCatalogMediaSearch.error) {
            resetFxCatalogMediaSearch();
        }
        return;
    }
    if (!fxIsCatalogAdmin || !SYNC_URL) {
        if (fxCatalogMediaSearch.query || fxCatalogMediaSearch.items.length) resetFxCatalogMediaSearch();
        return;
    }
    if (!forceRefresh && fxCatalogMediaSearch.query === query &&
        (fxCatalogMediaSearch.loading || fxCatalogMediaSearch.loaded)) return;

    var requestId = fxCatalogMediaSearch.requestId + 1;
    fxCatalogMediaSearch.requestId = requestId;
    fxCatalogMediaSearch.query = query;
    fxCatalogMediaSearch.items = [];
    fxCatalogMediaSearch.loading = true;
    fxCatalogMediaSearch.loaded = false;
    fxCatalogMediaSearch.error = '';

    fetch(SYNC_URL.replace(/\/$/, '') + '/api/catalog/admin/media-search?q=' + encodeURIComponent(query), {
        method: 'GET',
        headers: telegramAuthHeaders(),
        cache: 'no-store'
    }).then(function(response) {
        if (!response.ok) throw new Error('HTTP ' + response.status);
        return response.json();
    }).then(function(result) {
        if (requestId !== fxCatalogMediaSearch.requestId || query !== fxCatalogMediaSearch.query) return;
        fxCatalogMediaSearch.items = (result && result.status === 'ok' && Array.isArray(result.items))
            ? result.items.map(function(item) {
                return {
                    id: Number(item.incoming_media_id || item.id),
                    incomingMediaId: Number(item.incoming_media_id || item.id),
                    catalogTrackId: item.catalog_track_public_id || null,
                    type: 'fx_incoming',
                    title: item.title || item.file_name || 'Без названия',
                    fileName: item.file_name || '',
                    artist: item.artist || '',
                    duration: Number(item.duration) || null,
                    url: null,
                    cover: item.cover_small || item.cover_large || defaultCover,
                    cover_small: item.cover_small || item.cover_large || defaultCover,
                    cover_large: item.cover_large || item.cover_small || null,
                    sourceLabel: item.source_label || '',
                    created_at: item.created_at || '',
                    isCatalogued: item.is_catalogued === true,
                    pl: 'incoming'
                };
            }).filter(function(item) { return Number.isFinite(item.id) && item.id > 0; })
            : [];
        fxCatalogMediaSearch.loading = false;
        fxCatalogMediaSearch.loaded = true;
        if (activeTab === 'media' && currentPl === 'all') renderMediaList();
    }).catch(function(error) {
        if (requestId !== fxCatalogMediaSearch.requestId || query !== fxCatalogMediaSearch.query) return;
        fxCatalogMediaSearch.loading = false;
        fxCatalogMediaSearch.loaded = true;
        fxCatalogMediaSearch.error = String(error && error.message ? error.message : error);
        console.warn('FX incoming media search failed:', fxCatalogMediaSearch.error);
        if (activeTab === 'media' && currentPl === 'all') renderMediaList();
    });
}

function requestFxIncomingMediaStreamUrl(track) {
    var mediaId = track && (track.incomingMediaId || track.id);
    if (!fxIsCatalogAdmin || !SYNC_URL || !mediaId ||
        !window.Telegram || !Telegram.WebApp || !Telegram.WebApp.initData) {
        return Promise.reject(new Error('Для прослушивания поступления нужен доступ администратора FX.'));
    }
    return fetch(SYNC_URL.replace(/\/$/, '') + '/api/catalog/admin/incoming-media/' +
        encodeURIComponent(mediaId) + '/stream-url', {
            method: 'GET',
            headers: telegramAuthHeaders(),
            cache: 'no-store'
        }).then(function(response) {
            return response.json().catch(function() { return {}; }).then(function(result) {
                if (!response.ok || !result || result.status !== 'ok' || !result.url) {
                    throw new Error((result && result.message) || ('HTTP ' + response.status));
                }
                return result.url;
            });
        });
}

function refreshArtistAdminSurfaces() {
    if (typeof renderHomeCatalogArtists === 'function' &&
        Array.isArray(fxHomeCatalogArtists.items) && fxHomeCatalogArtists.loadedAt) {
        renderHomeCatalogArtists(fxHomeCatalogArtists.items);
        if (fxHomeDirectoryView === 'artists' && typeof renderHomeArtistsDirectory === 'function') {
            renderHomeArtistsDirectory(fxHomeCatalogArtists.items);
        }
    }
    if (fxCatalogPage && fxCatalogPage.type === 'artist' &&
        typeof renderFxCatalogEntityPage === 'function') {
        renderFxCatalogEntityPage();
    }
}

function refreshCatalogAdminAccess() {
    var entry = document.getElementById('catalog-admin-entry');
    if (entry) entry.style.display = 'none';
    if (!SYNC_URL || !fxHasAccountAuth()) {
        fxIsCatalogAdmin = false;
        if (typeof window.fxArtistAdminSetAccess === 'function') window.fxArtistAdminSetAccess(false);
        refreshArtistAdminSurfaces();
        resetFxCatalogMediaSearch();
        return;
    }

    fetch(SYNC_URL.replace(/\/$/, '') + '/api/catalog/admin/status', {
        method: 'GET',
        headers: telegramAuthHeaders(),
        cache: 'no-store'
    }).then(function(response) {
        if (!response.ok) throw new Error('HTTP ' + response.status);
        return response.json();
    }).then(function(result) {
        fxIsCatalogAdmin = !!(result && result.status === 'ok' && result.is_admin === true);
        if (typeof window.fxArtistAdminSetAccess === 'function') window.fxArtistAdminSetAccess(fxIsCatalogAdmin);
        refreshArtistAdminSurfaces();
        var youtubeOverlay = document.getElementById('youtube-directory-overlay');
        if (youtubeOverlay && youtubeOverlay.style.display === 'flex') renderYoutubeDirectory();
        if (typeof renderHomeFxRecommendations === 'function') renderHomeFxRecommendations();
        if (entry) entry.style.display = fxIsCatalogAdmin ? '' : 'none';
        if (!fxIsCatalogAdmin) {
            resetFxCatalogMediaSearch();
            return;
        }
        var searchInput = document.getElementById('search-input');
        var query = searchInput ? searchInput.value.trim() : '';
        if (activeTab === 'media' && currentPl === 'all' && query.length >= 2) {
            requestFxCatalogMediaSearch(query, true);
        }
    }).catch(function() {
        fxIsCatalogAdmin = false;
        if (typeof window.fxArtistAdminSetAccess === 'function') window.fxArtistAdminSetAccess(false);
        refreshArtistAdminSurfaces();
        if (typeof renderHomeFxRecommendations === 'function') renderHomeFxRecommendations();
        if (entry) entry.style.display = 'none';
        resetFxCatalogMediaSearch();
    });
}

function openCatalogAdmin() {
    window.location.href = new URL('catalog-admin.html', window.location.href).toString();
}

function getServerBackupUserId() {
    var webApp = window.Telegram && Telegram.WebApp;
    var user = webApp && webApp.initDataUnsafe && webApp.initDataUnsafe.user;
    return user && user.id ? 'test_' + String(user.id) : '';
}

function parseServerBackupData(data) {
    var parsed = typeof data === 'string' ? JSON.parse(data) : data;
    if (Array.isArray(parsed)) {
        return { tracks: parsed, playlists: [], language: null };
    }
    if (!parsed || typeof parsed !== 'object') {
        throw new Error('Unsupported cloud backup format');
    }
    return {
        tracks: Array.isArray(parsed.tracks) ? parsed.tracks : [],
        playlists: Array.isArray(parsed.playlists) ? parsed.playlists : [],
        language: parsed.language === 'en' || parsed.language === 'ru' ? parsed.language : null
    };
}

function backupStatusText(trackCount, playlistCount, prefix) {
    var total = Number(trackCount || 0) + Number(playlistCount || 0);
    if (fxLanguage === 'en') {
        return (prefix || 'Cloud sync complete: ') + total + ' cards/playlists (' +
            Number(trackCount || 0) + ' collection cards, ' + Number(playlistCount || 0) + ' personal playlists).';
    }
    return (prefix || 'Облако синхронизировано: ') + total + ' записей (' +
        Number(trackCount || 0) + ' карточек коллекции, ' + Number(playlistCount || 0) + ' личных плейлистов).';
}

function flushScheduledServerBackup() {
    if (!fxServerBackupState.ready || !fxServerBackupState.pending || fxServerBackupState.saving) return;
    if (fxServerBackupState.timer) window.clearTimeout(fxServerBackupState.timer);
    fxServerBackupState.timer = window.setTimeout(function() {
        fxServerBackupState.timer = null;
        if (!fxServerBackupState.ready || !fxServerBackupState.pending || fxServerBackupState.saving) return;
        fxServerBackupState.pending = false;
        syncToBot({ silent: true, automatic: true });
    }, 350);
}

function scheduleServerBackup() {
    if (!SYNC_URL || !getServerBackupUserId()) return;
    fxServerBackupState.pending = true;
    if (fxServerBackupState.timer) window.clearTimeout(fxServerBackupState.timer);
    fxServerBackupState.timer = window.setTimeout(function() {
        fxServerBackupState.timer = null;
        flushScheduledServerBackup();
    }, 1200);
}

function syncToBot(options) {
    var opts = options || {};
    var silent = opts.silent === true;
    if (!SYNC_URL) {
        if (!silent) alert(fxLanguage === 'en' ? 'Server is not configured in config.js.' : 'Сервер не подключен в настройках (config.js)');
        return Promise.resolve(false);
    }
    var statusEl = document.getElementById('sync-status');
    var userId = getServerBackupUserId();
    if (!userId || !window.Telegram || !Telegram.WebApp.initData) {
        if (!silent && statusEl) statusEl.textContent = fxLanguage === 'en'
            ? 'Error: open the app using the bot Menu button'
            : 'Ошибка: открой через кнопку Menu в боте';
        return Promise.resolve(false);
    }
    if (fxServerBackupState.saving) {
        fxServerBackupState.pending = true;
        if (!silent && statusEl) statusEl.textContent = fxLanguage === 'en'
            ? 'A cloud save is already running.'
            : 'Сохранение в облако уже выполняется.';
        return Promise.resolve(false);
    }

    var tracksSnapshot = Array.isArray(savedTracks) ? savedTracks.slice() : [];
    var playlistsSnapshot = Array.isArray(userPlaylists) ? userPlaylists.slice() : [];
    var payload = {
        tracks: tracksSnapshot,
        playlists: playlistsSnapshot,
        language: fxLanguage
    };
    var dataStr = JSON.stringify(payload);
    fxServerBackupState.saving = true;
    if (statusEl) statusEl.textContent = fxLanguage === 'en'
        ? 'Saving and verifying cloud backup…'
        : 'Сохраняю и проверяю резервную копию…';

    return fetch(SYNC_URL + '/api/save', {
        method: 'POST',
        headers: telegramAuthHeaders({ 'Content-Type': 'application/json' }),
        body: JSON.stringify({ user_id: userId, data: dataStr })
    })
    .then(function(res) {
        if (!res.ok) throw new Error('Save HTTP ' + res.status);
        return res.json();
    })
    .then(function(res) {
        if (!res || res.status !== 'ok') throw new Error((res && res.message) || 'Server save failed');
        return fetch(SYNC_URL + '/api/get/' + userId, {
            headers: telegramAuthHeaders(),
            cache: 'no-store'
        });
    })
    .then(function(res) {
        if (!res.ok) throw new Error('Backup verification HTTP ' + res.status);
        return res.json();
    })
    .then(function(res) {
        if (!res || res.status !== 'ok' || !res.data) throw new Error('Server backup verification returned no data');
        var remote = parseServerBackupData(res.data);
        var remoteIds = Object.create(null);
        remote.tracks.forEach(function(item) {
            if (item && item.id !== undefined && item.id !== null) remoteIds[String(item.id)] = true;
        });
        var remotePlaylistIds = Object.create(null);
        remote.playlists.forEach(function(item) {
            if (item && item.id !== undefined && item.id !== null) remotePlaylistIds[String(item.id)] = true;
        });
        var missingTracks = tracksSnapshot.filter(function(item) {
            return item && item.id !== undefined && item.id !== null && !remoteIds[String(item.id)];
        });
        var missingPlaylists = playlistsSnapshot.filter(function(item) {
            return item && item.id !== undefined && item.id !== null && !remotePlaylistIds[String(item.id)];
        });
        if (missingTracks.length || missingPlaylists.length) {
            throw new Error('Server backup check failed: ' + missingTracks.length +
                ' collection records and ' + missingPlaylists.length + ' playlists missing');
        }

        fxServerBackupState.ready = true;
        fxServerBackupState.saving = false;
        var summary = backupStatusText(remote.tracks.length, remote.playlists.length,
            fxLanguage === 'en' ? 'Verified on server: ' : 'Подтверждено сервером: ');
        if (statusEl) statusEl.textContent = '✅ ' + summary;
        if (!silent) alert((fxLanguage === 'en' ? 'Success! ' : 'Успешно! ') + summary);
        flushScheduledServerBackup();
        return true;
    })
    .catch(function(error) {
        fxServerBackupState.saving = false;
        if (opts.automatic) fxServerBackupState.pending = true;
        if (statusEl) statusEl.textContent = (fxLanguage === 'en' ? '❌ Cloud sync failed: ' : '❌ Ошибка синхронизации: ') +
            String(error && error.message ? error.message : error);
        console.warn('Server backup save/verify failed:', error);
        return false;
    });
}

function syncFromBot(options) {
    var opts = options || {};
    var silent = opts.silent === true;
    if (!SYNC_URL) {
        if (!silent) alert(fxLanguage === 'en' ? 'Server is not configured in config.js.' : 'Сервер не подключен в настройках (config.js)');
        return Promise.resolve(false);
    }
    var statusEl = document.getElementById('sync-status');
    var userId = getServerBackupUserId();
    if (!userId || !window.Telegram || !Telegram.WebApp.initData) {
        if (!silent && statusEl) statusEl.textContent = fxLanguage === 'en'
            ? 'Error: open the app using the bot Menu button'
            : 'Ошибка: открой через кнопку Menu в боте';
        return Promise.resolve(false);
    }
    if (fxServerBackupState.loading) return Promise.resolve(false);
    fxServerBackupState.loading = true;
    if (!silent && statusEl) statusEl.textContent = fxLanguage === 'en'
        ? 'Loading and merging server backup…'
        : 'Загружаю и объединяю резервную копию сервера…';

    return fetch(SYNC_URL + '/api/get/' + userId, {
        headers: telegramAuthHeaders(),
        cache: 'no-store'
    })
    .then(function(res) {
        if (res.status === 404) return { status: 'empty' };
        if (!res.ok) throw new Error('HTTP ' + res.status);
        return res.json();
    })
    .then(function(res) {
        fxServerBackupState.loading = false;
        if (!res || res.status === 'empty') {
            fxServerBackupState.ready = true;
            if (!silent) {
                if (statusEl) statusEl.textContent = fxLanguage === 'en'
                    ? 'The server backup is empty.'
                    : 'На сервере пока нет резервной копии.';
                alert(fxLanguage === 'en'
                    ? 'There is no server backup yet. Local cards have not been deleted.'
                    : 'На сервере пока нет резервной копии. Локальные карточки не удалены.');
            } else if (opts.startup && (savedTracks.length || userPlaylists.length)) {
                // First launch on the server: preserve the already-existing device collection.
                scheduleServerBackup();
            }
            flushScheduledServerBackup();
            return false;
        }
        if (res.status !== 'ok' || res.data === undefined || res.data === null) {
            throw new Error((res && res.message) || 'Unsupported server backup response');
        }

        var remote = parseServerBackupData(res.data);
        savedTracks = normalizeFxSharedPersonalMediaRecords(savedTracks);
        var remoteTrackItems = normalizeFxSharedPersonalMediaRecords(remote.tracks);
        var localTrackCount = savedTracks.length;
        var localPlaylistCount = userPlaylists.length;
        var remoteTrackById = Object.create(null);
        var remotePlaylistById = Object.create(null);
        remoteTrackItems.forEach(function(item) {
            if (item && item.id !== undefined && item.id !== null) remoteTrackById[String(item.id)] = item;
        });
        remote.playlists.forEach(function(item) {
            if (item && item.id !== undefined && item.id !== null) remotePlaylistById[String(item.id)] = item;
        });
        var localHasNewerData = savedTracks.some(function(item) {
            var remoteItem = item && remoteTrackById[String(item.id)];
            return item && item.id !== undefined && (!remoteItem ||
                (Number(item.updatedAt) || 0) > (Number(remoteItem.updatedAt) || 0));
        }) || userPlaylists.some(function(item) {
            var remoteItem = item && remotePlaylistById[String(item.id)];
            return item && item.id !== undefined && (!remoteItem ||
                (Number(item.updatedAt) || 0) > (Number(remoteItem.updatedAt) || 0));
        });
        savedTracks = normalizeFxSharedPersonalMediaRecords(
            mergeRecordsById(savedTracks, remoteTrackItems)
        );
        userPlaylists = mergeRecordsById(userPlaylists, remote.playlists.filter(function(pl) {
            return pl && pl.name && pl.name !== 'undefined';
        }));
        if (remote.language) setLanguage(remote.language, true);

        try {
            localStorage.setItem('my_tg_tracks_test', JSON.stringify(savedTracks));
            localStorage.setItem('fx_playlists', JSON.stringify(userPlaylists));
        } catch (e) {}
        saveFxDeviceCache();
        writeTelegramCloudSnapshot(JSON.stringify(savedTracks), function(error) {
            if (error) console.warn('Telegram CloudStorage backup update failed:', error);
        });

        tracks = tgMediaTracks.concat(myMusic, savedTracks);
        if (typeof renderCurrentTab === 'function') renderCurrentTab();
        if (activeTab === 'home') loadHomeFollowedArtists(true);
        if (typeof renderProfile === 'function') renderProfile();

        fxServerBackupState.ready = true;
        var summary = backupStatusText(remoteTrackItems.length, remote.playlists.length,
            fxLanguage === 'en' ? 'Server backup contains ' : 'В резервной копии сервера: ');
        if (!silent) {
            if (statusEl) statusEl.textContent = '✅ ' + summary;
            alert((fxLanguage === 'en' ? 'Cloud data merged. ' : 'Данные из облака объединены. ') + summary);
        } else if (localHasNewerData || savedTracks.length > remote.tracks.length ||
                   userPlaylists.length > remote.playlists.length ||
                   localTrackCount > remote.tracks.length || localPlaylistCount > remote.playlists.length) {
            // Merge any newer records that were only present on this device back to the server.
            scheduleServerBackup();
        }
        flushScheduledServerBackup();
        return true;
    })
    .catch(function(error) {
        fxServerBackupState.loading = false;
        if (!silent && statusEl) statusEl.textContent = (fxLanguage === 'en' ? '❌ Cloud restore failed: ' : '❌ Ошибка загрузки облака: ') +
            String(error && error.message ? error.message : error);
        if (silent) console.warn('Automatic server backup restore failed:', error);
        else alert((fxLanguage === 'en' ? 'Could not load cloud backup: ' : 'Не удалось загрузить резервную копию: ') +
            String(error && error.message ? error.message : error));
        return false;
    });
}

// --- ЭКРАН ДЕТАЛЬНОЙ КАРТОЧКИ RYM ---
function renderDescriptionWithLinks(container, value) {
    if (!container) return;
    container.replaceChildren();

    var text = String(value || '');
    var pattern = /(?:https?:\/\/|www\.)[^\s<>"']+/gi;
    var punctuation = /[.,!?;:)}\]»”’]+$/;
    var cursor = 0;
    var match;

    while ((match = pattern.exec(text)) !== null) {
        var raw = match[0];
        var urlText = raw;
        var trailing = '';
        var punctuationMatch = urlText.match(punctuation);
        if (punctuationMatch) {
            trailing = punctuationMatch[0];
            urlText = urlText.slice(0, -trailing.length);
        }

        if (!urlText) continue;
        if (match.index > cursor) {
            container.appendChild(document.createTextNode(text.slice(cursor, match.index)));
        }

        var href = /^www\./i.test(urlText) ? 'https://' + urlText : urlText;
        var parsedUrl = null;
        try {
            parsedUrl = new URL(href);
        } catch (e) {}

        if (parsedUrl && (parsedUrl.protocol === 'https:' || parsedUrl.protocol === 'http:') && parsedUrl.hostname) {
            var anchor = document.createElement('a');
            anchor.href = parsedUrl.href;
            anchor.target = '_blank';
            anchor.rel = 'noopener noreferrer';
            anchor.textContent = urlText;
            anchor.style.color = 'var(--accent)';
            anchor.style.textDecoration = 'underline';
            anchor.style.overflowWrap = 'anywhere';
            anchor.addEventListener('click', function(event) { event.stopPropagation(); });
            container.appendChild(anchor);
        } else {
            container.appendChild(document.createTextNode(urlText));
        }

        if (trailing) container.appendChild(document.createTextNode(trailing));
        cursor = match.index + raw.length;
    }

    if (cursor < text.length) {
        container.appendChild(document.createTextNode(text.slice(cursor)));
    }
}

function createCollectionReleasePlatformLink(url, platformId, label) {
    var iconFiles = {
        spotify: 'spotify.svg',
        apple: 'applemusic.svg',
        bandcamp: 'bandcamp.svg',
        deezer: 'deezer.svg',
        tidal: 'tidal.svg',
        soundcloud: 'soundcloud.svg',
        youtube: 'youtube.svg',
        vk: 'vk.svg'
    };
    var anchor = document.createElement('a');
    anchor.className = 'rel-platform-link';
    anchor.href = url;
    anchor.target = '_blank';
    anchor.rel = 'noopener noreferrer';
    anchor.setAttribute('aria-label', (fxLanguage === 'en' ? 'Open ' : 'Открыть ') + label);
    anchor.title = label;

    function appendFallbackIcon() {
        var fallback = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
        fallback.setAttribute('viewBox', '0 0 24 24');
        fallback.setAttribute('width', '20');
        fallback.setAttribute('height', '20');
        fallback.setAttribute('aria-hidden', 'true');
        fallback.setAttribute('class', 'rel-platform-fallback');
        fallback.innerHTML = '<path d="M10 13a5 5 0 0 0 7.07 0l3-3a5 5 0 0 0-7.07-7.07l-1.28 1.28M14 11a5 5 0 0 0-7.07 0l-3 3A5 5 0 0 0 11 21.07l1.28-1.28" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"></path>';
        anchor.appendChild(fallback);
    }

    var iconFile = iconFiles[String(platformId || '').toLowerCase()];
    if (iconFile) {
        var icon = document.createElement('img');
        icon.className = 'rel-platform-icon';
        icon.src = 'assets/platform-icons/' + iconFile;
        icon.alt = '';
        icon.loading = 'lazy';
        icon.decoding = 'async';
        icon.onerror = function() {
            this.remove();
            appendFallbackIcon();
        };
        anchor.appendChild(icon);
    } else {
        appendFallbackIcon();
    }

    var name = document.createElement('span');
    name.className = 'rel-platform-name';
    name.textContent = label;
    anchor.appendChild(name);

    var arrow = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
    arrow.setAttribute('viewBox', '0 0 24 24');
    arrow.setAttribute('width', '14');
    arrow.setAttribute('height', '14');
    arrow.setAttribute('aria-hidden', 'true');
    arrow.setAttribute('class', 'rel-platform-arrow');
    arrow.innerHTML = '<path d="M7 17 17 7M8 7h9v9" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"></path>';
    anchor.appendChild(arrow);
    return anchor;
}

function openReleaseDetails(id) {
    var item = savedTracks.find(function(t) { return String(t.id) === String(id); });
    if (!item) return;
    currentReleaseId = id;
    if (item.catalogReleasePublicId) {
        switchTab('media', { skipMediaRefresh: true });
        fxCatalogReturnTab = 'notes';
        openFxCatalogRelease(item.catalogReleasePublicId);
        return;
    }
    if (item.catalogArtistPublicId && String(item.collectionType || '') === 'artist') {
        switchTab('media', { skipMediaRefresh: true });
        fxCatalogReturnTab = 'notes';
        openFxCatalogArtist(item.catalogArtistPublicId);
        return;
    }

    var releaseTypeLabels = {
        artist: 'Исполнитель',
        album: 'Альбом',
        single: 'Сингл',
        external_album: 'Плейлист',
        playlist: 'Плейлист',
        youtube_channel: fxLanguage === 'en' ? 'YouTube channel' : 'YouTube-канал',
        youtube_video: fxLanguage === 'en' ? 'YouTube video' : 'Видео YouTube'
    };
    var releaseTypeEl = document.getElementById('rel-type');
    if (releaseTypeEl) releaseTypeEl.textContent = releaseTypeLabels[item.collectionType || 'album'] || 'Альбом';

    document.getElementById('rel-cover').src = item.cover || defaultCover;
    document.getElementById('rel-title').textContent = cleanName(item.title);
    var isYouTubeChannel = item.collectionType === 'youtube_channel';
    var isYouTubeVideo = item.collectionType === 'youtube_video';
    document.getElementById('rel-artist').textContent = isYouTubeChannel
        ? (item.youtubeHandle || 'YouTube')
        : (isYouTubeVideo ? (item.youtubeChannelTitle || item.artist || 'YouTube') : (item.artist || 'Жанр не указан'));
    document.getElementById('rel-genre').textContent = isYouTubeChannel
        ? (item.youtubeDescription || '')
        : (isYouTubeVideo ? (item.youtubeVideoPublishedAt || '') : (item.tags || ''));
    
    var scoreEl = document.getElementById('rel-score');
    if (isYouTubeChannel) {
        scoreEl.textContent = fxLanguage === 'en' ? 'Following' : 'Отслеживается';
        scoreEl.style.color = '#ff0033';
    } else if (item.score) {
        scoreEl.textContent = '★ ' + item.score + '/10';
        scoreEl.style.color = '#f59e0b';
    } else {
        scoreEl.textContent = 'Без оценки';
        scoreEl.style.color = 'var(--text-sub)';
    }
    
    var stKey = item.status || (item.done ? 'done' : 'plan');
    var stObj = statusMap[stKey] || statusMap.plan;
    var displayStatus = getCollectionStatusPresentation(stKey, isYouTubeVideo);
    document.getElementById('rel-status').textContent = isYouTubeChannel
        ? (fxLanguage === 'en' ? 'New videos appear on Home' : 'Новые видео появляются на Главной')
        : displayStatus.label;
    document.getElementById('rel-status').style.color = isYouTubeChannel ? '#ff0033' : displayStatus.color;
    
    var reviewEl = document.getElementById('rel-review');
    var reviewWrap = document.getElementById('rel-review-wrap');
    var videoDescriptionWrap = document.getElementById('rel-video-description-wrap');
    var videoDescriptionTitle = document.getElementById('rel-video-description-title');
    var videoDescriptionEl = document.getElementById('rel-video-description');

    if (isYouTubeVideo) {
        var videoDescription = String(item.youtubeVideoDescription || item.review || '').trim();
        if (videoDescriptionTitle) videoDescriptionTitle.textContent = fxLanguage === 'en' ? 'VIDEO DESCRIPTION' : 'ОПИСАНИЕ ВИДЕО';
        if (videoDescriptionEl) {
            renderDescriptionWithLinks(videoDescriptionEl, videoDescription || (fxLanguage === 'en' ? 'No description provided.' : 'Описание отсутствует.'));
            videoDescriptionEl.style.color = videoDescription ? 'var(--text-main)' : 'var(--text-sub)';
            videoDescriptionEl.style.fontStyle = videoDescription ? 'normal' : 'italic';
        }
        if (videoDescriptionWrap) videoDescriptionWrap.style.display = 'block';
        if (reviewWrap) reviewWrap.style.display = 'none';
        reviewEl.textContent = '';
    } else {
        if (videoDescriptionWrap) videoDescriptionWrap.style.display = 'none';
        if (reviewWrap) reviewWrap.style.display = 'block';
        if (isYouTubeChannel) {
            reviewEl.textContent = fxLanguage === 'en'
                ? 'The newest public uploads from this channel are shown in the New videos section on Home.'
                : 'Последние публичные видео этого канала появляются в блоке «Новые видео» на Главной.';
            reviewEl.style.fontStyle = 'normal';
            reviewEl.style.color = 'var(--text-sub)';
        } else if (item.review) {
            reviewEl.textContent = item.review;
            reviewEl.style.fontStyle = 'normal';
            reviewEl.style.color = 'var(--text-main)';
        } else {
            reviewEl.textContent = fxLanguage === 'en' ? 'You have not written a review yet...' : 'Вы еще не написали рецензию...';
            reviewEl.style.fontStyle = 'italic';
            reviewEl.style.color = 'var(--text-sub)';
        }
    }

    var qTitle = cleanName(item.title);
    if (item.artist && qTitle.toLowerCase().includes(item.artist.toLowerCase())) {
        qTitle = qTitle.replace(new RegExp(item.artist, 'ig'), '').replace(/^- /, '').trim();
    }
    
    var query = encodeURIComponent((item.artist ? item.artist + ' ' : '') + qTitle);
    var linksContainer = document.getElementById('rel-links');
    linksContainer.innerHTML = ''; 

    var u = item.url || '';
    var isPlaylistCard = item.collectionType === 'playlist' || item.collectionType === 'external_album';
    var sourceEntries = getCollectionSourceEntries(item);
    var linksTitle = document.getElementById('rel-links-title');
    if (linksTitle) linksTitle.textContent = isYouTubeChannel
        ? (fxLanguage === 'en' ? 'YOUTUBE CHANNEL:' : 'YOUTUBE-КАНАЛ:')
        : (isYouTubeVideo
            ? (fxLanguage === 'en' ? 'YOUTUBE VIDEO:' : 'ВИДЕО YOUTUBE:')
            : (isPlaylistCard && sourceEntries.length
                ? (fxLanguage === 'en' ? 'SOURCES:' : 'ИСТОЧНИКИ:')
                : (fxLanguage === 'en' ? 'LISTEN ON:' : 'СЛУШАТЬ НА:')));

    if ((isPlaylistCard || isYouTubeChannel || isYouTubeVideo) && sourceEntries.length) {
        sourceEntries.forEach(function(entry) {
            var sourceInfo = getCollectionSourceInfo(entry.url, entry.provider);
            var label = isYouTubeChannel || isYouTubeVideo
                ? 'YouTube'
                : (sourceInfo ? sourceInfo.name : (fxLanguage === 'en' ? 'External source' : 'Внешний источник'));
            var sourceLink = createCollectionReleasePlatformLink(
                entry.url,
                sourceInfo ? sourceInfo.id : '',
                label
            );
            sourceLink.onclick = function(e) { e.stopPropagation(); };
            linksContainer.appendChild(sourceLink);
        });
    } else {
        var query = encodeURIComponent((item.artist ? item.artist + ' ' : '') + qTitle);
        var isAppleUrl = /music\.apple\.com|itunes\.apple\.com/i.test(u);
        var isSpotifyUrl = u.indexOf('spotify.com') !== -1 || u.indexOf('spotify.link') !== -1;
        var isDeezerUrl = u.indexOf('deezer.com') !== -1;
        var isMbUrl = u.indexOf('musicbrainz.org') !== -1;
        var isSoundCloudUrl = u.indexOf('soundcloud.com') !== -1;

        var mainBtn = {
            name: 'Apple Music',
            platform: 'apple',
            url: isAppleUrl ? u : (atob('aHR0cHM6Ly9tdXNpYy5hcHBsZS5jb20vcnUvc2VhcmNoP3Rlcm09') + query)
        };
        if (isSpotifyUrl) {
            mainBtn = { name: 'Spotify', platform: 'spotify', url: u };
        } else if (isDeezerUrl) {
            mainBtn = { name: 'Deezer', platform: 'deezer', url: u };
        } else if (isMbUrl) {
            mainBtn = { name: 'MusicBrainz', platform: 'other', url: u };
        } else if (isSoundCloudUrl) {
            mainBtn = { name: 'SoundCloud', platform: 'soundcloud', url: u };
        }

        var services = [
            mainBtn,
            { name: 'VK Музыка', platform: 'vk', url: atob('aHR0cHM6Ly92ay5jb20vYXVkaW8/cT0=') + query },
            { name: 'Яндекс Музыка', platform: 'yandex', url: atob('aHR0cHM6Ly9tdXNpYy55YW5kZXgucnUvc2VhcmNoP3RleHQ9') + query },
            { name: 'YouTube Music', platform: 'youtube', url: atob('aHR0cHM6Ly9tdXNpYy55b3V0dWJlLmNvbS9zZWFyY2g/cT0=') + query },
            { name: 'Spotify', platform: 'spotify', url: isSpotifyUrl ? u : (atob('aHR0cHM6Ly9vcGVuLnNwb3RpZnkuY29tL3NlYXJjaC8=') + query) },
            { name: 'SoundCloud', platform: 'soundcloud', url: isSoundCloudUrl ? u : ('https://soundcloud.com/search?q=' + query) }
        ];

        services.forEach(function(service) {
            if (!service.url) return;
            var link = createCollectionReleasePlatformLink(
                service.url,
                service.platform,
                service.name
            );
            link.onclick = function(e) { e.stopPropagation(); };
            linksContainer.appendChild(link);
        });
    }
    var actBtn = document.getElementById('rel-action-btn');
    if (actBtn) actBtn.onclick = editNoteFromDetails;document.getElementById('release-modal').classList.add('open');

    applyLanguage(fxLanguage);
}


function closeReleaseDetails() {
    document.getElementById('release-modal').classList.remove('open');
}

function editNoteFromDetails() {
    closeReleaseDetails();
    editNote(currentReleaseId);
}
document.addEventListener('click', function(event) {
    document.querySelectorAll('.card-menu.open').forEach(function(m) {
        m.classList.remove('open');
    });
    var sortMenu = document.getElementById('media-sort-menu');
    var sortControl = document.querySelector('.sort-control');
    if (sortMenu && sortControl && !sortControl.contains(event.target)) sortMenu.classList.remove('open');
});

var lastVol = 100;

function setVolume(val) {
    var v = Math.max(0, Math.min(100, Number(val)));
    if (!Number.isFinite(v)) v = 100;
    var normalized = v / 100;

    if (audio) audio.volume = normalized;

    var video = document.getElementById('tg-video');
    if (video) {
        try {
            video.volume = normalized;
            video.muted = (v === 0);
        } catch (e) {}
    }

    if (vkPlayerObj) {
        try {
            if (v === 0 && typeof vkPlayerObj.mute === 'function') {
                vkPlayerObj.mute();
            } else {
                if (typeof vkPlayerObj.unmute === 'function') vkPlayerObj.unmute();
                if (typeof vkPlayerObj.setVolume === 'function') vkPlayerObj.setVolume(normalized);
            }
        } catch (e) {}
    }

    localStorage.setItem('fx_vol', String(v));
    var slider = document.getElementById('big-vol');
    var valEl = document.getElementById('vol-val');
    var iconEl = document.getElementById('vol-icon');
    if (slider && Number(slider.value) !== v) slider.value = String(v);
    if (valEl) valEl.textContent = v + '%';
    if (iconEl) iconEl.innerHTML = v === 0
        ? '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M4 10v4h4l5 4V6l-5 4z"/><path d="m17 9 5 6m0-6-5 6"/></svg>'
        : '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M4 10v4h4l5 4V6l-5 4z"/><path d="M17 9a5 5 0 0 1 0 6M19.5 6.5a8.5 8.5 0 0 1 0 11"/></svg>';
}

function toggleVolPopup(e) {
    if (e) e.stopPropagation();
    var p = document.getElementById('vol-popup');
    if (p) p.style.display = (p.style.display === 'flex') ? 'none' : 'flex';
}

document.addEventListener('click', function() {
    var vp = document.getElementById('vol-popup');
    if (vp) vp.style.display = 'none';
});

function closeMiniPlayer() {
    pauseCurrentMediaAndRememberPosition();
    getActiveQueue().position = 0;
    getActiveQueue().isPlaying = false;
    persistDualQueues();
    audio.pause();
    audio.currentTime = 0;
    syncBtns('▶');
    if (ytBox) ytBox.style.display = 'none';
    if (ytFrame) ytFrame.src = '';
    var mp = document.getElementById('mini-player');
    if (mp) mp.classList.remove('visible');
    updateMediaSessionMetadata(null);
    updateMediaSessionPlaybackState('idle');
}

function setHapticsEnabled(enabled) {
    fxHapticsEnabled = !!enabled;
    localStorage.setItem('fx_haptics', fxHapticsEnabled ? '1' : '0');
    var on = document.getElementById('haptics-on');
    var off = document.getElementById('haptics-off');
    if (on) on.classList.toggle('active', fxHapticsEnabled);
    if (off) off.classList.toggle('active', !fxHapticsEnabled);
}

function fxHaptic(kind) {
    if (!fxHapticsEnabled) return;
    try {
        var webApp = window.Telegram && Telegram.WebApp;
        var haptic = webApp && webApp.HapticFeedback;
        if (haptic && typeof haptic.impactOccurred === 'function') {
            haptic.impactOccurred(kind === 'strong' ? 'heavy' : (kind === 'success' ? 'medium' : 'light'));
            return;
        }
    } catch (e) {}
    try {
        if (navigator && typeof navigator.vibrate === 'function') {
            navigator.vibrate(kind === 'strong' ? 24 : (kind === 'success' ? 16 : 10));
        }
    } catch (e) {}
}

function setVolumeButtonVisible(show) {
    show = !!show;
    try { localStorage.setItem('fx_show_volume_button', show ? '1' : '0'); } catch (e) {}
    var button = document.getElementById('vol-icon');
    if (button) button.style.display = show ? 'inline-flex' : 'none';
    var on = document.getElementById('vol-btn-on');
    var off = document.getElementById('vol-btn-off');
    if (on) on.classList.toggle('active', show);
    if (off) off.classList.toggle('active', !show);
}

function setMiniClose(show) {
    localStorage.setItem('fx_mini_close', show ? '1' : '0');
    var btn = document.getElementById('mini-close-btn');
    if (btn) btn.style.display = show ? 'inline-block' : 'none';
    var bOn = document.getElementById('mc-on');
    var bOff = document.getElementById('mc-off');
    if (bOn) bOn.classList.toggle('active', show);
    if (bOff) bOff.classList.toggle('active', !show);
}

function setTrackInfoVisible(show) {
    fxShowTrackInfo = !!show;
    try { localStorage.setItem('fx_show_track_info', fxShowTrackInfo ? '1' : '0'); } catch (e) {}
    var on = document.getElementById('track-info-on');
    var off = document.getElementById('track-info-off');
    if (on) on.classList.toggle('active', fxShowTrackInfo);
    if (off) off.classList.toggle('active', !fxShowTrackInfo);

    var track = currentList && currentList.length ? currentList[idx] : null;
    updateMediaSessionMetadata(fxShowTrackInfo ? track : null);
}

var tgMediaTracks = [];
var tgPlaylistMediaTracks = [];
var tgCoverCache = JSON.parse(localStorage.getItem('fx_tg_covers') || '{}');
function mapTelegramMediaItem(it) {
    return {
        id: it.id,
        type: it.type,
        title: it.title,
        artist: it.artist,
        duration: Number(it.duration || it.duration_seconds) || null,
        pl: 'all',
        url: it.stream_url,
        file_id: it.file_id || null,
        cover: it.cover_small || it.cover || defaultCover,
        cover_small: it.cover_small || it.cover || defaultCover,
        cover_large: it.cover_large || null,
        cover_source: it.cover_source || '',
        catalogTrackId: it.catalog_track_public_id || null,
        catalogArtistPublicId: it.catalog_artist_public_id || null,
        catalogReleasePublicId: it.catalog_release_public_id || null
    };
}
function loadTgMedia(forceRefresh) {
    var webApp = (window.Telegram && Telegram.WebApp) ? Telegram.WebApp : null;
    var uid = (webApp && webApp.initDataUnsafe && webApp.initDataUnsafe.user)
        ? webApp.initDataUnsafe.user.id : null;
    if (!uid || !webApp || !webApp.initData || tgMediaLoadInFlight) return;
    if (!forceRefresh && Date.now() - tgMediaLastLoadedAt < 5000) return;

    tgMediaLoadInFlight = true;
    fetch((SYNC_URL || 'https://cute1world.pythonanywhere.com') + '/api/tg_media/' + encodeURIComponent(uid), {
        headers: telegramAuthHeaders(),
        cache: 'no-store'
    })
        .then(function(r) {
            if (!r.ok) throw new Error('HTTP ' + r.status);
            return r.json();
        })
        .then(function(res) {
            if (res.status === 'ok' && res.items) {
                tgMediaTracks = res.items.map(mapTelegramMediaItem);
                tgPlaylistMediaTracks = Array.isArray(res.playlist_items)
                    ? res.playlist_items.map(mapTelegramMediaItem) : [];
                tgMediaLastLoadedAt = Date.now();
                refreshQueuedTelegramLinks();
                restoreLocalQueuePlayerUI();
                tracks = tgMediaTracks.concat(myMusic, savedTracks);
                if (typeof refreshCurrentMediaView === 'function') {
                    refreshCurrentMediaView(true);
                }
                if (activeTab === 'account') renderProfile();
            }
        })
        .catch(function() { restoreLocalQueuePlayerUI(); })
        .then(function() { tgMediaLoadInFlight = false; });
}
var tgVidEl = document.getElementById('tg-video');
if (tgVidEl) {
    tgVidEl.addEventListener('ended', function() {
        if (window._fxPlaybackQueueSlot !== activeQueueSlot) return;
        setTimeout(function() {
            if (repeatMode === 2) { playQueueTrack(idx, { resume: false }); } else { nextTrack(); }
        }, 150);
    });
}

// --- ПРОСМОТР ОБЛОЖЕК ---
function openImageViewer(src) {
    // Если картинки нет или это стандартная заглушка (по желанию), можно не открывать
    if (!src) return; 
    
    var viewer = document.getElementById('image-viewer');
    var img = document.getElementById('viewer-img');
    
    img.src = src;
    viewer.classList.add('open');
}

function closeImageViewer() {
    var viewer = document.getElementById('image-viewer');
    viewer.classList.remove('open');
    
    // Очищаем ссылку, чтобы не грузить память
    setTimeout(function() {
        document.getElementById('viewer-img').src = '';
    }, 200);
}

// --- ОЧЕРЕДЬ ВОСПРОИЗВЕДЕНИЯ ---
function ensureQueueTabs() {
    var modal = document.getElementById('queue-modal');
    var list = document.getElementById('queue-list');
    if (!modal || !list) return;

    var tabs = document.getElementById('dual-queue-tabs');
    if (!tabs) {
        tabs = document.createElement('div');
        tabs.id = 'dual-queue-tabs';
        tabs.style.cssText = 'display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px;width:100%;max-width:100%;min-width:0;box-sizing:border-box;margin:0 0 12px;';
        modal.insertBefore(tabs, list);
    }

    [0, 1].forEach(function(slot) {
        var card = document.getElementById('dual-queue-card-' + slot);
        if (!card) {
            card = document.createElement('div');
            card.id = 'dual-queue-card-' + slot;
            card.style.cssText = 'position:relative;min-width:0;max-width:100%;overflow:hidden;box-sizing:border-box;border:1px solid var(--border);border-radius:14px;background:var(--bg-card);';

            var button = document.createElement('button');
            button.type = 'button';
            button.id = 'dual-queue-tab-' + slot;
            button.style.cssText = 'display:block;width:100%;min-width:0;max-width:100%;box-sizing:border-box;border:0;border-radius:13px;padding:10px 38px 10px 11px;background:transparent;color:var(--text-main);font:inherit;text-align:left;overflow:hidden;';
            button.onclick = function() { switchQueueSlot(slot); };

            var title = document.createElement('div');
            title.className = 'dual-queue-card-title';
            title.style.cssText = 'font-weight:700;font-size:13px;line-height:1.25;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;';

            var subtitle = document.createElement('div');
            subtitle.className = 'dual-queue-card-subtitle';
            subtitle.style.cssText = 'font-size:11px;color:var(--text-sub);margin-top:4px;line-height:1.3;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;';

            button.appendChild(title);
            button.appendChild(subtitle);

            var clearButton = document.createElement('button');
            clearButton.type = 'button';
            clearButton.id = 'dual-queue-clear-' + slot;
            clearButton.setAttribute('aria-label', 'Очистить очередь ' + (slot + 1));
            clearButton.title = 'Очистить очередь';
            clearButton.style.cssText = 'position:absolute;right:5px;top:50%;transform:translateY(-50%);width:29px;height:29px;padding:0;border:0;border-radius:9px;background:rgba(127,127,127,0.12);color:var(--text-sub);font-size:15px;line-height:29px;cursor:pointer;';
            clearButton.textContent = '🗑';
            clearButton.onclick = function(e) {
                e.preventDefault();
                e.stopPropagation();
                clearQueueSlot(slot);
            };

            card.appendChild(button);
            card.appendChild(clearButton);
            tabs.appendChild(card);
        }
    });
    updateQueueTabsDisplay();
}

function updateQueueTabsDisplay() {
    [0, 1].forEach(function(slot) {
        var q = queueSlots[slot];
        var card = document.getElementById('dual-queue-card-' + slot);
        var button = document.getElementById('dual-queue-tab-' + slot);
        var clearButton = document.getElementById('dual-queue-clear-' + slot);
        if (!q || !card || !button) return;

        var active = slot === activeQueueSlot;
        var current = q.tracks[q.index];
        var title = button.querySelector('.dual-queue-card-title');
        var subtitle = button.querySelector('.dual-queue-card-subtitle');
        var stateLabel = fxLanguage === 'en' ? 'Paused' : 'На паузе';
        if (active) {
            if (q.playbackState === 'playing') stateLabel = fxLanguage === 'en' ? 'Now playing' : 'Сейчас играет';
            else if (q.playbackState === 'loading') stateLabel = fxLanguage === 'en' ? 'Loading' : 'Загружается';
            else if (q.playbackState === 'buffering') stateLabel = fxLanguage === 'en' ? 'Buffering' : 'Буферизация';
            else if (q.playbackState === 'error') stateLabel = fxLanguage === 'en' ? 'Playback error' : 'Ошибка загрузки';
            else if (q.tracks.length) stateLabel = fxLanguage === 'en' ? 'Active · paused' : 'Активна · пауза';
            else stateLabel = fxLanguage === 'en' ? 'Active · empty' : 'Активная · пустая';
        }
        if (title) title.textContent = (fxLanguage === 'en' ? 'Queue ' : 'Очередь ') + (slot + 1) + (active ? ' ●' : '');
        if (subtitle) subtitle.textContent = current ? stateLabel + ': ' + cleanName(current.title) : (q.tracks.length ? stateLabel : (fxLanguage === 'en' ? 'Empty queue' : 'Пустая очередь'));

        card.style.borderColor = active ? 'var(--accent)' : 'var(--border)';
        card.style.background = active ? 'var(--bg-card)' : 'var(--bg-body)';
        if (clearButton) {
            clearButton.disabled = !q.tracks.length;
            clearButton.style.opacity = q.tracks.length ? '1' : '0.35';
            clearButton.style.cursor = q.tracks.length ? 'pointer' : 'default';
        }
    });
}
function openQueue() {
    ensureQueueTabs();
    document.getElementById('queue-modal').classList.add('open');
    syncTelegramPlayerBackButton();
    renderQueueList();
}

function closeQueue() {
    document.getElementById('queue-modal').classList.remove('open');
    syncTelegramPlayerBackButton();
}

function formatDuration(seconds) {
    if (!seconds || isNaN(seconds)) return '';
    if (seconds < 60) return Math.round(seconds) + (fxLanguage === 'en' ? ' sec' : ' сек.');
    var hours = Math.floor(seconds / 3600);
    var minutes = Math.floor((seconds % 3600) / 60);
    if (hours > 0) return fxLanguage === 'en' ? hours + ' hr ' + minutes + ' min' : hours + ' ч. ' + minutes + ' мин.';
    return fxLanguage === 'en' ? minutes + ' min' : minutes + ' мин.';
}

function renderQueueList() {
    var box = document.getElementById('queue-list');
    var stats = document.getElementById('queue-stats');
    if (!box || !stats) return;

    ensureQueueTabs();
    syncActiveQueueAliases();
    updateQueueTabsDisplay();
    box.innerHTML = '';
    box.style.cssText += ';display:flex;flex-direction:column;gap:7px;width:100%;max-width:100%;min-width:0;box-sizing:border-box;overflow-x:hidden;overflow-y:auto;';

    var title = document.querySelector('#queue-modal h2');
    if (title) title.innerText = (fxLanguage === 'en' ? 'Queue ' : 'Очередь ') + (activeQueueSlot + 1);

    var queueShuffleActive = !!getActiveQueue().shuffleOn;
    var shuffleButton = document.getElementById('btn-shuffle');
    if (shuffleButton) shuffleButton.classList.toggle('active', queueShuffleActive);
    var mediaShuffleButton = document.getElementById('media-shuffle-btn');
    if (mediaShuffleButton) mediaShuffleButton.classList.toggle('active', queueShuffleActive);

    if (!currentList || !currentList.length) {
        box.innerHTML = fxLanguage === 'en'
            ? '<div style="text-align:center;color:var(--text-sub);margin-top:40px;font-size:14px;padding:0 12px;">Queue is empty.<br>Choose a track or playlist in Media.</div>'
            : '<div style="text-align:center;color:var(--text-sub);margin-top:40px;font-size:14px;padding:0 12px;">Очередь пуста.<br>Выберите трек или плейлист в разделе «Медиа».</div>';
        stats.innerText = fxLanguage === 'en' ? '0 tracks' : '0 треков';
        return;
    }

    var visibleQueue = currentList.slice(idx);
    var totalDuration = 0;
    var knownCount = 0;
    visibleQueue.forEach(function(track) {
        if (track.duration && !isNaN(track.duration)) {
            totalDuration += track.duration;
            knownCount++;
        }
    });

    var timeStr = '';
    if (knownCount === visibleQueue.length) timeStr = ' • ' + formatDuration(totalDuration);
    else if (knownCount > 0) timeStr = ' • ~' + formatDuration((totalDuration / knownCount) * visibleQueue.length);
    else timeStr = fxLanguage === 'en' ? ' • Time unknown' : ' • Время неизвестно';

    stats.innerText = fxLanguage === 'en'
        ? (queueShuffleActive ? '🔀 Shuffled • ' : '') + 'In queue: ' + visibleQueue.length + (visibleQueue.length === 1 ? ' track' : ' tracks') + timeStr
        : (queueShuffleActive ? '🔀 Перемешано • ' : '') + 'В очереди: ' + visibleQueue.length + ' трек(ов)' + timeStr;
    var repeatButton = document.getElementById('btn-repeat');
    if (repeatButton) {
        repeatButton.innerText = (repeatMode === 2) ? '🔂' : '🔁';
        repeatButton.classList.toggle('active', repeatMode > 0);
    }

    var limit = Math.min(visibleQueue.length, 101);
    for (var i = 0; i < limit; i++) {
        (function(visibleIndex) {
            var index = idx + visibleIndex;
            var track = currentList[index];
            var isCurrent = index === idx;

            var row = document.createElement('div');
            row.style.cssText = 'display:flex;flex:0 0 auto;align-items:center;gap:11px;width:100%;min-width:0;min-height:62px;box-sizing:border-box;padding:9px 10px;margin:0;border:1px solid var(--border);border-radius:12px;cursor:pointer;overflow:hidden;background:' + (isCurrent ? 'rgba(255,255,255,0.08)' : 'var(--bg-card)') + ';';

            var number = document.createElement('span');
            number.textContent = String(visibleIndex + 1);
            number.style.cssText = 'flex:0 0 20px;width:20px;font-size:13px;color:' + (isCurrent ? 'var(--accent)' : 'var(--text-sub)') + ';text-align:center;';

            var image = document.createElement('img');
            image.src = track.cover_small || track.cover || defaultCover;
            image.loading = 'lazy';
            image.style.cssText = 'flex:0 0 40px;width:40px;height:40px;border-radius:7px;object-fit:cover;';

            var info = document.createElement('div');
            info.style.cssText = 'flex:1 1 auto;min-width:0;max-width:100%;overflow:hidden;';

            var trackDuration = (track.duration && !isNaN(track.duration)) ? ' • ' + formatDuration(track.duration) : '';
            var name = document.createElement('div');
            name.textContent = cleanName(track.title);
            name.style.cssText = 'font-size:14px;font-weight:600;line-height:1.35;color:' + (isCurrent ? 'var(--accent)' : 'var(--text-main)') + ';white-space:nowrap;overflow:hidden;text-overflow:ellipsis;max-width:100%;';
            var artist = document.createElement('div');
            artist.textContent = (track.artist || (fxLanguage === 'en' ? 'Artist' : 'Исполнитель')) + trackDuration;
            artist.style.cssText = 'font-size:12px;line-height:1.3;margin-top:3px;color:var(--text-sub);white-space:nowrap;overflow:hidden;text-overflow:ellipsis;max-width:100%;';
            info.appendChild(name);
            info.appendChild(artist);

            var deleteButton = document.createElement('button');
            deleteButton.type = 'button';
            deleteButton.textContent = '✕';
            deleteButton.setAttribute('aria-label', fxLanguage === 'en' ? 'Remove track from queue' : 'Удалить трек из очереди');
            deleteButton.style.cssText = 'flex:0 0 34px;width:34px;background:none;border:0;color:var(--text-sub);font-size:17px;padding:6px;cursor:pointer;';
            deleteButton.onclick = function(e) {
                e.preventDefault();
                e.stopPropagation();
                askDeleteFromQueue(index);
            };

            row.appendChild(number);
            row.appendChild(image);
            row.appendChild(info);
            row.appendChild(deleteButton);
            row.onclick = function() {
                playQueueTrack(index, { resume: false });
                closeQueue();
            };
            box.appendChild(row);
        })(i);
    }

    if (visibleQueue.length > 101) {
        var more = document.createElement('div');
        more.style.cssText = 'text-align:center;padding:15px;font-size:12px;color:var(--text-sub);';
        more.innerText = fxLanguage === 'en'
            ? 'Showing current and next 100 tracks (total upcoming: ' + visibleQueue.length + ')'
            : 'Показаны текущий и следующие 100 треков (всего впереди ' + visibleQueue.length + ')';
        box.appendChild(more);
    }
}
function clearQueueSlot(slot) {
    var target = (slot === 1) ? 1 : 0;
    var q = queueSlots[target];
    if (!q || !q.tracks.length) return;

    var message = fxLanguage === 'en'
        ? 'Clear queue ' + (target + 1) + '? All ' + q.tracks.length + ' tracks will be removed from this queue only. Your library and playlists will stay unchanged.'
        : 'Очистить очередь ' + (target + 1) + '? Все ' + q.tracks.length + ' композиций будут удалены только из этой очереди. Библиотека и плейлисты останутся без изменений.';
    confirmQueueReplace(message, function() {
        q.tracks = [];
        q.index = 0;
        q.position = 0;
        q.repeatMode = 0;
        q.shuffleOn = false;
        q.insertCursor = 1;
        q.source = '';
        q.isPlaying = false;
        q.playbackState = 'idle';

        if (target === activeQueueSlot) {
            fxPlaybackSession = null;
            window._fxPlaybackSession = null;
            if (fxNextPreflightController) {
                try { fxNextPreflightController.abort(); } catch (e) {}
                fxNextPreflightController = null;
            }
            if (fxNextPreflightTimer) {
                clearTimeout(fxNextPreflightTimer);
                fxNextPreflightTimer = null;
            }
            try { audio.pause(); audio.removeAttribute('src'); audio.load(); } catch (e) {}
            var video = document.getElementById('tg-video');
            if (video) { try { video.pause(); video.removeAttribute('src'); video.load(); } catch (e) {} }
            if (ytBox) ytBox.style.display = 'none';
            if (ytFrame) ytFrame.src = '';
            var videoBox = document.getElementById('tg-vid-box');
            if (videoBox) videoBox.style.display = 'none';
            var mini = document.getElementById('mini-player');
            if (mini) mini.classList.remove('visible');
            closeFull();
            window._fxPlaybackKind = null;
            syncBtns('▶');
        }

        syncActiveQueueAliases();
        persistDualQueues();
        renderQueueList();
        renderMediaList();
    });
}

// --- УДАЛЕНИЕ ИЗ ОЧЕРЕДИ ---
function askDeleteFromQueue(index) {
    var track = currentList[index];
    if (!track) return;

    // Используем существующее окно подтверждения
    document.getElementById('confirm-text').textContent = fxLanguage === 'en'
        ? 'Remove “' + cleanName(track.title) + '” from the queue?'
        : 'Удалить «' + cleanName(track.title) + '» из очереди?';
    document.getElementById('confirm-modal').style.display = 'flex';

    // Привязываем действие к кнопке "Удалить" в модалке
    document.getElementById('confirm-ok-btn').onclick = function() {
        removeFromQueue(index);
        closeConfirmModal();
    };
}

function removeFromQueue(index) {
    syncActiveQueueAliases();
    var q = getActiveQueue();
    if (index < 0 || index >= q.tracks.length) return;
    q.tracks.splice(index, 1);
    if (index < q.index) {
        q.index--;
    } else if (index === q.index) {
        if (!q.tracks.length) {
            q.index = 0;
            q.position = 0;
            q.isPlaying = false;
            audio.pause();
            var video = document.getElementById('tg-video');
            if (video) video.pause();
            closeMiniPlayer();
            closeQueue();
        } else {
            if (q.index >= q.tracks.length) q.index = q.tracks.length - 1;
            q.position = 0;
            syncActiveQueueAliases();
            playQueueTrack(q.index, { resume: false });
        }
    }
    q.insertCursor = Math.max(q.index + 1, q.insertCursor - (index < q.insertCursor ? 1 : 0));
    syncActiveQueueAliases();
    persistDualQueues();
    renderQueueList();
}

// --- СВАЙПЫ ---
var touchStartX = 0;
var touchEndX = 0;

function handleSwipe(elementId, onSwipeLeft, onSwipeRight) {
    var el = document.getElementById(elementId);
    if (!el) return;
    
    el.addEventListener('touchstart', function(e) {
        // Игнорируем свайп, если пользователь трогает ползунок перемотки
        if (e.target.type === 'range') return;
        touchStartX = e.changedTouches[0].screenX;
    }, {passive: true});

    el.addEventListener('touchend', function(e) {
        if (e.target.type === 'range') return;
        touchEndX = e.changedTouches[0].screenX;
        var diff = touchStartX - touchEndX;
        
        // Свайп влево (открыть)
        if (diff > 60 && typeof onSwipeLeft === 'function') onSwipeLeft();
        // Свайп вправо (закрыть)
        if (diff < -60 && typeof onSwipeRight === 'function') onSwipeRight();
    }, {passive: true});
}

// Подключаем свайпы в init() или в конце файла:
setTimeout(function() {
    handleSwipe('full-player', openQueue, null); // На плеере свайп влево открывает очередь
    handleSwipe('queue-modal', null, closeQueue); // На очереди свайп вправо закрывает её
}, 1000);

function isTrackInAnyPersonalPlaylist(track) {
    var key = trackIdentity(track);
    if (!key) return false;
    return (Array.isArray(userPlaylists) ? userPlaylists : []).some(function(playlist) {
        return Array.isArray(playlist.tracks) && playlist.tracks.some(function(item) {
            return trackIdentity(item) === key;
        });
    });
}

// Remove one exact item from the user's library. Telegram duplicates are
// identified by their database row ID, not by title/artist.
function deleteTelegramMediaOnServer(track) {
    if (!track || (track.type !== 'tg_audio' && track.type !== 'tg_video')) return Promise.resolve();
    if (track.id === undefined || track.id === null) {
        return Promise.reject(new Error('У записи Telegram нет ID. Обнови медиатеку и попробуй ещё раз.'));
    }
    var webApp = (window.Telegram && Telegram.WebApp) ? Telegram.WebApp : null;
    var uid = webApp && webApp.initDataUnsafe && webApp.initDataUnsafe.user
        ? webApp.initDataUnsafe.user.id : null;
    if (!uid || !webApp.initData) {
        return Promise.reject(new Error('Открой FX через Telegram, чтобы удалить файл из облачной медиатеки.'));
    }
    var base = (SYNC_URL || 'https://cute1world.pythonanywhere.com').replace(/\/$/, '');
    return fetch(base + '/api/tg_media/' + encodeURIComponent(uid) + '/' + encodeURIComponent(track.id), {
        method: 'DELETE',
        headers: telegramAuthHeaders()
    }).then(function(response) {
        return response.json().catch(function() { return {}; }).then(function(data) {
            if (!response.ok) throw new Error(data.message || ('HTTP ' + response.status));
            return data;
        });
    });
}

function hideTelegramMediaFromLibraryOnServer(track) {
    if (!track || (track.type !== 'tg_audio' && track.type !== 'tg_video')) return Promise.resolve();
    if (track.id === undefined || track.id === null) {
        return Promise.reject(new Error('У записи Telegram нет ID. Обнови медиатеку и попробуй ещё раз.'));
    }
    var webApp = (window.Telegram && Telegram.WebApp) ? Telegram.WebApp : null;
    var uid = webApp && webApp.initDataUnsafe && webApp.initDataUnsafe.user
        ? webApp.initDataUnsafe.user.id : null;
    if (!uid || !webApp.initData) {
        return Promise.reject(new Error('Открой FX через Telegram, чтобы убрать файл из медиатеки.'));
    }
    var base = (SYNC_URL || 'https://cute1world.pythonanywhere.com').replace(/\/$/, '');
    return fetch(base + '/api/tg_media/' + encodeURIComponent(uid) + '/' + encodeURIComponent(track.id) + '/hide', {
        method: 'POST',
        headers: telegramAuthHeaders()
    }).then(function(response) {
        return response.json().catch(function() { return {}; }).then(function(data) {
            if (!response.ok) throw new Error(data.message || ('HTTP ' + response.status));
            return data;
        });
    });
}

function removeTrackFromLibraryLocal(track) {
    var key = trackIdentity(track);
    if (!key) return;
    var activeWasDeleted = currentList[idx] && trackIdentity(currentList[idx]) === key;
    var savedBefore = savedTracks.length;

    tgMediaTracks = (tgMediaTracks || []).filter(function(item) { return trackIdentity(item) !== key; });
    savedTracks = savedTracks.filter(function(item) { return trackIdentity(item) !== key; });
    if (savedTracks.length !== savedBefore) {
        saveCloudTracks();
        scheduleServerBackup();
    }
    if (Array.isArray(myMusic)) myMusic = myMusic.filter(function(item) { return trackIdentity(item) !== key; });
    if (typeof localSessionTracks !== 'undefined' && Array.isArray(localSessionTracks)) {
        localSessionTracks = localSessionTracks.filter(function(item) { return trackIdentity(item) !== key; });
    }

    // Remove this exact media source from recent history and personal playlists.
    // Recent-history entries may not retain the DB ID, so prefer the exact
    // stream URL (with metadata fallback for old entries that have no URL).
    var recentBefore = recentTracks.length;
    recentTracks = recentTracks.filter(function(item) {
        if (track.url && item.url) return String(item.url) !== String(track.url);
        return !(cleanName(item.title || '').toLowerCase() === cleanName(track.title || '').toLowerCase() &&
            String(item.artist || '').toLowerCase() === String(track.artist || '').toLowerCase());
    });
    if (recentTracks.length !== recentBefore) {
        try { localStorage.setItem('fx_recent', JSON.stringify(recentTracks)); } catch (e) {}
    }

    // Playlist entries are independent: removing a source from Media must not
    // remove the user's separately saved playlist copies.
    queueSlots.forEach(function(q) {
        var oldCurrentKey = trackIdentity(q.tracks[q.index]);
        var oldIndex = q.index;
        var removedAt = q.tracks.findIndex(function(item) { return trackIdentity(item) === key; });
        if (removedAt < 0) return;
        q.tracks = q.tracks.filter(function(item) { return trackIdentity(item) !== key; });
        if (oldCurrentKey === key) {
            q.index = Math.min(removedAt, Math.max(0, q.tracks.length - 1));
            q.position = 0;
        } else {
            var nextCurrentIndex = q.tracks.findIndex(function(item) { return trackIdentity(item) === oldCurrentKey; });
            q.index = nextCurrentIndex >= 0 ? nextCurrentIndex : Math.min(oldIndex, Math.max(0, q.tracks.length - 1));
        }
        if (removedAt < (Number(q.insertCursor) || 0)) q.insertCursor = Math.max(0, (Number(q.insertCursor) || 0) - 1);
        q.insertCursor = Math.max(q.index + 1, Math.min(q.insertCursor || q.index + 1, q.tracks.length));
    });

    syncActiveQueueAliases();
    tracks = (typeof tgMediaTracks !== 'undefined' ? tgMediaTracks : []).concat(myMusic, savedTracks);
    if (Array.isArray(browseList)) {
        browseList = browseList.filter(function(item) { return trackIdentity(item) !== key; });
    }
    refreshCurrentMediaView(true);
    if (typeof renderNotesList === 'function') renderNotesList();
    persistDualQueues();

    if (activeWasDeleted) {
        if (currentList.length) {
            playQueueTrack(Math.min(idx, currentList.length - 1), { resume: false });
        } else {
            closeMiniPlayer();
            closeFull();
            updateMediaSessionMetadata(null);
            updateMediaSessionPlaybackState('idle');
        }
    }
    renderQueueList();
}

function deleteTrackFromLibrary(track) {
    var keepInPlaylist = isTrackInAnyPersonalPlaylist(track);
    var preserveTelegramSource = keepInPlaylist &&
        (track.type === 'tg_audio' || track.type === 'tg_video');
    var serverAction = preserveTelegramSource
        ? hideTelegramMediaFromLibraryOnServer(track)
        : deleteTelegramMediaOnServer(track);

    return serverAction.then(function() {
        if (preserveTelegramSource) {
            var key = trackIdentity(track);
            var exists = (tgPlaylistMediaTracks || []).some(function(item) { return trackIdentity(item) === key; });
            if (!exists) tgPlaylistMediaTracks.push(Object.assign({}, track));
        }
        removeTrackFromLibraryLocal(track);
        return true;
    });
}

// --- УДАЛЕНИЕ ТРЕКА ИЗ ЛИЧНОГО МЕДИА С ПОДТВЕРЖДЕНИЕМ ---
function confirmRemoveTrackFromLibrary(track) {
    if (!track) return;
    if (track.type === 'fx_incoming') {
        openSelectPlaylistModal(track);
        return;
    }
    fxHaptic('strong');

    document.getElementById('confirm-text').textContent = isTrackInAnyPersonalPlaylist(track)
        ? 'Точно убрать «' + cleanName(track.title) + '» из «Моего Медиа»? В плейлистах трек останется.'
        : 'Точно убрать «' + cleanName(track.title) + '» из «Моего Медиа»?';
    document.getElementById('confirm-modal').style.display = 'flex';
    var confirmButton = document.getElementById('confirm-ok-btn');
    confirmButton.disabled = false;
    confirmButton.textContent = 'Удалить';

    confirmButton.onclick = function() {
        confirmButton.disabled = true;
        confirmButton.textContent = 'Удаляем…';
        deleteTrackFromLibrary(track).then(function() {
            closeConfirmModal();
        }).catch(function(error) {
            confirmButton.disabled = false;
            confirmButton.textContent = 'Удалить';
            alert('Не удалось удалить трек: ' + error.message);
        });
    };
}

// Keep the existing queue/menu delete action on the same confirmation flow.
function deleteCurrentTrack() {
    confirmRemoveTrackFromLibrary(currentList && currentList[idx]);
}

// --- ЛОГИКА ШТОРКИ ДЕЙСТВИЙ ---
var currentActionTrack = null;
var currentActionSourceList = [];
var currentActionSourceIndex = -1;
var currentActionPlaylistId = null;
var currentActionSourceName = '';

function ensureTrackQueueActionButtons() {
    var panel = document.querySelector('#track-actions-modal .modal-card');
    if (!panel) return;

    // На случай, если в DOM осталась старая динамически созданная кнопка.
    var obsoletePlayNow = document.getElementById('ta-play-now');
    if (obsoletePlayNow) obsoletePlayNow.remove();

    if (document.getElementById('ta-queue-actions')) return;

    var firstAction = panel.querySelector('button[onclick="taAddToPlaylist()"]');
    var group = document.createElement('div');
    group.id = 'ta-queue-actions';
    group.style.cssText = 'margin-bottom:10px;padding-bottom:10px;border-bottom:1px solid var(--border);';

    // «Воспроизвести сейчас» удалено из всех модальных меню.
    [
        ['ta-add-next', '＋', 'Добавить следующим', 'taAddNext()'],
        ['ta-second-queue', 'Ⅱ', 'Запустить во второй очереди', 'taStartOtherQueue()']
    ].forEach(function(item) {
        var button = document.createElement('button');
        button.type = 'button';
        button.id = item[0];
        button.className = 'modal-action-btn';
        button.innerHTML = '<span style="font-size:18px;margin-right:12px;color:var(--text-sub);">' + item[1] + '</span>' + item[2];
        button.setAttribute('onclick', item[3]);
        group.appendChild(button);
    });

    if (firstAction) panel.insertBefore(group, firstAction);
    else panel.insertBefore(group, panel.firstChild);
}

function openTrackActions(track, sourceList, sourceIndex, context) {
    context = context || {};
    currentActionTrack = track;
    currentActionSourceList = Array.isArray(sourceList) ? sourceList.slice() : browseList.slice();
    currentActionSourceIndex = (typeof sourceIndex === 'number' && sourceIndex >= 0) ? sourceIndex : currentActionSourceList.findIndex(function(x) { return trackIdentity(x) === trackIdentity(track); });
    currentActionPlaylistId = (context.playlistId !== undefined && context.playlistId !== null) ? context.playlistId : null;
    currentActionSourceName = context.sourceName || '';

    document.getElementById('ta-cover').src = track.cover || defaultCover;
    document.getElementById('ta-title').textContent = cleanName(track.title);
    document.getElementById('ta-artist').textContent = track.artist || 'Исполнитель';
    var artistAction = document.getElementById('ta-go-artist');
    var releaseAction = document.getElementById('ta-go-release');
    if (artistAction) artistAction.disabled = !(
        track.catalogArtistPublicId || String(track.artist || '').trim()
    );
    if (releaseAction) releaseAction.disabled = !track.catalogReleasePublicId;

    var renameAction = document.getElementById('ta-rename-track');
    var renameEditor = document.getElementById('ta-rename-editor');
    if (renameAction) {
        renameAction.style.display = track && track.type === 'tg_audio' &&
            Number.isFinite(Number(track.id)) && Number(track.id) > 0 ? '' : 'none';
    }
    if (renameEditor) renameEditor.style.display = 'none';
    var renameStatus = document.getElementById('ta-rename-status');
    if (renameStatus) renameStatus.textContent = '';

    var deleteLabel = document.getElementById('ta-delete-track-label');
    var deleteAction = deleteLabel ? deleteLabel.closest('button') : null;
    if (deleteLabel) {
        deleteLabel.textContent = currentActionPlaylistId !== null ? 'Удалить из плейлиста' : 'Удалить трек';
    }
    // The full player already has its dedicated remove control (the X),
    // so do not show a second destructive action in its three-dot sheet.
    if (deleteAction) deleteAction.style.display = context.isCurrentTrack ? 'none' : '';

    ensureTrackQueueActionButtons();
    var addNextButton = document.getElementById('ta-add-next');
if (addNextButton) {
    addNextButton.style.display = context.isCurrentTrack ? 'none' : '';
}
    var actionModal = document.getElementById('track-actions-modal');
    var cancelButton = actionModal.querySelector('button[onclick="closeTrackActions()"]');
    if (cancelButton) cancelButton.style.display = 'none';
    actionModal.onclick = function(e) { if (e.target === actionModal) closeTrackActions(); };
    actionModal.style.display = 'flex';

    applyLanguage(fxLanguage);
}

function taStartRenameTrack() {
    var track = currentActionTrack;
    var editor = document.getElementById('ta-rename-editor');
    var titleInput = document.getElementById('ta-rename-title');
    var artistInput = document.getElementById('ta-rename-artist');
    var status = document.getElementById('ta-rename-status');
    if (!track || track.type !== 'tg_audio' || !editor || !titleInput || !artistInput) return;

    titleInput.value = String(track.title || '');
    artistInput.value = String(track.artist || '');
    if (status) status.textContent = '';
    editor.style.display = 'block';
    titleInput.focus();
}

function taCancelRenameTrack() {
    var editor = document.getElementById('ta-rename-editor');
    if (editor) editor.style.display = 'none';
    var status = document.getElementById('ta-rename-status');
    if (status) status.textContent = '';
}

function taSaveRenameTrack() {
    var track = currentActionTrack;
    var saveButton = document.getElementById('ta-rename-save');
    var status = document.getElementById('ta-rename-status');
    var titleInput = document.getElementById('ta-rename-title');
    var artistInput = document.getElementById('ta-rename-artist');
    var webApp = window.Telegram && Telegram.WebApp;
    var userId = webApp && webApp.initDataUnsafe && webApp.initDataUnsafe.user
        ? webApp.initDataUnsafe.user.id : null;

    if (!track || track.type !== 'tg_audio' || !userId || !SYNC_URL) {
        if (status) status.textContent = 'Не удалось определить личный трек или пользователя.';
        return;
    }

    var title = String(titleInput && titleInput.value || '').trim();
    var artist = String(artistInput && artistInput.value || '').trim();
    if (!title) {
        if (status) status.textContent = 'Укажи название трека.';
        if (titleInput) titleInput.focus();
        return;
    }

    if (saveButton) saveButton.disabled = true;
    if (status) status.textContent = 'Сохраняем…';

    fetch(SYNC_URL.replace(/\/$/, '') + '/api/tg_media/' +
        encodeURIComponent(userId) + '/' + encodeURIComponent(track.id) + '/metadata', {
        method: 'PATCH',
        headers: telegramAuthHeaders({'Content-Type': 'application/json'}),
        body: JSON.stringify({title: title, artist: artist}),
        cache: 'no-store'
    }).then(function(response) {
        return response.json().catch(function() { return {}; }).then(function(result) {
            if (!response.ok || !result || result.status !== 'ok') {
                throw new Error((result && result.message) || ('HTTP ' + response.status));
            }
            return result;
        });
    }).then(function() {
        var renamed = title !== String(track.title || '').trim() ||
            artist !== String(track.artist || '').trim();
        if (!renamed) return null;

        if (status) status.textContent = fxLanguage === 'en'
            ? 'Saved. Finding updated artwork…'
            : 'Сохранено. Подбираем новую обложку…';

        var baseUrl = (SYNC_URL || 'https://cute1world.pythonanywhere.com').replace(/\/$/, '');
        return fetch(baseUrl + '/api/media-cover-large/' + encodeURIComponent(track.id) + '?refresh=rename', {
            method: 'GET',
            headers: telegramAuthHeaders(),
            cache: 'no-store'
        }).then(function(response) {
            if (!response.ok) throw new Error('HTTP ' + response.status);
            return response.json();
        }).then(function(result) {
            if (!result || result.status !== 'ok') {
                throw new Error((result && result.message) || 'Cover refresh failed');
            }
            return result;
        }).catch(function(error) {
            // The metadata rename has already been saved. A cover-provider
            // failure must not turn that successful rename into a failed save.
            console.warn('Не удалось обновить обложку после переименования:', error.message);
            return null;
        });
    }).then(function() {
        closeTrackActions();
        loadTgMedia(true);
        fxHaptic('success');
    }).catch(function(error) {
        if (status) status.textContent = String(error && error.message || 'Не удалось сохранить название.');
    }).then(function() {
        if (saveButton) saveButton.disabled = false;
    });
}

function taAddNext() {
    if (!currentActionTrack) return;
    enqueueTrackNext(currentActionTrack);
    closeTrackActions();
}

function taStartOtherQueue() {
    if (!currentActionTrack) return;
    var source = currentActionSourceList.length ? currentActionSourceList : [currentActionTrack];
    var at = currentActionSourceIndex >= 0 ? currentActionSourceIndex : 0;
    var sourceName = currentActionSourceName || 'Вторая очередь';
    closeTrackActions();
    startQueueInOtherSlot(source, at, sourceName);
}

function closeTrackActions() {
    document.getElementById('track-actions-modal').style.display = 'none';
    taCancelRenameTrack();
    var saveButton = document.getElementById('ta-rename-save');
    if (saveButton) saveButton.disabled = false;
    currentActionTrack = null;
    currentActionSourceList = [];
    currentActionSourceIndex = -1;
    currentActionPlaylistId = null;
    currentActionSourceName = '';
}

function taAddToPlaylist() {
    if (currentActionTrack) {
        openSelectPlaylistModal(currentActionTrack); 
        closeTrackActions();
    }
}

// --- ВЫБОР ПЛЕЙЛИСТА ДЛЯ ДОБАВЛЕНИЯ ---
var trackToAddToPlaylist = null;







// --- УДАЛЕНИЕ ПЛЕЙЛИСТА (Обновленная защита) ---


function taGoToArtist() {
    var track = currentActionTrack;
    if (!track) return;
    var button = document.getElementById('ta-go-artist');
    if (button) button.disabled = true;

    fxResolveArtistPublicId(track).then(function(publicId) {
        if (currentActionTrack !== track) return;
        closeTrackActions();
        openFxCatalogArtist(publicId);
    }).catch(function(error) {
        var code = String(error && error.message || '');
        var message = code === 'ARTIST_CARD_NOT_FOUND'
            ? (fxLanguage === 'en'
                ? 'An FX artist card is not ready yet. FX is still collecting and checking the artist information. Please try again later.'
                : 'Карточка исполнителя FX ещё не готова. FX продолжает собирать и проверять информацию об исполнителе. Попробуй немного позже.')
            : code === 'ARTIST_MATCH_AMBIGUOUS'
                ? (fxLanguage === 'en'
                    ? 'Several artist cards match this name. Automatic navigation was stopped.'
                    : 'Найдено несколько карточек с таким именем. Автоматический переход остановлен.')
                : (fxLanguage === 'en'
                    ? 'Could not find the artist card. Check the Telegram connection and try again.'
                    : 'Не удалось найти карточку исполнителя. Проверь подключение Telegram и попробуй ещё раз.');
        alert(message);
    }).finally(function() {
        if (currentActionTrack === track && button) {
            button.disabled = !(
                track.catalogArtistPublicId || String(track.artist || '').trim()
            );
        }
    });
}

function taGoToRelease() {
    var publicId = currentActionTrack && currentActionTrack.catalogReleasePublicId;
    if (!publicId) {
        alert(fxLanguage === 'en'
            ? 'An FX release card is not linked to this track yet.'
            : 'Карточка релиза FX ещё не привязана к этому треку.');
        return;
    }
    closeTrackActions();
    openFxCatalogRelease(publicId);
}

function taDeleteTrack() {
    if (!currentActionTrack) return;
    var trackToDelete = currentActionTrack;
    var playlistId = currentActionPlaylistId;
    var originalIndex = currentActionSourceIndex;

    if (playlistId !== null) {
        fxHaptic('strong');
        var playlist = userPlaylists.find(function(pl) { return String(pl.id) === String(playlistId); });
        var playlistName = playlist ? (playlist.name || 'Плейлист') : 'плейлист';
        closeTrackActions();
        document.getElementById('confirm-text').textContent =
            'Удалить «' + cleanName(trackToDelete.title) + '» из плейлиста «' + playlistName + '»? Трек останется в медиатеке.';
        document.getElementById('confirm-modal').style.display = 'flex';
        var playlistConfirm = document.getElementById('confirm-ok-btn');
        playlistConfirm.disabled = false;
        playlistConfirm.textContent = 'Удалить';
        playlistConfirm.onclick = function() {
            var livePlaylist = userPlaylists.find(function(pl) { return String(pl.id) === String(playlistId); });
            if (livePlaylist && Array.isArray(livePlaylist.tracks)) {
                var removeAt = -1;
                if (originalIndex >= 0 && livePlaylist.tracks[originalIndex] &&
                    trackIdentity(livePlaylist.tracks[originalIndex]) === trackIdentity(trackToDelete)) {
                    removeAt = originalIndex;
                } else {
                    removeAt = livePlaylist.tracks.findIndex(function(item) {
                        return trackIdentity(item) === trackIdentity(trackToDelete);
                    });
                }
                if (removeAt >= 0) removeTrackFromPlaylist(playlistId, removeAt);
            }
            closeConfirmModal();
        };
        return;
    }

    fxHaptic('strong');
    // Close the action sheet before opening the confirmation modal so the
    // confirmation is always the topmost dialog.
    closeTrackActions();
    document.getElementById('confirm-text').textContent =
        (isTrackInAnyPersonalPlaylist(trackToDelete)
            ? 'Убрать «' + cleanName(trackToDelete.title) + '» из раздела «Медиа»? В плейлистах трек останется.'
            : 'Удалить «' + cleanName(trackToDelete.title) + '» из раздела «Медиа»?');
    document.getElementById('confirm-modal').style.display = 'flex';
    var confirmButton = document.getElementById('confirm-ok-btn');
    confirmButton.disabled = false;
    confirmButton.textContent = 'Удалить';
    confirmButton.onclick = function() {
        confirmButton.disabled = true;
        confirmButton.textContent = 'Удаляем…';
        deleteTrackFromLibrary(trackToDelete).then(function() {
            closeConfirmModal();
        }).catch(function(error) {
            confirmButton.disabled = false;
            confirmButton.textContent = 'Удалить';
            alert('Не удалось удалить трек: ' + error.message);
        });
    };
}

// --- ЛОГИКА ПЛЕЙЛИСТОВ ---
var returnToPlaylistPicker = false;
var playlistPickerSearchBeforeCreate = '';
var editingPlaylistId = null;

var PLAYLIST_MOOD_EMOJIS = ['😄', '😊', '😐', '😕', '😢'];
function playlistMoodEmoji(value) {
    var mood = Number(value);
    return mood >= 1 && mood <= 5 ? PLAYLIST_MOOD_EMOJIS[mood - 1] : '';
}
function renderPlaylistMoodPicker(container, selectedMood, onSelect) {
    if (!container) return;
    container.innerHTML = '';
    PLAYLIST_MOOD_EMOJIS.forEach(function(emoji, index) {
        var value = index + 1;
        var button = document.createElement('button');
        button.type = 'button';
        button.className = 'playlist-mood-option' + (Number(selectedMood) === value ? ' active' : '');
        button.textContent = emoji;
        button.setAttribute('aria-label', (fxLanguage === 'en' ? 'Mood ' : 'Настроение ') + value + ' / 5');
        button.onclick = function() {
            Array.prototype.forEach.call(container.children, function(child) { child.classList.remove('active'); });
            button.classList.add('active');
            if (typeof onSelect === 'function') onSelect(value);
        };
        container.appendChild(button);
    });
}
function selectCreatePlaylistMood(value) {
    var input = document.getElementById('playlist-mood-input');
    if (input) input.value = String(value);
    var picker = document.getElementById('playlist-mood-picker');
    if (picker) Array.prototype.forEach.call(picker.querySelectorAll('[data-mood]'), function(button) {
        button.classList.toggle('active', Number(button.getAttribute('data-mood')) === Number(value));
    });
}
function persistPlaylistChanges() {
    persistPlaylistsLocal();
}
function togglePlaylistCoverEditor() {
    var input = document.getElementById('playlist-cover-inline');
    if (!input) return;
    var show = input.style.display === 'none';
    input.style.display = show ? 'block' : 'none';
    if (show) input.focus();
}
function togglePlaylistTitleEditor() {
    var input = document.getElementById('playlist-title-inline');
    if (!input) return;
    var show = input.style.display === 'none';
    input.style.display = show ? 'block' : 'none';
    if (show) input.focus();
}
function movePlaylistTrack(id, index, direction) {
    var pl = userPlaylists.find(function(item) { return String(item.id) === String(id); });
    if (!pl || !Array.isArray(pl.tracks)) return;
    var target = index + direction;
    if (target < 0 || target >= pl.tracks.length) return;
    var swap = pl.tracks[index];
    pl.tracks[index] = pl.tracks[target];
    pl.tracks[target] = swap;
    playlistSelectedTrackIndexes[String(id)] = {};
    persistPlaylistChanges();
    var scrollTop = window.scrollY || document.documentElement.scrollTop || 0;
    openPlaylistDetails(id);
    window.scrollTo(0, scrollTop);
}
function togglePlaylistTrackSelection(id, index) {
    var key = String(id);
    if (!playlistSelectedTrackIndexes[key]) playlistSelectedTrackIndexes[key] = {};
    if (playlistSelectedTrackIndexes[key][index]) delete playlistSelectedTrackIndexes[key][index];
    else playlistSelectedTrackIndexes[key][index] = true;
    var selectedCount = Object.keys(playlistSelectedTrackIndexes[key]).length;
    var countButton = document.getElementById('playlist-remove-selected');
    if (countButton) {
        countButton.textContent = (fxLanguage === 'en' ? 'Remove selected (' : 'Удалить выбранное (') + selectedCount + ')';
        countButton.disabled = selectedCount === 0;
    }
    var row = document.querySelector('#media-list .track-item[data-playlist-index="' + index + '"]');
    var check = row ? row.querySelector('.playlist-track-select') : null;
    if (check) {
        check.classList.toggle('selected', !!playlistSelectedTrackIndexes[key][index]);
        check.textContent = playlistSelectedTrackIndexes[key][index] ? '✓' : '';
    }
}
function removeSelectedPlaylistTracks(id) {
    var key = String(id);
    var selected = playlistSelectedTrackIndexes[key] || {};
    var indexes = Object.keys(selected).map(Number).sort(function(a, b) { return b - a; });
    if (!indexes.length) return;
    var message = fxLanguage === 'en' ? 'Remove ' + indexes.length + ' selected track(s) from this playlist?' : 'Удалить выбранные треки из плейлиста?';
    if (!window.confirm(message)) return;
    var pl = userPlaylists.find(function(item) { return String(item.id) === key; });
    if (!pl || !Array.isArray(pl.tracks)) return;
    indexes.forEach(function(index) { if (index >= 0 && index < pl.tracks.length) pl.tracks.splice(index, 1); });
    playlistSelectedTrackIndexes[key] = {};
    persistPlaylistChanges();
    openPlaylistDetails(id);
}
function finishPlaylistEditing(id) {
    var pl = userPlaylists.find(function(item) { return String(item.id) === String(id); });
    if (!pl) return;
    if (!String(pl.name || '').trim()) {
        alert(fxLanguage === 'en' ? 'Playlist name cannot be empty.' : 'Название плейлиста не может быть пустым.');
        return;
    }
    playlistEditModeId = null;
    playlistSelectedTrackIndexes[String(id)] = {};
    persistPlaylistChanges();
    openPlaylistDetails(id);
}


function setPlaylistModalMode(isEditing) {
    var title = document.getElementById('playlist-modal-title');
    var submit = document.getElementById('playlist-modal-submit');
    if (title) title.textContent = isEditing ? 'Редактировать плейлист' : 'Новый плейлист';
    if (submit) submit.textContent = isEditing ? 'Сохранить' : 'Создать';
}

function openPlaylistModal() {
    editingPlaylistId = null;
    setPlaylistModalMode(false);
    var input = document.getElementById('playlist-name-input');
    var coverInput = document.getElementById('playlist-cover-input');
    var descriptionInput = document.getElementById('playlist-description-input');
    if (input) input.value = '';
    if (coverInput) coverInput.value = '';
    if (descriptionInput) descriptionInput.value = '';
    var moodInput = document.getElementById('playlist-mood-input');
    if (moodInput) moodInput.value = '';
    var moodPicker = document.getElementById('playlist-mood-picker');
    if (moodPicker) Array.prototype.forEach.call(moodPicker.children, function(button) { button.classList.remove('active'); });
    document.getElementById('playlist-modal').style.display = 'flex';
    applyLanguage(fxLanguage);
}

function openEditPlaylistModal(id) { editPlaylistDetails(id); }

function openPlaylistModalFromPicker() {
    var searchInput = document.getElementById('playlist-select-search');
    playlistPickerSearchBeforeCreate = searchInput ? searchInput.value : '';
    returnToPlaylistPicker = true;
    document.getElementById('select-playlist-modal').style.display = 'none';
    openPlaylistModal();
}

function closePlaylistModal() {
    document.getElementById('playlist-modal').style.display = 'none';
    editingPlaylistId = null;

    if (returnToPlaylistPicker) {
        returnToPlaylistPicker = false;
        var searchInput = document.getElementById('playlist-select-search');
        if (searchInput) searchInput.value = playlistPickerSearchBeforeCreate;
        playlistPickerSearchBeforeCreate = '';
        renderPlaylistChoices();
        document.getElementById('select-playlist-modal').style.display = 'flex';
    }
}

function saveNewPlaylist() {
    var nameInput = document.getElementById('playlist-name-input');
    var coverInput = document.getElementById('playlist-cover-input');
    var descriptionInput = document.getElementById('playlist-description-input');
    var moodInput = document.getElementById('playlist-mood-input');
    var name = nameInput ? nameInput.value.trim() : '';
    var coverUrl = coverInput ? coverInput.value.trim() : '';
    var description = descriptionInput ? descriptionInput.value.trim() : '';
    var mood = moodInput && moodInput.value ? Number(moodInput.value) : null;
    if (!name) {
        alert(fxLanguage === 'en' ? 'Enter a playlist name.' : 'Введите название!');
        return;
    }
    var newPl = {
        id: 'pl_' + Date.now(), name: name, cover: coverUrl || '', description: description,
        mood: mood, createdAt: Date.now(), updatedAt: Date.now(), tracks: []
    };
    userPlaylists.unshift(newPl);
    persistPlaylistChanges();
    if (returnToPlaylistPicker) {
        returnToPlaylistPicker = false;
        document.getElementById('playlist-modal').style.display = 'none';
        var searchInput = document.getElementById('playlist-select-search');
        if (searchInput) searchInput.value = '';
        playlistPickerSearchBeforeCreate = '';
        if (trackToAddToPlaylist) addTrackToPlaylist(trackToAddToPlaylist, newPl.id);
        else renderPlaylistChoices();
        document.getElementById('select-playlist-modal').style.display = 'flex';
        applyLanguage(fxLanguage);
        return;
    }
    closePlaylistModal();
    selectMediaSection('playlists', 'Плейлисты');
}

function deletePlaylist(id) {
    var pl = userPlaylists.find(function(p) { return p.id === id; });
    if (!pl) return;

    document.getElementById('confirm-text').textContent = fxLanguage === 'en'
            ? 'Delete playlist “' + (pl.name || 'Untitled') + '”?'
            : 'Удалить плейлист «' + (pl.name || 'Без названия') + '»?';
    document.getElementById('confirm-modal').style.display = 'flex';

    document.getElementById('confirm-ok-btn').onclick = function() {
        userPlaylists = userPlaylists.filter(function(p) { return p.id !== id; });
        persistPlaylistsLocal();
        selectMediaSection('playlists', 'Плейлисты');
        closeConfirmModal();
    };
}

// Открытие плейлиста (просмотр треков внутри)
function openPlaylistDetails(id) {
    var pl = userPlaylists.find(function(item) { return String(item.id) === String(id); });
    if (!pl) return;
    var isEditing = String(playlistEditModeId) === String(pl.id);
    var playlistKey = String(pl.id);
    if (!playlistSelectedTrackIndexes[playlistKey]) playlistSelectedTrackIndexes[playlistKey] = {};
    currentPl = pl.id;

    var backTitle = document.getElementById('media-back-title');
    if (backTitle) backTitle.textContent = pl.name || 'Плейлист';
    var box = document.getElementById('media-list');
    if (!box) return;
    if (fxDurationObserver) fxDurationObserver.disconnect();
    box.innerHTML = '';

    var items = Array.isArray(pl.tracks) ? pl.tracks : [];
    browseList = items.slice();
    var header = document.createElement('div');
    header.style.cssText = 'text-align:center;margin:10px 0 25px;';

    var coverWrap = document.createElement('div');
    coverWrap.className = 'playlist-cover-wrap';
    var cover = document.createElement('img');
    cover.src = pl.cover || defaultCover;
    cover.alt = pl.name || 'Обложка плейлиста';
    cover.style.cssText = 'width:160px;height:160px;border-radius:12px;object-fit:cover;box-shadow:0 8px 24px rgba(0,0,0,.5);';
    coverWrap.appendChild(cover);

    if (isEditing) {
        var coverEdit = document.createElement('button');
        coverEdit.type = 'button';
        coverEdit.className = 'playlist-cover-edit';
        coverEdit.textContent = '✏️';
        coverEdit.setAttribute('aria-label', 'Изменить ссылку на обложку');
        coverEdit.onclick = togglePlaylistCoverEditor;
        coverWrap.appendChild(coverEdit);
        var coverInput = document.createElement('input');
        coverInput.type = 'url';
        coverInput.id = 'playlist-cover-inline';
        coverInput.className = 'search-box playlist-cover-url';
        coverInput.placeholder = 'Ссылка на обложку';
        coverInput.value = pl.cover || '';
        coverInput.style.display = 'none';
        coverInput.oninput = function() {
            pl.cover = coverInput.value.trim();
            cover.src = pl.cover || defaultCover;
            persistPlaylistChanges();
        };
        header.appendChild(coverWrap);
        header.appendChild(coverInput);
    } else {
        header.appendChild(coverWrap);
    }

    var titleRow = document.createElement('div');
    titleRow.style.cssText = 'display:flex;align-items:center;justify-content:center;gap:7px;flex-wrap:wrap;';
    var title = document.createElement('h2');
    title.textContent = pl.name || 'Плейлист';
    title.style.cssText = 'margin:0 0 5px;font-size:24px;';
    titleRow.appendChild(title);
    if (isEditing) {
        var titleEdit = document.createElement('button');
        titleEdit.type = 'button';
        titleEdit.className = 'icon-btn';
        titleEdit.textContent = '✏️';
        titleEdit.setAttribute('aria-label', 'Изменить название');
        titleEdit.onclick = togglePlaylistTitleEditor;
        titleRow.appendChild(titleEdit);
    }
    header.appendChild(titleRow);

    if (isEditing) {
        var titleInput = document.createElement('input');
        titleInput.type = 'text';
        titleInput.id = 'playlist-title-inline';
        titleInput.className = 'search-box playlist-inline-input';
        titleInput.value = pl.name || '';
        titleInput.placeholder = 'Название плейлиста';
        titleInput.style.display = 'none';
        titleInput.oninput = function() {
            pl.name = titleInput.value.trim();
            title.textContent = pl.name || 'Плейлист';
            if (backTitle) backTitle.textContent = pl.name || 'Плейлист';
            persistPlaylistChanges();
        };
        header.appendChild(titleInput);
    }

    var summary = document.createElement('div');
    summary.id = 'playlist-duration-summary';
    summary.style.cssText = 'font-size:13px;color:var(--text-sub);margin:7px 0 15px;';
    header.appendChild(summary);

    var controls = document.createElement('div');
    controls.style.cssText = 'display:flex;justify-content:center;gap:15px;align-items:center;';
    var shuffleButton = document.createElement('button');
    shuffleButton.className = 'icon-btn';
    shuffleButton.type = 'button';
    shuffleButton.textContent = '🔀';
    shuffleButton.setAttribute('aria-label', 'Перемешать плейлист');
    shuffleButton.style.cssText = 'background:var(--bg-card);width:50px;height:50px;border-radius:50%;font-size:20px;';
    shuffleButton.onclick = function() { shufflePlaylist(pl.id); };

    var playButton = document.createElement('button');
    playButton.className = 'btn-accent';
    playButton.type = 'button';
    playButton.textContent = '▶';
    playButton.setAttribute('aria-label', 'Воспроизвести плейлист');
    playButton.style.cssText = 'width:60px;height:60px;border-radius:50%;font-size:24px;display:flex;align-items:center;justify-content:center;';
    playButton.onclick = function() { playPlaylist(pl.id); };

    var dotsButton = document.createElement('button');
    dotsButton.className = 'icon-btn';
    dotsButton.type = 'button';
    dotsButton.textContent = '⋮';
    dotsButton.setAttribute('aria-label', 'Настройки плейлиста');
    dotsButton.style.cssText = 'background:var(--bg-card);width:50px;height:50px;border-radius:50%;font-size:20px;';
    dotsButton.onclick = function() { openPlaylistSettings(pl.id); };
    controls.appendChild(shuffleButton);
    controls.appendChild(playButton);
    controls.appendChild(dotsButton);
    header.appendChild(controls);

    if (isEditing) {
        var descriptionInput = document.createElement('textarea');
        descriptionInput.id = 'playlist-description-inline';
        descriptionInput.className = 'search-box playlist-edit-note';
        descriptionInput.placeholder = 'Заметка или описание плейлиста';
        descriptionInput.value = pl.description || '';
        descriptionInput.oninput = function() {
            pl.description = descriptionInput.value;
            persistPlaylistChanges();
        };
        header.appendChild(descriptionInput);

        var moodLabel = document.createElement('div');
        moodLabel.style.cssText = 'font-size:13px;color:var(--text-sub);margin:10px 0 7px;';
        moodLabel.textContent = 'Настроение плейлиста';
        header.appendChild(moodLabel);
        var moodPicker = document.createElement('div');
        moodPicker.className = 'playlist-mood-picker';
        renderPlaylistMoodPicker(moodPicker, pl.mood, function(value) {
            pl.mood = value;
            persistPlaylistChanges();
        });
        header.appendChild(moodPicker);

        var editTools = document.createElement('div');
        editTools.className = 'playlist-edit-tools';
        var removeButton = document.createElement('button');
        removeButton.type = 'button';
        removeButton.id = 'playlist-remove-selected';
        var selectedCount = Object.keys(playlistSelectedTrackIndexes[playlistKey]).length;
        removeButton.disabled = selectedCount === 0;
        removeButton.textContent = (fxLanguage === 'en' ? 'Remove selected (' : 'Удалить выбранное (') + selectedCount + ')';
        removeButton.onclick = function() { removeSelectedPlaylistTracks(pl.id); };
        editTools.appendChild(removeButton);
        var doneButton = document.createElement('button');
        doneButton.type = 'button';
        doneButton.className = 'btn-accent';
        doneButton.textContent = 'Готово';
        doneButton.onclick = function() { finishPlaylistEditing(pl.id); };
        editTools.appendChild(doneButton);
        header.appendChild(editTools);
    } else if (pl.description) {
        var description = document.createElement('div');
        description.className = 'playlist-description';
        description.textContent = pl.description;
        header.appendChild(description);
    }

    box.appendChild(header);
    updatePlaylistDurationSummary(pl.id);

    if (!items.length) {
        var empty = document.createElement('div');
        empty.style.cssText = 'text-align:center;color:var(--text-sub);padding:20px;';
        empty.textContent = 'В этом плейлисте пока нет треков.';
        box.appendChild(empty);
        applyLanguage(fxLanguage);
        syncTelegramPlayerBackButton();
        return;
    }

    var observer = getMediaDurationObserver();
    items.forEach(function(track, index) {
        var row = document.createElement('div');
        row.className = 'track-item' + (isTrackPlaying(track) ? ' active' : '');
        row.style.position = 'relative';
        row.setAttribute('data-playlist-index', String(index));

        var image = document.createElement('img');
        image.className = 't-img';
        image.loading = 'lazy';
        image.src = track.cover || defaultCover;
        row.appendChild(image);

        var textWrap = document.createElement('div');
        textWrap.style.cssText = 'display:flex;flex-direction:column;justify-content:center;flex:1;min-width:0;gap:3px;';
        var trackTitle = document.createElement('span');
        trackTitle.textContent = cleanName(track.title);
        trackTitle.style.cssText = 'font-size:14px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;';
        textWrap.appendChild(trackTitle);

        var meta = document.createElement('span');
        meta.textContent = trackMetaText(track);
        meta.style.cssText = 'font-size:11px;color:var(--text-sub);white-space:nowrap;overflow:hidden;text-overflow:ellipsis;';
        textWrap.appendChild(meta);
        row.appendChild(textWrap);
        row._fxTrackKey = trackIdentity(track);
        row._fxTrack = track;
        row._fxMetaElement = meta;

        if (!getTrackDuration(track) && track.url) {
            if (observer) observer.observe(row);
            else if (index < 12) queueTrackDurationProbe(track, meta);
        }

        if (isEditing) {
            var tools = document.createElement('div');
            tools.className = 'playlist-track-tools';
            var up = document.createElement('button');
            up.type = 'button';
            up.textContent = '↑';
            up.disabled = index === 0;
            up.setAttribute('aria-label', 'Move track up');
            up.onclick = function(event) { event.stopPropagation(); movePlaylistTrack(pl.id, index, -1); };
            tools.appendChild(up);

            var down = document.createElement('button');
            down.type = 'button';
            down.textContent = '↓';
            down.disabled = index === items.length - 1;
            down.setAttribute('aria-label', 'Move track down');
            down.onclick = function(event) { event.stopPropagation(); movePlaylistTrack(pl.id, index, 1); };
            tools.appendChild(down);

            var check = document.createElement('button');
            check.type = 'button';
            var isSelected = !!playlistSelectedTrackIndexes[playlistKey][index];
            check.className = 'playlist-track-select' + (isSelected ? ' selected' : '');
            check.textContent = isSelected ? '✓' : '';
            check.setAttribute('aria-label', 'Select track');
            check.onclick = function(event) { event.stopPropagation(); togglePlaylistTrackSelection(pl.id, index); };
            tools.appendChild(check);
            row.appendChild(tools);
            row.onclick = function() { togglePlaylistTrackSelection(pl.id, index); };
        } else {
            var dotsBtn = document.createElement('button');
            dotsBtn.type = 'button';
            dotsBtn.className = 'icon-btn';
            dotsBtn.textContent = '⋮';
            dotsBtn.setAttribute('aria-label', 'Действия с треком');
            dotsBtn.style.cssText = 'flex:0 0 34px;width:34px;background:none;border:0;color:var(--text-sub);font-size:22px;padding:4px;cursor:pointer;';
            dotsBtn.onclick = function(event) {
                event.preventDefault();
                event.stopPropagation();
                openTrackActions(track, items, index, { playlistId: pl.id, sourceName: pl.name || 'Плейлист' });
            };
            row.appendChild(dotsBtn);
            row.onclick = function() { play(index); };
        }
        box.appendChild(row);
    });
    applyLanguage(fxLanguage);
    syncTelegramPlayerBackButton();
}

// Функция, которая открывается по клику на три точки внутри плейлиста
function openPlaylistSettings(id) {
    var pl = userPlaylists.find(function(p) { return String(p.id) === String(id); });
    if (!pl) return;

    var old = document.getElementById('playlist-actions-sheet');
    if (old) old.remove();

    var overlay = document.createElement('div');
    overlay.id = 'playlist-actions-sheet';
    overlay.style.cssText = 'position:fixed;inset:0;z-index:1200;background:rgba(0,0,0,.62);display:flex;align-items:flex-end;justify-content:center;padding:0;';
    overlay.onclick = function(e) { if (e.target === overlay) overlay.remove(); };

    var card = document.createElement('div');
    card.style.cssText = 'width:100%;max-width:480px;background:var(--bg-card);color:var(--text-main);border:1px solid var(--border);border-radius:20px 20px 0 0;padding:16px 16px 22px;box-shadow:0 -8px 30px rgba(0,0,0,.35);';

    var heading = document.createElement('div');
    heading.style.cssText = 'font-weight:700;font-size:16px;margin:2px 0 12px;';
    heading.textContent = pl.name || 'Плейлист';
    card.appendChild(heading);

    function addAction(icon, label, handler, danger) {
        var button = document.createElement('button');
        button.className = 'modal-action-btn';
        button.style.cssText = 'width:100%;text-align:left;' + (danger ? 'color:#ef4444;' : '');
        button.innerHTML = '<span style="display:inline-block;width:28px;font-size:18px;">' + icon + '</span>' + label;
        button.onclick = function() { overlay.remove(); handler(); };
        card.appendChild(button);
    }

    addAction('Ⅱ', 'Запустить во второй очереди', function() { playPlaylistInOtherQueue(id); });
    addAction('✏', 'Редактировать плейлист', function() { editPlaylistDetails(id); });
    addAction('📌', isPlaylistPinned(pl) ? 'Открепить от начала раздела' : 'Закрепить в начале раздела', function() { togglePlaylistPin(id); });
    addAction('▤', 'Удалить плейлист', function() { deletePlaylist(id); }, true);

    overlay.appendChild(card);
    document.body.appendChild(overlay);

    applyLanguage(fxLanguage);
}

function playPlaylist(id) {
    var pl = userPlaylists.find(function(p) { return p.id === id; });
    if (!pl || !Array.isArray(pl.tracks) || !pl.tracks.length) {
        alert('В этом плейлисте пока нет треков.');
        return;
    }
    startQueueFromList(pl.tracks, 0, activeQueueSlot, pl.name || 'Плейлист');
}

function shufflePlaylist(id) {
    var pl = userPlaylists.find(function(p) { return p.id === id; });
    if (!pl || !Array.isArray(pl.tracks) || !pl.tracks.length) return;
    var shuffled = pl.tracks.slice();
    for (var i = shuffled.length - 1; i > 0; i--) {
        var j = Math.floor(Math.random() * (i + 1));
        var tmp = shuffled[i]; shuffled[i] = shuffled[j]; shuffled[j] = tmp;
    }
    startQueueFromList(shuffled, 0, activeQueueSlot, (pl.name || 'Плейлист') + ' • перемешано');
    var q = getActiveQueue();
    q.shuffleOn = true;
    persistDualQueues();
}

function playPlaylistInOtherQueue(id) {
    var pl = userPlaylists.find(function(p) { return p.id === id; });
    if (!pl || !Array.isArray(pl.tracks) || !pl.tracks.length) {
        alert('В этом плейлисте пока нет треков.');
        return;
    }
    startQueueInOtherSlot(pl.tracks, 0, pl.name || 'Плейлист');
}

function editPlaylistDetails(id) {
    var pl = userPlaylists.find(function(item) { return String(item.id) === String(id); });
    if (!pl) return;
    playlistEditModeId = pl.id;
    playlistSelectedTrackIndexes[String(pl.id)] = {};
    openPlaylistDetails(pl.id);
}

// Удаление трека ИЗ плейлиста
function removeTrackFromPlaylist(plId, trackIndex) {
    var pl = userPlaylists.find(function(p) { return p.id === plId; });
    if (!pl) return;
    pl.tracks.splice(trackIndex, 1);
    persistPlaylistsLocal();
    openPlaylistDetails(plId); // Перерисовываем экран
}

// --- ВЫБОР ПЛЕЙЛИСТА ДЛЯ ДОБАВЛЕНИЯ ---
var trackToAddToPlaylist = null;

function isSamePlaylistTrack(a, b) {
    if (!a || !b) return false;

    var aIncoming = a.incomingMediaId != null ? String(a.incomingMediaId)
        : (a.type === 'fx_incoming' && a.id != null ? String(a.id) : '');
    var bIncoming = b.incomingMediaId != null ? String(b.incomingMediaId)
        : (b.type === 'fx_incoming' && b.id != null ? String(b.id) : '');
    if (aIncoming || bIncoming) {
        if (aIncoming && bIncoming) return aIncoming === bIncoming;
        var incomingId = aIncoming || bIncoming;
        var other = aIncoming ? b : a;
        return (other.type === 'tg_audio' || other.type === 'fx_incoming') &&
            other.id != null && String(other.id) === incomingId;
    }

    if (a.id != null && b.id != null && String(a.id) === String(b.id) &&
        String(a.type || '') === String(b.type || '')) return true;
    if (a.file_id && b.file_id && String(a.file_id) === String(b.file_id)) return true;
    if (a.url && b.url && String(a.url) === String(b.url)) return true;

    // Different persisted source IDs may represent different versions/files,
    // even when the displayed title and artist are identical.
    if (a.id != null || b.id != null) return false;
    if (a.catalogTrackId && b.catalogTrackId) {
        return String(a.catalogTrackId) === String(b.catalogTrackId);
    }

    var aTitle = cleanName(a.title || '').trim().toLowerCase();
    var bTitle = cleanName(b.title || '').trim().toLowerCase();
    var aArtist = String(a.artist || '').trim().toLowerCase();
    var bArtist = String(b.artist || '').trim().toLowerCase();

    return !!aTitle && aTitle === bTitle && aArtist === bArtist;
}

function isTrackInPlaylist(track, playlist) {
    if (!track || !playlist || !Array.isArray(playlist.tracks)) return false;
    return playlist.tracks.some(function(item) {
        return isSamePlaylistTrack(item, track);
    });
}

function renderPlaylistChoices() {
    var box = document.getElementById('playlist-choices');
    if (!box) return;

    box.innerHTML = '';

    var searchInput = document.getElementById('playlist-select-search');
    var query = searchInput ? searchInput.value.trim().toLowerCase() : '';
    var allPlaylists = Array.isArray(userPlaylists) ? userPlaylists : [];
    var filtered = allPlaylists.filter(function(pl) {
        return !query || String(pl.name || '').toLowerCase().indexOf(query) !== -1;
    });

    if (allPlaylists.length === 0) {
        box.innerHTML = '<div class="playlist-choices-empty">У вас пока нет плейлистов. Создайте его в разделе «Медиа».</div>';
    } else if (filtered.length === 0) {
        box.innerHTML = '<div class="playlist-choices-empty">Плейлисты не найдены.</div>';
    } else {
        filtered.forEach(function(pl) {
            var selected = isTrackInPlaylist(trackToAddToPlaylist, pl);
            var btn = document.createElement('button');
            btn.type = 'button';
            btn.className = 'playlist-choice-row' + (selected ? ' selected' : '');
            btn.setAttribute('aria-pressed', selected ? 'true' : 'false');

            var name = document.createElement('span');
            name.className = 'playlist-choice-name';
            name.textContent = pl.name || 'Без названия';

            var check = document.createElement('span');
            check.className = 'playlist-choice-check';
            check.setAttribute('aria-hidden', 'true');
            check.textContent = selected ? '✓' : '';

            btn.appendChild(name);
            btn.appendChild(check);
            btn.onclick = function() {
                addTrackToPlaylist(trackToAddToPlaylist, pl.id);
            };
            box.appendChild(btn);
        });
    }

    var summary = document.getElementById('playlist-selection-summary');
    if (summary) {
        var selectedCount = allPlaylists.filter(function(pl) {
            return isTrackInPlaylist(trackToAddToPlaylist, pl);
        }).length;
        summary.textContent = fxLanguage === 'en'
            ? (selectedCount ? 'Track is in playlists: ' + selectedCount : 'This track is not in a playlist yet')
            : (selectedCount ? 'Трек находится в плейлистах: ' + selectedCount : 'Трек пока не добавлен ни в один плейлист');
    }

    applyLanguage(fxLanguage);
}

function openSelectPlaylistModal(track) {
    trackToAddToPlaylist = track;

    var searchInput = document.getElementById('playlist-select-search');
    if (searchInput) searchInput.value = '';

    renderPlaylistChoices();
    document.getElementById('select-playlist-modal').style.display = 'flex';

    applyLanguage(fxLanguage);
}

function closeSelectPlaylistModal() {
    document.getElementById('select-playlist-modal').style.display = 'none';
    trackToAddToPlaylist = null;

    var searchInput = document.getElementById('playlist-select-search');
    if (searchInput) searchInput.value = '';
}

function addTrackToPlaylist(track, plId) {
    var pl = userPlaylists.find(function(p) { return p.id === plId; });
    if (!pl || !track) return;

    if (!Array.isArray(pl.tracks)) pl.tracks = [];

    var existingIndex = pl.tracks.findIndex(function(item) {
        return isSamePlaylistTrack(item, track);
    });

    var wasAdded = existingIndex === -1;
    if (existingIndex !== -1) {
        // Повторное нажатие снимает отметку и убирает трек из плейлиста.
        pl.tracks.splice(existingIndex, 1);
    } else {
        pl.tracks.push({
            id: track.id,
            incomingMediaId: track.incomingMediaId || (track.type === 'fx_incoming' ? track.id : null),
            catalogTrackId: track.catalogTrackId || null,
            sourceLabel: track.sourceLabel || '',
            title: track.title,
            artist: track.artist,
            url: track.type === 'fx_incoming' ? null : track.url,
            cover: track.cover,
            cover_small: track.cover_small || track.cover,
            cover_large: track.cover_large || null,
            cover_source: track.cover_source || '',
            type: track.type,
            file_id: track.type === 'fx_incoming' ? null : track.file_id,
            duration: getTrackDuration(track) || null
        });
    }

    persistPlaylistsLocal();
    renderPlaylistChoices();
    if (activeTab === 'media' && currentPl === 'all') renderMediaList();
    if (wasAdded) fxHaptic('success');
}

// --- ИСТОРИЯ ПРОСЛУШИВАНИЙ ---
function addToRecent(track) {
    // Удаляем трек, если он уже есть в истории (чтобы поднять его наверх)
    recentTracks = recentTracks.filter(function(t) {
        return !fxSearchSameSource(t, track);
    });

    // Добавляем в начало
    recentTracks.unshift({
        id: track.id,
        incomingMediaId: track.incomingMediaId || (track.type === 'fx_incoming' ? track.id : null),
        catalogTrackId: track.catalogTrackId || null,
        title: track.title,
        artist: track.artist,
        url: track.type === 'fx_incoming' ? null : track.url,
        cover: track.cover,
        type: track.type,
        sourceLabel: track.sourceLabel || '',
        ytId: track.ytId // На случай, если это видео из ВК
    });

    // Оставляем только 100 последних
    if (recentTracks.length > 100) {
        recentTracks = recentTracks.slice(0, 100);
    }

    // Сохраняем в память телефона
    localStorage.setItem('fx_recent', JSON.stringify(recentTracks));
}

function clearRecent() {
    if (!confirm('Очистить историю прослушиваний?')) return;
    recentTracks = [];
    localStorage.setItem('fx_recent', '[]');
    selectMediaSection('recent', 'Недавние треки');
}

init();