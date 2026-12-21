/* Detect the hosting shell before styles are applied. Shared app logic stays platform-neutral. */
(function () {
    var webApp = window.Telegram && window.Telegram.WebApp;
    var initData = !!(webApp && typeof webApp.initData === 'string' && webApp.initData.trim());
    // Telegram's own WebApp SDK creates TelegramGameProxy as a legacy
    // compatibility object even in an ordinary browser. Do not treat it
    // as proof that this page is running inside a Telegram Mini App.
    var telegramBridge = !!(
        window.TelegramWebviewProxy ||
        window.TelegramWebviewProxyProto
    );
    var mode = (initData || telegramBridge) ? 'telegram' : 'web';

    document.documentElement.classList.add('fx-platform-' + mode);
    window.FX_PLATFORM = mode;
})();
