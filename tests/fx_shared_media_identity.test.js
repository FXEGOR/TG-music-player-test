import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import vm from 'node:vm';

const appSource = readFileSync(new URL('../app.js', import.meta.url), 'utf8');
const htmlSource = readFileSync(new URL('../index.html', import.meta.url), 'utf8');

function extractFunction(startMarker, endMarker) {
    const start = appSource.indexOf(startMarker);
    assert.notEqual(start, -1, `Missing ${startMarker}`);
    const end = appSource.indexOf(endMarker, start);
    assert.notEqual(end, -1, `Missing ${endMarker}`);
    return appSource.slice(start, end).trim();
}

const functionsUnderTest = [
    extractFunction('function trackIdentity(track) {', 'function isTrackPlaying(track) {'),
    extractFunction('function cleanName(name) {', 'function refreshViewsAfterDeviceRestore() {'),
    extractFunction('function getMediaAddedValue(track) {', 'function getMediaYearValue(track) {'),
    extractFunction('function getMediaYearValue(track) {', 'function normalizeMediaSortModeForAllTracks(mode) {'),
    extractFunction('function normalizeMediaSortModeForAllTracks(mode) {', 'function sortMediaTracksForDisplay(items, mode, globalSearch) {'),
    extractFunction('function sortMediaTracksForDisplay(items, mode, globalSearch) {', 'function toggleMediaSortMenu(event) {'),
    extractFunction('function normalizeFxSharedPersonalMediaRecords(items) {', 'function isTrackInPersonalMedia(track) {'),
    extractFunction('function isTrackInPersonalMedia(track) {', 'function prepareFxSharedPersonalTrack(copy) {'),
    extractFunction('function prepareFxSharedPersonalTrack(copy) {', 'function revealSavedSharedTrackInMedia(track) {'),
    extractFunction('function revealSavedSharedTrackInMedia(track) {', 'function addTrackToPersonalMedia(track) {'),
    extractFunction('function addTrackToPersonalMedia(track) {', 'function renderMediaList() {'),
    extractFunction('function fxHomeMusicTrackFromItem(item) {', 'function playHomeMusicMix() {')
].join('\n\n');

const searchInput = { value: '' };
const localStorageWrites = [];
const context = vm.createContext({
    fxLanguage: 'ru',
    defaultCover: 'fallback-cover',
    FX_MEDIA_SORT_STORAGE_KEY: 'fx_media_sort_v2',
    fxMediaSortMode: 'default',
    activeTab: 'media',
    currentPl: 'all',
    browseList: [],
    tracks: [],
    savedTracks: [],
    myMusic: [],
    tgMediaTracks: [],
    localStorage: {
        setItem(key, value) { localStorageWrites.push([key, value]); }
    },
    document: {
        getElementById(id) { return id === 'search-input' ? searchInput : null; }
    },
    saveCloudTracks() {},
    scheduleServerBackup() {},
    refreshCurrentMediaView() {},
    fxHaptic() {}
});
vm.runInContext(functionsUnderTest, context);
vm.runInContext("refreshCurrentMediaView = function() { if (currentPl === 'all') browseList = tracks.filter(function(item) { return item && item.type !== 'note'; }); }", context);


