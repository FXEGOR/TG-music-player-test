import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import vm from 'node:vm';

const appSource = readFileSync(new URL('../app.js', import.meta.url), 'utf8');

function extractFunction(startMarker, endMarker) {
    const start = appSource.indexOf(startMarker);
    assert.notEqual(start, -1, `Missing ${startMarker}`);
    const end = appSource.indexOf(endMarker, start);
    assert.notEqual(end, -1, `Missing ${endMarker}`);
    return appSource.slice(start, end).trim();
}

const functionsUnderTest = [
    extractFunction('function trackIdentity(track) {', 'function isTrackPlaying(track) {'),
    extractFunction('function isTrackInPersonalMedia(track) {', 'function addTrackToPersonalMedia(track) {'),
    extractFunction('function fxHomeMusicTrackFromItem(item) {', 'function playHomeMusicMix() {')
].join('\n\n');

const context = vm.createContext({
    fxLanguage: 'ru',
    defaultCover: 'fallback-cover',
    tracks: []
});
vm.runInContext(functionsUnderTest, context);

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
    context.tracks = [saved];
    assert.equal(context.isTrackInPersonalMedia(original), true);
    assert.equal(context.isTrackInPersonalMedia({
        type: 'fx_shared', id: '', title: 'Track B', artist: 'Artist B'
    }), false);
});
