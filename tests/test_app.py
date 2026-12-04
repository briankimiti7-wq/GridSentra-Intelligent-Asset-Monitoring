import os
from pathlib import Path
import pytest
from streamlit.testing.v1 import AppTest
@pytest.fixture(scope='module')
def app(tmp_path_factory):
    path=tmp_path_factory.mktemp('ui')
    os.environ['TECM_DATA_DIR']=str(path)
    os.environ['TECM_MODE']='laptop';os.environ['TECM_SOURCE']='demo'
    a=AppTest.from_file(str(Path(__file__).resolve().parents[1]/'app.py'),default_timeout=120)
    a.run();return a

def test_overview_starts_without_login(app):
    assert not app.exception
    assert any(s.label=='Organisation' for s in app.selectbox)
    assert not any(x.label=='Password' for x in app.text_input)

@pytest.mark.parametrize('page',['Equipment','Alerts','Trends','Reports','Maintenance','Settings','Showcase','Equipment Animations','Services','Single-line','Ask TECM'])
def test_all_pages(app,page):
    app.session_state['page']=page;app.run(timeout=120)
    assert not app.exception,[(e.message,e.stack_trace) for e in app.exception]
    assert app.title

def test_twenty_measured_visible(app):
    app.session_state['page']='Equipment';app.run(timeout=120)
    assert not app.exception
    assert any('20 measured quantities' in x.value for x in app.caption)

def test_org_switch(app):
    app.selectbox(key='organisation').select('KPLC').run(timeout=120)
    assert not app.exception
    assert any('Nairobi West' in s.options for s in app.selectbox)

def test_asset_deep_link_overrides_previous_selection(app):
    app.selectbox(key='organisation').select('KENGEN').run(timeout=120)
    app.session_state['page']='Equipment';app.session_state['target']='KENGEN-MAS-TRANSFORMER-002';app.run(timeout=120)
    choices=[x for x in app.selectbox if x.label=='Select equipment'];assert choices[0].value.endswith('002')
    app.session_state['target']='KENGEN-MAS-TRANSFORMER-003';app.run(timeout=120)
    assert [x for x in app.selectbox if x.label=='Select equipment'][0].value.endswith('003')


def test_services_card_selects_service(app):
    app.session_state['page']='Services';app.run(timeout=120)
    app.button(key='service-Condition trending').click().run(timeout=120)
    assert not app.exception
    assert app.selectbox(key='service_details').value=='Condition trending'

@pytest.mark.parametrize('category',['transformer','bushings','oltc','breakers','ctvt','arresters','relays','dc'])
def test_animation_categories(app,category):
    app.session_state['page']='Equipment Animations';app.run(timeout=120)
    key='category_Equipment Animations_KENGEN_MAS'
    app.selectbox(key=key).select(category).run(timeout=120)
    assert not app.exception
    assert any('recorded condition:' in c.value for c in app.caption)


def test_qr_link_opens_exact_asset(app):
    app.query_params['org']='KENGEN';app.query_params['asset']='KENGEN-MAS-TRANSFORMER-002';app.run(timeout=120)
    assert not app.exception
    assert app.session_state['page']=='Equipment'
    assert app.session_state['target']=='KENGEN-MAS-TRANSFORMER-002'
    app.query_params.clear()