test('Home presents Mix as play-first and does not expose its individual tracks', () => {
    assert.match(htmlSource, /onclick="playHomeMusicMix\(\)"/);
    assert.doesNotMatch(htmlSource, /home-mix-track-list/);
    assert.doesNotMatch(appSource, /home-mix-track-list|home-mix-track-row|home-mix-track-add/);

    const rendererStart = appSource.indexOf('function renderHomeMusicFeed(items, error) {');
    const rendererEnd = appSource.indexOf('function loadHomeMusicFeed(forceRefresh) {', rendererStart);
    assert.notEqual(rendererStart, -1);
    assert.notEqual(rendererEnd, -1);
    const renderer = appSource.slice(rendererStart, rendererEnd);
    assert.doesNotMatch(renderer, /createElement|cleanName\(|trackMetaText\(/);

    const playbackStart = appSource.indexOf('function playHomeMusicMix() {');
    const playbackEnd = appSource.indexOf('function syncHomeMixPlaybackState', playbackStart);
    assert.notEqual(playbackStart, -1);
    assert.notEqual(playbackEnd, -1);
    assert.match(appSource.slice(playbackStart, playbackEnd), /startQueueFromList/);
});

test('Media defaults to all tracks in their natural order with no Mix priority', () => {
    const tracks = [
        { id: 'library-first', type: 'tg_audio', title: 'Existing track', addedAt: 1000 },
        { id: 'saved-mix', type: 'fx_shared', title: 'Newly saved Mix track', addedAt: 3000 },
        { id: 'library-video', type: 'tg_video', title: 'Video', addedAt: 2000 }
    ];

    const visible = context.sortMediaTracksForDisplay(tracks, 'default', false);
    assert.deepEqual(visible.map(item => item.id), ['library-first', 'saved-mix', 'library-video']);
    assert.equal(visible.length, 3);
});

test('date sorting is available only when selected by the user', () => {
    const tracks = [
        { id: 'old-audio', type: 'fx_shared', title: 'Old audio', addedAt: 1000 },
        { id: 'new-audio', type: 'tg_audio', title: 'New audio', addedAt: 3000 },
        { id: 'middle-video', type: 'tg_video', title: 'Video', addedAt: 2000 }
    ];

    const visible = context.sortMediaTracksForDisplay(tracks, 'date', false);
    assert.deepEqual(visible.map(item => item.id), ['new-audio', 'middle-video', 'old-audio']);
});

test('the optional video filter applies only when explicitly selected', () => {
    const tracks = [
        { id: 'audio', type: 'fx_shared', title: 'Audio', addedAt: 1000 },
        { id: 'video', type: 'tg_video', title: 'Video', addedAt: 2000 }
    ];

    assert.deepEqual(
        context.sortMediaTracksForDisplay(tracks, 'video', false).map(item => item.id),
        ['video']
    );
    assert.deepEqual(
        context.sortMediaTracksForDisplay(tracks, 'video', true).map(item => item.id),
        ['audio', 'video']
    );
});

test('opening All tracks preserves only explicitly selected view modes', () => {
    assert.equal(context.normalizeMediaSortModeForAllTracks('video'), 'video');
    assert.equal(context.normalizeMediaSortModeForAllTracks('default'), 'default');
    assert.equal(context.normalizeMediaSortModeForAllTracks('title'), 'title');
    assert.equal(context.normalizeMediaSortModeForAllTracks('date'), 'date');
    assert.equal(context.normalizeMediaSortModeForAllTracks('legacy'), 'default');
});

test('legacy phantom Mix saves are cleared and cannot keep a stale checkmark', () => {
    const source = context.fxHomeMusicTrackFromItem({
        archive_id: 81, public_id: 'archive:81', source_kind: 'archive',
        title: 'Legacy shared track', artist_names: 'Archive Artist'
    });
    const stale = context.prepareFxSharedPersonalTrack({ ...source });
    delete stale.personalMediaSource;
    context.savedTracks = [stale];
    context.tracks = [stale];

    context.savedTracks = context.normalizeFxSharedPersonalMediaRecords(context.savedTracks);
    assert.equal(context.savedTracks.length, 0);
    assert.equal(context.isTrackInPersonalMedia(source), false);

    assert.equal(context.addTrackToPersonalMedia(source), true);
    assert.equal(context.savedTracks.length, 1);
    assert.equal(context.savedTracks[0].personalMediaSource, 'mix');
    assert.equal(context.isTrackInPersonalMedia(source), true);
    assert.equal(context.tracks.some(item => context.trackIdentity(item) === context.trackIdentity(source)), true);
});


test('saving a Mix audio track exits the video-only filter and shows it in Media', () => {
    context.savedTracks = [];
    context.tracks = [];
    context.browseList = [];
    context.fxMediaSortMode = 'video';
    context.activeTab = 'media';
    context.currentPl = 'all';
    searchInput.value = '';

    const source = context.fxHomeMusicTrackFromItem({
        archive_id: 84, public_id: 'archive:84', source_kind: 'archive',
        title: 'Saved Mix track', artist_names: 'Mix Artist'
    });

    assert.equal(context.addTrackToPersonalMedia(source), true);
    assert.equal(context.fxMediaSortMode, 'default');
    assert.ok(localStorageWrites.some(([key, value]) => key === 'fx_media_sort_v2' && value === 'default'));
    assert.equal(context.browseList.some(item => context.trackIdentity(item) === context.trackIdentity(source)), true);
    assert.equal(context.sortMediaTracksForDisplay(context.browseList, context.fxMediaSortMode, false)
        .some(item => context.trackIdentity(item) === context.trackIdentity(source)), true);
});

test('saving a Mix audio track preserves other manual Media sort modes', () => {
    context.savedTracks = [];
    context.tracks = [];
    context.browseList = [];
    context.fxMediaSortMode = 'date';
    context.activeTab = 'media';
    context.currentPl = 'all';
    searchInput.value = '';

    const source = context.fxHomeMusicTrackFromItem({
        archive_id: 85, public_id: 'archive:85', source_kind: 'archive',
        title: 'Date sorted Mix track', artist_names: 'Mix Artist'
    });

    assert.equal(context.addTrackToPersonalMedia(source), true);
    assert.equal(context.fxMediaSortMode, 'date');
    assert.equal(context.browseList.some(item => context.trackIdentity(item) === context.trackIdentity(source)), true);
});

test('saving a Mix audio track clears only a non-matching active Media search', () => {
    context.savedTracks = [];
    context.tracks = [];
    context.browseList = [];
    context.fxMediaSortMode = 'title';
    context.activeTab = 'media';
    context.currentPl = 'all';
    searchInput.value = 'unrelated search';

    const source = context.fxHomeMusicTrackFromItem({
        archive_id: 86, public_id: 'archive:86', source_kind: 'archive',
        title: 'Visible Mix title', artist_names: 'Mix Artist'
    });

    assert.equal(context.addTrackToPersonalMedia(source), true);
    assert.equal(searchInput.value, '');
    assert.equal(context.fxMediaSortMode, 'title');
    assert.equal(context.browseList.some(item => context.trackIdentity(item) === context.trackIdentity(source)), true);
});

test('legacy archive feed IDs remain unique and survive saving', () => {
    const first = context.fxHomeMusicTrackFromItem({
        id: 41, source_kind: 'archive', title: 'Archive A', artist: 'Artist A'
    });
    const second = context.fxHomeMusicTrackFromItem({
        id: 42, source_kind: 'archive', title: 'Archive B', artist: 'Artist B'
    });

    assert.equal(first.archiveDiscoveryId, 41);
    assert.equal(second.archiveDiscoveryId, 42);
    assert.notEqual(context.trackIdentity(first), context.trackIdentity(second));

    const saved = context.prepareFxSharedPersonalTrack({ ...first });
    assert.equal(context.trackIdentity(saved), context.trackIdentity(first));
});

test('legacy catalog feed IDs are normalized without collapsing tracks', () => {
    const first = context.fxHomeMusicTrackFromItem({
        id: 'catalog:public-a', source_kind: 'catalog', title: 'Catalog A', artist: 'Artist A'
    });
    const second = context.fxHomeMusicTrackFromItem({
        id: 'catalog:public-b', source_kind: 'catalog', title: 'Catalog B', artist: 'Artist B'
    });

    assert.equal(first.catalogTrackId, 'public-a');
    assert.equal(second.catalogTrackId, 'public-b');
    assert.notEqual(context.trackIdentity(first), context.trackIdentity(second));
});

test('empty shared IDs fall back to per-track metadata, never one shared empty key', () => {
    const first = { type: 'fx_shared', id: '', title: 'Track A', artist: 'Artist A' };
    const second = { type: 'fx_shared', id: '', title: 'Track B', artist: 'Artist B' };

    assert.notEqual(context.trackIdentity(first), context.trackIdentity(second));
    assert.equal(context.trackIdentity({ type: 'fx_shared', id: '' }), '');
    context.tracks = [{ type: 'fx_shared', id: '' }];
    assert.equal(context.isTrackInPersonalMedia({ type: 'fx_shared', id: '' }), false);
});

test('saved metadata-only shared tracks keep the same source identity', () => {
    const original = { type: 'fx_shared', id: '', title: 'Track A', artist: 'Artist A' };
    const saved = context.prepareFxSharedPersonalTrack({ ...original });

    assert.ok(saved.id.startsWith('saved:fx-shared:meta:'));
    assert.equal(context.trackIdentity(saved), context.trackIdentity(original));
    context.savedTracks = [saved];
    context.tracks = [saved];
    assert.equal(context.isTrackInPersonalMedia(original), true);
    assert.equal(context.isTrackInPersonalMedia({
        type: 'fx_shared', id: '', title: 'Track B', artist: 'Artist B'
    }), false);
});

test('shared Mix tracks remain external until explicitly saved in the personal collection', () => {
    context.savedTracks = [];
    const sources = [61, 62, 63].map(id => context.fxHomeMusicTrackFromItem({
        archive_id: id,
        public_id: 'archive:' + id,
        source_kind: 'archive',
        title: 'Shared track ' + id,
        artist_names: 'Shared artist'
    }));

    // Even if shared feed/archive objects are present in the aggregate array,
    // they are not personal saves. Membership is owned by savedTracks only.
    context.tracks = sources.slice();
    sources.forEach(source => {
        assert.equal(context.isTrackInPersonalMedia(source), false);
    });

    assert.equal(context.addTrackToPersonalMedia(sources[1]), true);
    assert.equal(context.isTrackInPersonalMedia(sources[0]), false);
    assert.equal(context.isTrackInPersonalMedia(sources[1]), true);
    assert.equal(context.isTrackInPersonalMedia(sources[2]), false);
    assert.equal(context.savedTracks.length, 1);
});

test('Mix archive tracks can be added to My Media and remain individually identifiable', () => {
    context.savedTracks = [];
    context.tracks = [];
    const source = context.fxHomeMusicTrackFromItem({
        archive_id: 51, public_id: 'archive:51', source_kind: 'archive',
        title: 'Archive Mix Track', artist_names: 'Archive Artist'
    });
    source.url = 'https://temporary.example/audio.mp3';

    assert.equal(context.addTrackToPersonalMedia(source), true);
    assert.equal(context.savedTracks.length, 1);
    const saved = context.savedTracks[0];
    assert.equal(saved.type, 'fx_shared');
    assert.equal(saved.id, 'saved:fx-shared:archive:51');
    assert.equal(saved.archiveDiscoveryId, 51);
    assert.equal(saved.url, undefined);
    assert.equal(context.trackIdentity(saved), context.trackIdentity(source));
    assert.equal(context.isTrackInPersonalMedia(source), true);
    assert.equal(context.addTrackToPersonalMedia(source), false);
    assert.equal(context.savedTracks.length, 1);
});

test('Mix catalog tracks can be added to My Media without losing their public source ID', () => {
    context.savedTracks = [];
    context.tracks = [];
    const source = context.fxHomeMusicTrackFromItem({
        public_id: 'public-track-77', source_kind: 'catalog',
        title: 'Catalog Mix Track', artist_names: 'Catalog Artist'
    });

    assert.equal(context.addTrackToPersonalMedia(source), true);
    assert.equal(context.savedTracks.length, 1);
    const saved = context.savedTracks[0];
    assert.equal(saved.id, 'saved:fx-shared:catalog:public-track-77');
    assert.equal(saved.catalogTrackId, 'public-track-77');
    assert.equal(saved.sharedPublicId, 'public-track-77');
    assert.equal(context.trackIdentity(saved), context.trackIdentity(source));
    assert.equal(context.isTrackInPersonalMedia(source), true);
    assert.equal(context.addTrackToPersonalMedia(source), false);
    assert.equal(context.savedTracks.length, 1);
});
