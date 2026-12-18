# Telegram website login setup

Telegram browser login uses the existing bot's OpenID Connect configuration.
The bot token and Telegram OIDC Client Secret must remain server-side.

## BotFather

In the existing bot's Login Widget / OpenID Connect settings, register:

- Trusted Origin: \`https://fxegor.github.io\`
- Redirect URI: \`https://cute1world.pythonanywhere.com/api/auth/telegram/callback\`

The redirect URI is an exact match, including its path.

## PythonAnywhere server settings

Add the following values to the server's private configuration (for this project,
\`private_config.py\` is read by \`app.py\`) or the WSGI environment. Do not put
them in GitHub or in frontend JavaScript:

\`\`\`python
TELEGRAM_OIDC_CLIENT_ID = "the Client ID from BotFather"
TELEGRAM_OIDC_CLIENT_SECRET = "the Client Secret from BotFather"
TELEGRAM_OIDC_REDIRECT_URI = "https://cute1world.pythonanywhere.com/api/auth/telegram/callback"
TELEGRAM_OIDC_FRONTEND_URL = "https://fxegor.github.io/TG-music-player-test/"
\`\`\`

Install the JWT verifier in the same Python virtual environment used by the
PythonAnywhere web app:

\`\`\`bash
pip install "PyJWT[crypto]"
\`\`\`

Then reload the PythonAnywhere web app. The database migration is additive and
creates short-lived OAuth state/code tables plus opaque browser-session records.
Existing Telegram Mini App accounts and data are preserved.

## Browser behavior

The frontend stores only an opaque bearer session token; the Client Secret never
leaves PythonAnywhere. Login handoff codes expire quickly and can be redeemed
only once. Browser sessions expire after 30 days. The existing Mini App
\`X-Telegram-Init-Data\` authentication path remains supported.
