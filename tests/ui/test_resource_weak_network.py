"""Weak-network states for community resource pages (skeleton, retry, retained list)."""
from PySide6.QtCore import QMetaObject, QObject

import pytest

from tests.unit.legacy_resource_browser import ResourceBrowser

pytestmark = pytest.mark.ui


def _page_item(browser, name):
    return browser.rootObject().findChild(QObject, name)


def test_first_load_shows_skeleton_then_retry_card_and_recovers(qtbot, monkeypatch, request):
    browser = ResourceBrowser('mod', 'Mod', 'mods', lambda *args: None, lambda *args: None)
    request.addfinalizer(browser.deleteLater)
    callbacks = []
    monkeypatch.setattr(browser, '_async', lambda key, work, done, **kwargs: callbacks.append(done))

    browser.do_search()
    page = browser.rootObject()
    assert page.property('listBusy') is True
    assert page.property('loadFailed') is False
    overlay = _page_item(browser, 'resource_list_state_overlay')
    retry_btn = _page_item(browser, 'resource_overlay_retry')
    status = _page_item(browser, 'resource_status')
    assert overlay is not None and overlay.property('visible') is True
    assert retry_btn is not None and retry_btn.property('visible') is False
    # Status strip lives in the scrolling list header (does not consume layout height).
    results_item = _page_item(browser, 'resource_results')
    assert status is not None and status.property('busy') is True
    assert results_item.property('statusBusy') is True
    assert '正在更新' in results_item.property('statusText')

    # Weak network times out on the very first load: keep list clickable, show retry card.
    callbacks[0](None)
    qtbot.wait(30)
    assert page.property('listBusy') is False
    assert page.property('loadFailed') is True
    assert browser.result_list.isEnabled() is True
    assert retry_btn.property('visible') is True
    assert browser.search_state.property('retryVisible') is True
    assert '更新失败' in browser.search_state.property('caption')

    # Clicking retry on the card triggers a fresh search.
    generation_before = browser._search_generation
    QMetaObject.invokeMethod(retry_btn, 'click')
    qtbot.wait(30)
    assert browser._search_generation == generation_before + 1
    assert len(callbacks) == 2
    assert page.property('listBusy') is True
    assert page.property('loadFailed') is False

    hit = {'source': 'modrinth', 'slug': 'sodium', 'title': 'Sodium', 'description': 'Fast'}
    callbacks[1]({'hits': [hit], 'offsets': {}, 'exhausted': {}, 'errors': {}, 'no_more': True})
    qtbot.wait(30)
    assert page.property('listBusy') is False
    assert page.property('loadFailed') is False
    assert overlay.property('visible') is False
    assert browser.result_list.isEnabled() is True


def test_refresh_failure_with_existing_list_keeps_it_usable(qtbot, monkeypatch, request):
    browser = ResourceBrowser('mod', 'Mod', 'mods', lambda *args: None, lambda *args: None)
    request.addfinalizer(browser.deleteLater)
    hit = {'source': 'modrinth', 'slug': 'existing', 'title': 'Existing'}
    browser._fill_results([hit])
    callbacks = []
    monkeypatch.setattr(browser, '_async', lambda key, work, done, **kwargs: callbacks.append(done))

    browser.do_search()
    callbacks[0](None)
    qtbot.wait(30)
    assert browser.rootObject().property('loadFailed') is False
    assert browser.result_list.isEnabled() is True
    assert browser.result_list.count() == 1
    assert '更新失败' in browser.search_state.property('caption')
    assert browser.search_state.property('retryVisible') is True


