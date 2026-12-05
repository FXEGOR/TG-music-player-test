// vk_auth.js
window.addEventListener('load', function() {
    // Ждем, пока загрузится SDK ВК и наши настройки
    if (!window.VKIDSDK || !window.FX_CONFIG) {
        console.error("VK SDK или config.js не загрузились");
        return;
    }

    const VKID = window.VKIDSDK;

    VKID.Config.init({
        app: window.FX_CONFIG.VK_APP_ID,
        redirectUrl: window.FX_CONFIG.VK_REDIRECT_URL,
        responseMode: VKID.ConfigResponseMode.Callback,
        source: VKID.ConfigSource.LOWCODE,
        scope: '',
    });

    const oAuth = new VKID.OAuthList();
    oAuth.render({
        container: document.getElementById('vk-auth-container'),
        scheme: 'dark',
        oauthList: ['vkid', 'ok_ru']
    })
    .on(VKID.WidgetEvents.ERROR, console.error)
    .on(VKID.OAuthListInternalEvents.LOGIN_SUCCESS, function (payload) {
        const code = payload.code;
        const deviceId = payload.device_id;

        VKID.Auth.exchangeCode(code, deviceId)
            .then(function(data) {
                var tgId = (window.Telegram && Telegram.WebApp.initDataUnsafe.user) ? Telegram.WebApp.initDataUnsafe.user.id : 'guest';
                
                fetch(window.FX_CONFIG.SYNC_URL + '/api/vk_token', {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json',
                        'X-Telegram-Init-Data': Telegram.WebApp.initData
                    },
                    body: JSON.stringify({ 
                        tg_id: tgId, 
                        vk_token: data.access_token, 
                        vk_user_id: data.user_id 
                    })
                })
                .then(res => res.json())
                .then(res => {
                    if(res.status === 'ok') {
                        alert('✅ Аккаунт VK успешно привязан!');
                    } else {
                        alert('Ошибка сохранения на сервере');
                    }
                })
                .catch(err => console.error("Ошибка сети:", err));
            })
            .catch(function(error) {
                console.error("Ошибка VK ID:", error);
                alert('Ошибка VK: ' + error.message);
            });
    });
});
