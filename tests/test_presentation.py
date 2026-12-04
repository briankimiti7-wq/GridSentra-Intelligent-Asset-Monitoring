import pytest
from html import unescape
from PIL import Image
from tecm.presentation import EQUIPMENT,photo_path,selected_presentation,select_overview_asset
from tecm.animations import ANIMATIONS,animation_html
from tecm.config import Config
from tecm.db import Store
from tecm.service import seed,snapshot
from tecm.services_content import SERVICES

@pytest.fixture(scope='module')
def site_snapshot(tmp_path_factory):
    store=Store(Config(tmp_path_factory.mktemp('presentation')),'KENGEN');seed(store)
    return snapshot(store,'MAS')

@pytest.mark.parametrize('category',list(EQUIPMENT))
def test_each_category_has_image_scoped_facts_and_animation(category,site_snapshot):
    with Image.open(photo_path(category)) as image:
        assert image.format=='PNG' and image.width>=512 and image.height>=512
        assert 'A' in image.getbands()
    a=next(a for a in site_snapshot['assets'] if a['category']==category)
    assert select_overview_asset(site_snapshot['assets'],a['id'])['id']==a['id']
    presentation=selected_presentation(a)
    assert len(presentation['facts'])==3
    assert all(f['code'] in {p['code'] for p in a['points']} for f in presentation['facts'])
    assert presentation['legend'] and presentation['unit']
    html=animation_html(category,'data:image/png;base64,test')
    assert ANIMATIONS[category]['title'] in unescape(html)
    assert 'requestAnimationFrame(frame)' in html
    assert 'no equipment commands are sent' in html
    assert all(word not in html for word in ('<button','play-button','pause-button','replay-button'))

def test_all_individual_assets_are_selectable(site_snapshot):
    for asset in site_snapshot['assets']:
        assert select_overview_asset(site_snapshot['assets'],asset['id'])['id']==asset['id']
    assert select_overview_asset([],None) is None
    assert select_overview_asset(site_snapshot['assets'],'KPLC-NAW-OTHER')['id'].startswith('KENGEN-MAS-')

def test_non_transformers_never_use_transformer_readings(site_snapshot):
    dc=next(a for a in site_snapshot['assets'] if a['category']=='dc')
    meta=selected_presentation(dc)
    assert [f['code'] for f in meta['facts']]==['string_v','string_i','cell_temp']
    assert meta['unit']=='V'
    assert 'top_oil' not in meta['trend']

def test_five_agreed_services():
    assert len(SERVICES)==5
    assert set(SERVICES)=={'Early fault detection','Condition trending','Data-quality validation','Evidence-based assessment','Alerts and follow-up'}
