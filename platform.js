/* Detect the hosting shell before styles are applied. Shared app logic stays platform-neutral. */
(function () {
    var webApp = window.Telegram && window.Telegram.WebApp;
    var initData = !!(webApp && typeof webApp.initData === 'string' && webApp.initData.trim());
    var telegramBridge = !!(
        window.TelegramWebviewProxy ||
        window.TelegramWebviewProxyProto ||
        window.TelegramGameProxy
    );
    var mode = (initData || telegramBridge) ? 'telegram' : 'web';

    document.documentElement.classList.add('fx-platform-' + mode);
    window.FX_PLATFORM = mode;
})();