def test_search_and_pagination_use_limit_20(qtbot, monkeypatch, request):
    import launcher_app.resources.resource_catalog as catalog
    from launcher_app.ui.resource_center import RESOURCE_SEARCH_LIMIT

    calls = []

    def fake_search(source, project_type, query, order, tags='', offsets=None, exhausted=None, limit=30, game_version=None, loader=None):
        calls.append({'limit': limit, 'offsets': dict(offsets or {})})
        n = limit
        off = (offsets or {}).get('modrinth', 0)
        hits = [{'source': 'modrinth', 'slug': f'm{off + i}', 'title': f'Mod {off + i}', 'description': 'x'} for i in range(n)]
        return {'hits': hits, 'offsets': {'modrinth': off + n, 'curseforge': 0},
                'exhausted': {'modrinth': False}, 'errors': {}, 'no_more': False}

    monkeypatch.setattr(catalog, 'search_page', fake_search)
    browser = ResourceBrowser('mod', 'Mod', 'mods', lambda *args: None, lambda *args: None)
    request.addfinalizer(browser.deleteLater)
    monkeypatch.setattr(browser, '_async', lambda key, work, done, **kwargs: done(work()))

    browser.do_search()
    assert RESOURCE_SEARCH_LIMIT == 20
    assert calls[0]['limit'] == 20
    assert browser.result_list.count() == 20

    # Simulate reaching bottom of the list to load more
    browser._search_params = ('modrinth', '', 'downloads', '', None, None)
    browser._load_more()
    assert calls[1]['limit'] == 20
    assert calls[1]['offsets']['modrinth'] == 20
    assert browser.result_list.count() == 40


def test_prefetch_categories_queue_and_concurrency(qtbot, monkeypatch, request):
    from launcher_app.ui.resource_center import ResourceCenter, ResourceBrowserController

    center = ResourceCenter(auto_load_versions=False)
    request.addfinalizer(center.deleteLater)

    active_calls = []

    def fake_async(self, key, work, done, **kwargs):
        active_calls.append({'owner': self, 'done': done})

    monkeypatch.setattr(ResourceBrowserController, '_async', fake_async)
    for br in center.browsers.values():
        monkeypatch.setattr(br, '_apply_search_page', lambda result, _br=br: setattr(_br, '_fake_loaded', True) or [br.result_list.append('row')] )

    center.prefetch_categories()
    center.prefetch_categories()  # duplicate trigger must not queue extra work

    assert len(active_calls) == 2, len(active_calls)
    assert len(center._prefetch_queue) == 3

    # Drain all queued work by completing active requests until nothing remains.
    started_owners = [c['owner'] for c in active_calls]
    rounds = 0
    while active_calls and rounds < 30:
        rounds += 1
        call = active_calls.pop(0)
        call['done']({'hits': [], 'offsets': {}, 'exhausted': {'modrinth': True}, 'errors': {}, 'no_more': True})
        for c in active_calls:
            if c['owner'] not in started_owners:
                started_owners.append(c['owner'])

    assert rounds < 30
    assert len(started_owners) == 5, len(started_owners)
    assert len({id(x) for x in started_owners}) == 5
    assert len(center._prefetch_running) == 0
    assert len(center._prefetch_queue) == 0


def test_favorites_page_never_shows_network_loading_card(qtbot, request):
    fav = ResourceBrowser('mod', '收藏', 'mods', lambda *args: None, lambda *args: None, favorite_mode=True)
    request.addfinalizer(fav.deleteLater)
    page = fav.rootObject()
    overlay = _page_item(fav, 'resource_list_state_overlay')
    assert overlay is not None
    assert overlay.property('visible') is False

    # Even if listBusy were toggled, favorites should not render skeleton/loading cards.
    inner = page.findChild(QObject, 'resource_list_state_overlay')
    assert inner.property('visible') is False

    community = ResourceBrowser('mod', 'Mod', 'mods', lambda *args: None, lambda *args: None, favorite_mode=False)
    request.addfinalizer(community.deleteLater)
    callbacks = []
    monkeypatch_async(community, callbacks)
    community.do_search()
    assert community.rootObject().property('listBusy') is True
    ov = _page_item(community, 'resource_list_state_overlay')
    assert ov.property('visible') is True


def monkeypatch_async(browser, callbacks):
    browser._async = lambda key, work, done, **kwargs: callbacks.append(done)
