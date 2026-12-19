(function () {
    'use strict';

    var ROOT_ID = 'fx-artist-editor-root';
    var MAIN_PLATFORMS = [
        { id: 'spotify', label: 'Spotify', match: /spotify\.com/i },
        { id: 'apple', label: 'Apple Music', match: /music\.apple\.com|itunes\.apple\.com/i },
        { id: 'deezer', label: 'Deezer', match: /deezer\.com/i },
        { id: 'youtube_music', label: 'YouTube Music', match: /music\.youtube\.com/i },
        { id: 'youtube', label: 'YouTube', match: /youtube\.com|youtu\.be/i },
        { id: 'wikipedia', label: 'Wikipedia', match: /wikipedia\.org/i },
        { id: 'rym', label: 'Rate Your Music', match: /rateyourmusic\.com/i },
        { id: 'official', label: 'Официальный сайт', match: null }
    ];

    function t(ru, en) {
        return window.fxLanguage === 'en' ? en : ru;
    }

    function root() {
        var node = document.getElementById(ROOT_ID);
        if (!node) {
            node = document.createElement('div');
            node.id = ROOT_ID;
            document.body.appendChild(node);
        }
        return node;
    }

    function api(path, options) {
        if (!window.SYNC_URL) {
            return Promise.reject(new Error(t('Сервер FX не настроен.', 'FX server is not configured.')));
        }
        var opts = options || {};
        var headers = typeof window.telegramAuthHeaders === 'function'
            ? window.telegramAuthHeaders(opts.body !== undefined ? { 'Content-Type': 'application/json' } : {})
            : (opts.body !== undefined ? { 'Content-Type': 'application/json' } : {});
        return fetch(String(window.SYNC_URL).replace(/\/$/, '') + path, {
            method: opts.method || 'GET',
            headers: headers,
            body: opts.body === undefined ? undefined : JSON.stringify(opts.body),
            cache: 'no-store'
        }).then(function (response) {
            return response.json().catch(function () { return {}; }).then(function (data) {
                if (!response.ok || !data || data.status !== 'ok') {
                    throw new Error((data && data.message) || ('HTTP ' + response.status));
                }
                return data;
            });
        });
    }

    function classifyLink(link) {
        var url = String(link && (link.external_url || link.url) || '').trim();
        var provider = String(link && link.provider || '').trim().toLowerCase();
        if (!/^https:\/\/\S+$/i.test(url)) return null;
        for (var i = 0; i < MAIN_PLATFORMS.length - 1; i += 1) {
            if (MAIN_PLATFORMS[i].match && MAIN_PLATFORMS[i].match.test(url)) return MAIN_PLATFORMS[i];
        }
        if (/official (homepage|website)|official site|homepage|website/i.test(provider)) {
            return MAIN_PLATFORMS[MAIN_PLATFORMS.length - 1];
        }
        return null;
    }

    function addStyles() {
        if (document.getElementById('fx-artist-editor-styles-fallback')) return;
        var style = document.createElement('style');
        style.id = 'fx-artist-editor-styles-fallback';
        style.textContent = '';
        document.head.appendChild(style);
    }

    function make(tag, className, text) {
        var el = document.createElement(tag);
        if (className) el.className = className;
        if (text !== undefined) el.textContent = text;
        return el;
    }

    function makeField(labelText, input, hint) {
        var wrap = make('label', 'fx-artist-field');
        wrap.appendChild(make('span', 'fx-artist-field-label', labelText));
        wrap.appendChild(input);
        if (hint) wrap.appendChild(make('small', 'fx-artist-field-hint', hint));
        return wrap;
    }

    function input(id, type, placeholder, maxLength) {
        var el = document.createElement('input');
        el.id = id;
        el.type = type || 'text';
        el.placeholder = placeholder || '';
        if (maxLength) el.maxLength = maxLength;
        el.autocomplete = 'off';
        return el;
    }

    function textarea(id, placeholder, maxLength) {
        var el = document.createElement('textarea');
        el.id = id;
        el.placeholder = placeholder || '';
        el.maxLength = maxLength || 5000;
        el.rows = 4;
        return el;
    }

    function select(id, options) {
        var el = document.createElement('select');
        el.id = id;
        options.forEach(function (item) {
            var option = document.createElement('option');
            option.value = item.value;
            option.textContent = item.label;
            el.appendChild(option);
        });
        return el;
    }

    function getValue(form, id) {
        var el = form.querySelector('#' + id);
        return el ? String(el.value || '').trim() : '';
    }

    function updatePreview(form) {
        var name = getValue(form, 'fx-artist-name') || t('Имя исполнителя', 'Artist name');
        var type = form.querySelector('#fx-artist-type');
        var typeLabel = type ? type.options[type.selectedIndex].text : '';
        var country = getValue(form, 'fx-artist-country').toUpperCase();
        var begin = getValue(form, 'fx-artist-begin');
        var description = getValue(form, 'fx-artist-description');
        var imageUrl = getValue(form, 'fx-artist-image');
        var image = form.querySelector('.fx-artist-preview-image');
        var title = form.querySelector('.fx-artist-preview-name');
        var meta = form.querySelector('.fx-artist-preview-meta');
        var copy = form.querySelector('.fx-artist-preview-copy');
        var status = form.querySelector('.fx-artist-preview-status');

        title.textContent = name;
        meta.textContent = [typeLabel, country, begin].filter(Boolean).join(' · ');
        copy.textContent = description || t('Описание появится здесь после заполнения.', 'The description will appear here once added.');
        status.textContent = getValue(form, 'fx-artist-status') === 'verified'
            ? t('Проверен', 'Verified') : t('Черновик · ожидает проверки', 'Draft · awaiting review');
        var fallback = (typeof window.defaultCover === 'string' && window.defaultCover) ? window.defaultCover : '';
        if (imageUrl && /^https:\/\//i.test(imageUrl)) {
            if (image.getAttribute('data-current-url') !== imageUrl) {
                image.setAttribute('data-current-url', imageUrl);
                image.onerror = function () {
                    this.onerror = null;
                    this.src = fallback;
                    this.classList.add('is-placeholder');
                };
                image.onload = function () { this.classList.remove('is-placeholder'); };
                image.src = imageUrl;
            }
        } else {
            image.setAttribute('data-current-url', '');
            image.src = fallback;
            image.classList.toggle('is-placeholder', true);
        }
    }

    function buildLinkRows(form, artist) {
        var links = Array.isArray(artist && artist.external_ids) ? artist.external_ids : [];
        var main = Object.create(null);
        var other = [];
        var seenUrls = Object.create(null);

        links.forEach(function (link) {
            var url = String(link.external_url || '').trim();
            if (!/^https:\/\/\S+$/i.test(url) || seenUrls[url.toLowerCase()]) return;
            seenUrls[url.toLowerCase()] = true;
            var platform = classifyLink(link);
            if (platform && !main[platform.id]) {
                main[platform.id] = link;
            } else {
                other.push(link);
            }
        });

        MAIN_PLATFORMS.forEach(function (platform) {
            var field = form.querySelector('[data-main-provider="' + platform.id + '"]');
            var found = main[platform.id];
            if (field && found) {
                field.value = found.external_url || '';
                field.dataset.originalUrl = found.external_url || '';
                field.dataset.originalId = found.external_id || '';
                field.dataset.originalProvider = found.provider || platform.label;
            }
        });
        var list = form.querySelector('.fx-artist-other-links-list');
        list.replaceChildren();
        other.forEach(function (link) { appendOtherLinkRow(form, link); });
        updateOtherLinksCount(form);
    }

    function appendOtherLinkRow(form, existing) {
        var list = form.querySelector('.fx-artist-other-links-list');
        var row = make('div', 'fx-artist-other-link-row');
        var provider = input('', 'text', t('Название площадки', 'Platform name'), 80);
        var url = input('', 'url', 'https://…', 2000);
        provider.className = 'fx-artist-other-provider';
        url.className = 'fx-artist-other-url';
        if (existing) {
            provider.value = String(existing.provider || '');
            url.value = String(existing.external_url || '');
            provider.dataset.originalId = String(existing.external_id || '');
            provider.dataset.originalProvider = String(existing.provider || '');
            url.dataset.originalUrl = String(existing.external_url || '');
        }
        var remove = make('button', 'fx-artist-link-remove', '×');
        remove.type = 'button';
        remove.setAttribute('aria-label', t('Удалить источник', 'Remove source'));
        remove.addEventListener('click', function () {
            row.remove();
            updateOtherLinksCount(form);
        });
        row.append(provider, url, remove);
        list.appendChild(row);
        updateOtherLinksCount(form);
    }

    function updateOtherLinksCount(form) {
        var list = form.querySelector('.fx-artist-other-links-list');
        var count = list ? list.querySelectorAll('.fx-artist-other-link-row').length : 0;
        var summary = form.querySelector('.fx-artist-other-links-summary');
        if (summary) {
            summary.textContent = count
                ? t('Другие источники (' + count + ')', 'Other sources (' + count + ')')
                : t('Другие источники', 'Other sources');
        }
    }

    function readExternalLinks(form) {
        var result = [];
        MAIN_PLATFORMS.forEach(function (platform) {
            var field = form.querySelector('[data-main-provider="' + platform.id + '"]');
            var url = String(field && field.value || '').trim();
            if (!url) return;
            var originalUrl = field.dataset.originalUrl || '';
            var originalId = field.dataset.originalId || '';
            result.push({
                provider: platform.label,
                external_id: originalUrl === url && originalId ? originalId : url,
                external_url: url,
                match_status: 'confirmed'
            });
        });
        form.querySelectorAll('.fx-artist-other-link-row').forEach(function (row) {
            var provider = String(row.querySelector('.fx-artist-other-provider').value || '').trim();
            var urlField = row.querySelector('.fx-artist-other-url');
            var url = String(urlField.value || '').trim();
            if (!provider && !url) return;
            if (!provider || !/^https:\/\/\S+$/i.test(url)) {
                throw new Error(t('Заполни название и HTTPS-ссылку для каждого дополнительного источника.', 'Enter a platform name and HTTPS URL for every additional source.'));
            }
            var originalUrl = urlField.dataset.originalUrl || '';
            var originalId = urlField.dataset.originalId || '';
            result.push({
                provider: provider,
                external_id: originalUrl === url && originalId ? originalId : url,
                external_url: url,
                match_status: 'confirmed'
            });
        });
        if (result.length > 80) {
            throw new Error(t('Слишком много ссылок. Максимум — 80.', 'Too many links. The maximum is 80.'));
        }
        return result;
    }

    function createEditor(artist) {
        var overlay = make('div', 'fx-artist-editor-overlay');
        overlay.setAttribute('role', 'presentation');
        var dialog = make('section', 'fx-artist-editor-dialog');
        dialog.setAttribute('role', 'dialog');
        dialog.setAttribute('aria-modal', 'true');
        dialog.setAttribute('aria-labelledby', 'fx-artist-editor-heading');
        var headingRow = make('div', 'fx-artist-editor-heading-row');
        var headingCopy = make('div', '');
        headingCopy.append(
            make('div', 'fx-artist-editor-kicker', t('КАТАЛОГ FX', 'FX CATALOG')),
            make('h2', '', artist ? t('Редактировать исполнителя', 'Edit artist') : t('Новая карточка исполнителя', 'New artist card')),
            make('p', '', t('Заполни основные поля, посмотри результат и сохрани карточку.', 'Fill in the basics, preview the card and save it.'))
        );
        var close = make('button', 'fx-artist-editor-close', '×');
        close.type = 'button';
        close.setAttribute('aria-label', t('Закрыть', 'Close'));
        headingRow.append(headingCopy, close);

        var form = document.createElement('form');
        form.className = 'fx-artist-editor-form';
        form.innerHTML = `
            <div class="fx-artist-editor-main">
              <div class="fx-artist-editor-fields">
                <div class="fx-artist-editor-autofill">
                  <div><strong>${t('Автозаполнение', 'Auto-fill')}</strong><small>${t('Найду сведения по имени и покажу их перед сохранением.', 'Find profile details by name and preview them before saving.')}</small></div>
                  <button type="button" class="fx-artist-auto-button">${t('Найти данные', 'Find details')}</button>
                </div>
                <div class="fx-artist-form-grid">
                  <label class="fx-artist-field fx-span-2"><span class="fx-artist-field-label">${t('Имя исполнителя / группы', 'Artist / group name')} *</span><input id="fx-artist-name" required maxlength="200" placeholder="${t('Например, Bruno Mars', 'e.g. Bruno Mars')}"></label>
                  <label class="fx-artist-field fx-span-2"><span class="fx-artist-field-label">${t('Сортировочное имя (необязательно)', 'Sort name (optional)')}</span><input id="fx-artist-sort-name" maxlength="300" placeholder="${t('Например, Mars, Bruno', 'e.g. Mars, Bruno')}"></label>
                  <label class="fx-artist-field"><span class="fx-artist-field-label">${t('Тип', 'Type')}</span><select id="fx-artist-type"><option value="person">${t('Сольный исполнитель', 'Solo artist')}</option><option value="group">${t('Группа', 'Group')}</option><option value="project">${t('Музыкальный проект', 'Music project')}</option><option value="orchestra">${t('Оркестр', 'Orchestra')}</option><option value="other">${t('Другое', 'Other')}</option><option value="unknown">${t('Неизвестно', 'Unknown')}</option></select></label>
                  <label class="fx-artist-field"><span class="fx-artist-field-label">${t('Страна (код)', 'Country code')}</span><input id="fx-artist-country" maxlength="2" placeholder="US"></label>
                  <label class="fx-artist-field"><span class="fx-artist-field-label">${t('Дата рождения / основания', 'Birth / formation date')}</span><input id="fx-artist-begin" maxlength="20" placeholder="1985-10-08"></label>
                  <label class="fx-artist-field"><span class="fx-artist-field-label">${t('Дата завершения (если есть)', 'End date (if applicable)')}</span><input id="fx-artist-end" maxlength="20" placeholder="YYYY-MM-DD"></label>
                  <label class="fx-artist-field fx-span-2"><span class="fx-artist-field-label">${t('Краткое уточнение', 'Disambiguation')}</span><input id="fx-artist-disambiguation" maxlength="300" placeholder="${t('Например, американский певец', 'e.g. American singer')}"></label>
                  <label class="fx-artist-field fx-span-2"><span class="fx-artist-field-label">${t('Описание', 'Description')}</span><textarea id="fx-artist-description" maxlength="5000" rows="4" placeholder="${t('Кто это, чем известен, музыкальный стиль…', 'Who they are, what they are known for, musical style…')}"></textarea></label>
                  <label class="fx-artist-field fx-span-2"><span class="fx-artist-field-label">${t('Фото или изображение (HTTPS-ссылка)', 'Photo or image (HTTPS URL)')}</span><input id="fx-artist-image" type="url" maxlength="2000" placeholder="https://…"></label>
                  <label class="fx-artist-field"><span class="fx-artist-field-label">${t('Права на изображение', 'Image rights')}</span><select id="fx-artist-image-rights"><option value="unknown">${t('Не проверено', 'Not checked')}</option><option value="licensed">${t('Есть разрешение / лицензия', 'Licensed / permission granted')}</option><option value="public_domain">${t('Общественное достояние', 'Public domain')}</option><option value="user_supplied">${t('Предоставлено автором', 'User supplied')}</option><option value="not_cleared">${t('Нет разрешения', 'Not cleared')}</option></select></label>
                  <div class="fx-artist-image-note">${t('Картинку можно найти автоматически или вставить прямую HTTPS-ссылку. Перед публикацией проверь её права.', 'You can find an image automatically or paste a direct HTTPS URL. Check its rights before publishing.')}</div>
                </div>
                <div class="fx-artist-links-editor">
                  <div class="fx-artist-subheading">${t('Основные площадки', 'Main platforms')}</div>
                  <div class="fx-artist-main-links">
                    ${MAIN_PLATFORMS.map(function(platform) {
                        return '<label class="fx-artist-main-link"><span>' + platform.label + '</span><input type="url" placeholder="https://…" data-main-provider="' + platform.id + '"></label>';
                    }).join('')}
                  </div>
                  <details class="fx-artist-other-links">
                    <summary class="fx-artist-other-links-summary">${t('Другие источники', 'Other sources')}</summary>
                    <p>${t('Сюда попадут все дополнительные ссылки, которые не относятся к основным площадкам.', 'Additional links that are not part of the main platforms go here.')}</p>
                    <div class="fx-artist-other-links-list"></div>
                    <button type="button" class="fx-artist-add-link">${t('＋ Добавить источник', '＋ Add source')}</button>
                  </details>
                </div>
                <div class="fx-artist-form-grid">
                  <label class="fx-artist-field"><span class="fx-artist-field-label">${t('Проверка', 'Review status')}</span><select id="fx-artist-status"><option value="draft">${t('Черновик', 'Draft')}</option><option value="needs_review">${t('Нужна проверка', 'Needs review')}</option><option value="verified">${t('Проверен', 'Verified')}</option><option value="rejected">${t('Отклонён', 'Rejected')}</option></select></label>
                  <label class="fx-artist-field"><span class="fx-artist-field-label">${t('Видимость', 'Visibility')}</span><select id="fx-artist-visibility"><option value="private">${t('Только в управлении', 'Private / admin only')}</option><option value="public">${t('Показывать в каталоге', 'Show in catalog')}</option></select></label>
                </div>
              </div>
              <aside class="fx-artist-preview-column">
                <div class="fx-artist-preview-label">${t('ПРЕДПРОСМОТР КАРТОЧКИ', 'CARD PREVIEW')}</div>
                <article class="fx-artist-preview-card">
                  <img class="fx-artist-preview-image" alt="" />
                  <div class="fx-artist-preview-body">
                    <div class="fx-artist-preview-status"></div>
                    <h3 class="fx-artist-preview-name"></h3>
                    <div class="fx-artist-preview-meta"></div>
                    <p class="fx-artist-preview-copy"></p>
                  </div>
                </article>
                <div class="fx-artist-preview-help">${t('Предпросмотр обновляется при вводе. Публичная карточка появится только после проверки.', 'Preview updates as you type. A public card appears only after review.')}</div>
                <div class="fx-artist-lookup-result" aria-live="polite"></div>
              </aside>
            </div>
            <div class="fx-artist-editor-actions">
              <div class="fx-artist-editor-error" role="alert"></div>
              <button type="button" class="fx-artist-cancel-button">${t('Отмена', 'Cancel')}</button>
              <button type="submit" class="fx-artist-save-button">${t('Сохранить карточку', 'Save artist card')}</button>
            </div>
        `;

        var idInput = input('fx-artist-public-id', 'hidden');
        form.prepend(idInput);
        dialog.append(headingRow, form);
        overlay.appendChild(dialog);

        close.addEventListener('click', closeEditor);
        overlay.addEventListener('click', function (event) {
            if (event.target === overlay) closeEditor();
        });
        form.querySelector('.fx-artist-cancel-button').addEventListener('click', closeEditor);
        form.querySelector('.fx-artist-add-link').addEventListener('click', function () { appendOtherLinkRow(form); });
        form.querySelector('.fx-artist-auto-button').addEventListener('click', function () { autoFill(form); });
        form.addEventListener('input', function () { updatePreview(form); });
        form.querySelector('#fx-artist-type').addEventListener('change', function () {
            this.dataset.userTouched = '1';
            updatePreview(form);
        });
        form.querySelector('#fx-artist-country').addEventListener('input', function () {
            this.value = this.value.replace(/[^a-z]/gi, '').slice(0, 2).toUpperCase();
            updatePreview(form);
        });
        form.querySelector('#fx-artist-visibility').addEventListener('change', function () {
            if (this.value === 'public' && getValue(form, 'fx-artist-status') !== 'verified') {
                form.querySelector('#fx-artist-status').value = 'verified';
            }
            updatePreview(form);
        });
        form.querySelector('#fx-artist-status').addEventListener('change', function () {
            if (this.value !== 'verified') form.querySelector('#fx-artist-visibility').value = 'private';
            updatePreview(form);
        });
        form.querySelector('#fx-artist-image').addEventListener('input', function () { updatePreview(form); });
        form.addEventListener('submit', function (event) { save(form, event); });

        var values = artist || {};
        form.querySelector('#fx-artist-public-id').value = values.public_id || '';
        form.querySelector('#fx-artist-name').value = values.name || '';
        form.querySelector('#fx-artist-sort-name').value = values.sort_name || '';
        form.querySelector('#fx-artist-type').value = values.artist_type || 'unknown';
        form.querySelector('#fx-artist-country').value = String(values.country_code || '').toUpperCase();
        form.querySelector('#fx-artist-begin').value = values.begin_date || '';
        form.querySelector('#fx-artist-end').value = values.end_date || '';
        form.querySelector('#fx-artist-disambiguation').value = values.disambiguation || '';
        form.querySelector('#fx-artist-description').value = values.description || '';
        form.querySelector('#fx-artist-image').value = values.image_url || '';
        form.querySelector('#fx-artist-image-rights').value = values.image_rights_status || 'unknown';
        form.querySelector('#fx-artist-status').value = values.verification_status || 'needs_review';
        form.querySelector('#fx-artist-visibility').value = values.visibility_status || 'private';
        buildLinkRows(form, values);

        root().replaceChildren(overlay);
        document.body.classList.add('fx-artist-editor-open');
        overlay.style.display = 'flex';
        updatePreview(form);
        setTimeout(function () { form.querySelector('#fx-artist-name').focus(); }, 40);
    }

    function closeEditor() {
        var host = root();
        host.replaceChildren();
        document.body.classList.remove('fx-artist-editor-open');
    }

    function fillIfBlank(form, id, value) {
        if (value === undefined || value === null || value === '') return;
        var field = form.querySelector('#' + id);
        if (field && !String(field.value || '').trim()) field.value = String(value);
    }

    function autoFill(form) {
        var name = getValue(form, 'fx-artist-name');
        var result = form.querySelector('.fx-artist-lookup-result');
        var button = form.querySelector('.fx-artist-auto-button');
        if (!name) {
            result.textContent = t('Сначала введи имя исполнителя.', 'Enter the artist name first.');
            return;
        }
        button.disabled = true;
        result.textContent = t('Ищем подтверждённые сведения…', 'Looking up verified profile data…');
        api('/api/catalog/admin/artist-lookup?q=' + encodeURIComponent(name)).then(function (response) {
            var data = response.item || {};
            fillIfBlank(form, 'fx-artist-name', data.name);
            fillIfBlank(form, 'fx-artist-sort-name', data.sort_name);
            if (!form.querySelector('#fx-artist-type').dataset.userTouched) {
                form.querySelector('#fx-artist-type').value = data.artist_type || form.querySelector('#fx-artist-type').value;
            }
            fillIfBlank(form, 'fx-artist-country', data.country_code);
            fillIfBlank(form, 'fx-artist-begin', data.begin_date);
            fillIfBlank(form, 'fx-artist-end', data.end_date);
            fillIfBlank(form, 'fx-artist-disambiguation', data.disambiguation);
            fillIfBlank(form, 'fx-artist-description', data.description);
            fillIfBlank(form, 'fx-artist-image', data.image_url);
            if (data.image_url && !getValue(form, 'fx-artist-image-rights')) {
                form.querySelector('#fx-artist-image-rights').value = data.image_rights_status || 'unknown';
            }
            var current = readExternalLinks(form);
            var urls = Object.create(null);
            current.forEach(function (link) { urls[link.external_url.toLowerCase()] = true; });
            (Array.isArray(data.external_ids) ? data.external_ids : []).forEach(function (link) {
                var url = String(link.external_url || '').trim();
                if (!/^https:\/\/\S+$/i.test(url) || urls[url.toLowerCase()]) return;
                urls[url.toLowerCase()] = true;
                var platform = classifyLink(link);
                var mainField = platform && form.querySelector('[data-main-provider="' + platform.id + '"]');
                if (mainField && !mainField.value.trim()) {
                    mainField.value = url;
                    mainField.dataset.originalUrl = url;
                    mainField.dataset.originalId = String(link.external_id || url);
                    mainField.dataset.originalProvider = String(link.provider || platform.label);
                } else {
                    appendOtherLinkRow(form, link);
                }
            });
            result.textContent = data.confidence === 'musicbrainz_exact'
                ? t('Нашёл точное совпадение в MusicBrainz. Проверь данные и сохрани карточку.', 'Exact MusicBrainz match found. Review the details and save the card.')
                : t('Найдено совпадение по имени в музыкальном каталоге. Проверь данные перед сохранением.', 'A name match was found in a music catalogue. Review before saving.');
            updatePreview(form);
        }).catch(function (error) {
            result.textContent = String(error && error.message || error);
        }).finally(function () {
            button.disabled = false;
        });
    }

    function save(form, event) {
        event.preventDefault();
        var error = form.querySelector('.fx-artist-editor-error');
        var button = form.querySelector('.fx-artist-save-button');
        error.textContent = '';
        var name = getValue(form, 'fx-artist-name');
        if (!name) {
            error.textContent = t('Укажи имя исполнителя.', 'Enter an artist name.');
            return;
        }
        var imageUrl = getValue(form, 'fx-artist-image');
        if (imageUrl && !/^https:\/\/\S+$/i.test(imageUrl)) {
            error.textContent = t('Для изображения нужна полная HTTPS-ссылка.', 'The image must be a full HTTPS URL.');
            return;
        }
        var country = getValue(form, 'fx-artist-country').toUpperCase();
        if (country && !/^[A-Z]{2}$/.test(country)) {
            error.textContent = t('Код страны должен состоять из двух букв, например US или RU.', 'Country code must be two letters, e.g. US or RU.');
            return;
        }
        var links;
        try { links = readExternalLinks(form); }
        catch (linkError) { error.textContent = linkError.message; return; }

        var publicId = getValue(form, 'fx-artist-public-id');
        var verification = getValue(form, 'fx-artist-status');
        var visibility = getValue(form, 'fx-artist-visibility');
        if (visibility === 'public' && verification !== 'verified') {
            error.textContent = t('Для публикации сначала установи статус «Проверен».', 'Set the review status to Verified before publishing.');
            return;
        }
        var payload = {
            name: name,
            sort_name: getValue(form, 'fx-artist-sort-name'),
            artist_type: getValue(form, 'fx-artist-type') || 'unknown',
            disambiguation: getValue(form, 'fx-artist-disambiguation'),
            description: getValue(form, 'fx-artist-description'),
            country_code: country,
            begin_date: getValue(form, 'fx-artist-begin'),
            end_date: getValue(form, 'fx-artist-end'),
            image_url: imageUrl,
            image_rights_status: getValue(form, 'fx-artist-image-rights') || 'unknown',
            verification_status: verification,
            visibility_status: visibility,
            external_ids: links,
            replace_external_ids: true
        };
        button.disabled = true;
        button.textContent = t('Сохраняем…', 'Saving…');
        var path = publicId
            ? '/api/catalog/admin/artists/' + encodeURIComponent(publicId)
            : '/api/catalog/admin/artists';
        api(path, { method: publicId ? 'PUT' : 'POST', body: payload }).then(function (response) {
            var savedPublicId = response.public_id || publicId;
            closeEditor();
            if (typeof window.loadHomeCatalogArtists === 'function') window.loadHomeCatalogArtists(true);
            if (typeof window.refreshCatalogAdminAccess === 'function') window.refreshCatalogAdminAccess();
            if (savedPublicId) refreshOpenArtist(savedPublicId);
            if (typeof window.fxShowAccountToast === 'function') {
                window.fxShowAccountToast(
                    visibility === 'public'
                        ? t('Карточка сохранена и опубликована.', 'Artist card saved and published.')
                        : t('Черновик сохранён. Найти его можно в разделе «Карточки».', 'Draft saved. Find it in the Cards manager.'),
                    false
                );
            }
        }).catch(function (saveError) {
            error.textContent = String(saveError && saveError.message || saveError);
            button.disabled = false;
            button.textContent = t('Сохранить карточку', 'Save artist card');
        });
    }

    function refreshOpenArtist(publicId) {
        if (!window.SYNC_URL) return;
        fetch(String(window.SYNC_URL).replace(/\/$/, '') + '/api/catalog/artists/' + encodeURIComponent(publicId), {
            method: 'GET',
            cache: 'no-store'
        }).then(function (response) {
            return response.json().catch(function () { return {}; }).then(function (data) {
                if (!response.ok || !data || data.status !== 'ok' || !data.item) return;
                if (window.fxCatalogEntityCache) {
                    window.fxCatalogEntityCache['artist:' + publicId] = { data: data.item, loadedAt: Date.now() };
                }
                if (window.fxCatalogPage && window.fxCatalogPage.type === 'artist' &&
                    String(window.fxCatalogPage.id) === String(publicId)) {
                    window.fxCatalogPage.data = data.item;
                    window.fxCatalogPage.loading = false;
                    if (typeof window.renderFxCatalogEntityPage === 'function') window.renderFxCatalogEntityPage();
                }
            });
        }).catch(function () {});
    }

    function openEditor(publicId) {
        if (!window.fxIsCatalogAdmin) return;
        if (!publicId) {
            createEditor(null);
            return;
        }
        var host = root();
        host.replaceChildren(make('div', 'fx-artist-editor-loading', t('Загружаем карточку…', 'Loading artist card…')));
        api('/api/catalog/admin/artists/' + encodeURIComponent(publicId)).then(function (response) {
            createEditor(response.item || {});
        }).catch(function (error) {
            host.replaceChildren();
            if (typeof window.fxShowAccountToast === 'function') {
                window.fxShowAccountToast(String(error && error.message || error), true);
            } else {
                alert(String(error && error.message || error));
            }
        });
    }

    function openManager() {
        if (!window.fxIsCatalogAdmin) return;
        var overlay = make('div', 'fx-artist-editor-overlay');
        var dialog = make('section', 'fx-artist-editor-dialog fx-artist-manager-dialog');
        var heading = make('div', 'fx-artist-editor-heading-row');
        var copy = make('div', '');
        copy.append(
            make('div', 'fx-artist-editor-kicker', t('УПРАВЛЕНИЕ FX', 'FX MANAGEMENT')),
            make('h2', '', t('Карточки исполнителей', 'Artist cards')),
            make('p', '', t('Все карточки, включая черновики и личные записи.', 'All cards, including drafts and private entries.'))
        );
        var close = make('button', 'fx-artist-editor-close', '×');
        close.type = 'button';
        close.addEventListener('click', closeEditor);
        heading.append(copy, close);

        var toolbar = make('div', 'fx-artist-manager-toolbar');
        var search = input('fx-artist-manager-search', 'search', t('Поиск по имени…', 'Search by name…'), 120);
        var add = make('button', 'fx-artist-auto-button', t('＋ Новая карточка', '＋ New card'));
        add.type = 'button';
        add.addEventListener('click', function () { openEditor(''); });
        toolbar.append(search, add);

        var list = make('div', 'fx-artist-manager-list');
        var status = make('div', 'fx-artist-lookup-result', t('Загружаем карточки…', 'Loading cards…'));
        dialog.append(heading, toolbar, list, status);
        overlay.appendChild(dialog);
        root().replaceChildren(overlay);
        document.body.classList.add('fx-artist-editor-open');
        overlay.style.display = 'flex';
        close.focus();

        var requestId = 0;
        function load() {
            var id = ++requestId;
            status.textContent = t('Загружаем…', 'Loading…');
            api('/api/catalog/admin/artists?q=' + encodeURIComponent(search.value || '')).then(function (response) {
                if (id !== requestId) return;
                list.replaceChildren();
                var items = Array.isArray(response.items) ? response.items : [];
                if (!items.length) {
                    status.textContent = t('Карточек не найдено.', 'No cards found.');
                    return;
                }
                items.forEach(function (artist) {
                    var item = make('div', 'fx-artist-manager-item');
                    var image = make('img', 'fx-artist-manager-thumb');
                    image.alt = '';
                    image.loading = 'lazy';
                    image.src = artist.image_url || '';
                    image.onerror = function () { this.onerror = null; this.style.visibility = 'hidden'; };
                    var details = make('div', 'fx-artist-manager-copy');
                    details.append(
                        make('strong', '', artist.name || t('Без имени', 'Unnamed')),
                        make('small', '', [
                            artist.artist_type || 'unknown',
                            artist.verification_status || 'draft',
                            artist.visibility_status || 'private'
                        ].join(' · '))
                    );
                    var edit = make('button', 'fx-artist-manager-edit', t('Изменить', 'Edit'));
                    edit.type = 'button';
                    edit.addEventListener('click', function () {
                        closeEditor();
                        openEditor(artist.public_id);
                    });
                    item.append(image, details, edit);
                    list.appendChild(item);
                });
                status.textContent = t('Карточек: ' + items.length, 'Cards: ' + items.length) +
                    (items.length >= 100 ? t(' · показаны первые 100', ' · first 100 shown') : '');
            }).catch(function (error) {
                if (id !== requestId) return;
                status.textContent = String(error && error.message || error);
            });
        }
        var debounceId = null;
        search.addEventListener('input', function () {
            if (debounceId) window.clearTimeout(debounceId);
            debounceId = window.setTimeout(load, 220);
        });
        load();
    }

    function setAccess(enabled) {
        var buttons = document.querySelectorAll('[data-fx-artist-admin-action], [data-fx-artist-manage-action]');
        buttons.forEach(function (button) { button.style.display = enabled ? 'inline-flex' : 'none'; });
    }

    document.addEventListener('click', function (event) {
        var addButton = event.target.closest && event.target.closest('[data-fx-artist-admin-action]');
        if (addButton) {
            event.preventDefault();
            openEditor('');
            return;
        }
        var manageButton = event.target.closest && event.target.closest('[data-fx-artist-manage-action]');
        if (manageButton) {
            event.preventDefault();
            openManager();
        }
    });

    function createEditButton(publicId) {
        if (!window.fxIsCatalogAdmin) return null;
        var button = make('button', 'fx-artist-card-edit', '✎');
        button.type = 'button';
        button.title = t('Редактировать карточку', 'Edit artist card');
        button.setAttribute('aria-label', button.title);
        button.addEventListener('click', function (event) {
            event.preventDefault();
            event.stopPropagation();
            openEditor(publicId);
        });
        return button;
    }

    function makeAddButton(label, className) {
        var button = make('button', className || 'fx-artist-add-action', label || t('＋ Добавить исполнителя', '＋ Add artist'));
        button.type = 'button';
        button.setAttribute('data-fx-artist-admin-action', 'true');
        button.addEventListener('click', function () { openEditor(''); });
        return button;
    }

    document.addEventListener('keydown', function (event) {
        if (event.key === 'Escape') closeEditor();
    });

    window.fxOpenArtistEditor = openEditor;
    window.fxOpenArtistManager = openManager;
    window.fxArtistAdminSetAccess = setAccess;
    window.fxCreateArtistEditButton = createEditButton;
    window.fxCreateArtistAddButton = makeAddButton;
    window.fxCloseArtistEditor = closeEditor;
    addStyles();
})();
