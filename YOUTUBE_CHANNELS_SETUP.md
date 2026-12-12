# YouTube channels in the FX Collection

YouTube channels are a separate personal Collection type. They do not appear as a fifth large category tile and are not treated as music artists.

## Google API setup

The server uses the official YouTube Data API v3 to resolve channel handles/IDs and read the channel's public uploads playlist.

1. Open Google Cloud Console and create or select a project.
2. Enable **YouTube Data API v3** for that project.
3. Create an API key in **APIs & Services → Credentials**.
4. Under API restrictions, restrict this key to **YouTube Data API v3**. The key is used only by the PythonAnywhere server; it is never sent to the browser or added to GitHub.
5. In PythonAnywhere, add the key to `/home/cute1world/fxsync-test/private_config.py`:

   `YOUTUBE_API_KEY = "YOUR_GOOGLE_API_KEY"`

6. Reload the PythonAnywhere web app.

Do not commit `private_config.py`, put this key in GitHub Actions secrets, or send it in chat. The application reads it only on the server.

## Supported channel inputs

The Collection modal accepts:

- `https://www.youtube.com/@handle`
- `@handle`
- `https://www.youtube.com/channel/UC...`
- a raw YouTube channel ID
- the legacy `https://www.youtube.com/user/name` form

A video link, shortened `youtu.be` link, or arbitrary web page is not a channel reference. For older vanity `/c/...` URLs, open the channel and copy its current `@handle` or channel ID.

After the user presses **Find channel**, FX resolves the public channel title, avatar, description, canonical URL and uploads-playlist ID. The resulting Collection card is saved in the user's existing cloud backup as `collectionType: youtube_channel`.

## Home video feed

The Home screen requests recent public uploads from the YouTube channels saved by the current user. The layout displays two video cards at a time; the arrows move through the remaining videos. Opening a card sends the user to YouTube. The Mini App does not embed or play the video itself.

The server caches public channel and video responses in `data/youtube_cache.db`, separately from both `backups.db` and `data/catalog.db`. Cache entries expire after 15 minutes. This cache contains only public YouTube metadata, not a user's private Collection membership or personal media.

## Quota and limits

Google's default YouTube Data API allocation is 10,000 units/day for most read methods. `channels.list` and `playlistItems.list` currently cost one unit each; `search.list` has a separate, smaller quota bucket and is not used by this feature. The app deliberately uses the channel's `uploads` playlist rather than `search.list`, caps one Collection request at 20 channels, asks for only five recent uploads per channel, and caches public responses for 15 minutes in a shared SQLite cache.

For safety, FX reserves at most 4,000 YouTube API units per Pacific-time day, leaving a buffer below Google's default allocation. A user can resolve up to 20 uncached channels per hour and trigger at most one uncached feed refresh per minute. Requests that are already satisfied from cache do not consume API quota or the per-user request limit.

Monitor usage and quota in Google Cloud Console. If the project reaches its quota, channel resolution and feed refreshes may temporarily stop until the quota resets or is increased.

## Privacy and behaviour

- Collection membership remains in the existing personal cloud backup.
- The server sends only the channel IDs from the current authenticated user's Collection to the feed endpoint.
- Channel metadata and uploaded-video details are public YouTube information.
- No channel is published into the global FX music catalog.
- No YouTube video is added to the user's music queue or personal Telegram audio library.
