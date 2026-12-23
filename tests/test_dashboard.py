from streamlit.testing.v1 import AppTest
from src.preprocessing import ROOT


def test_navigation_and_reset():
    app = AppTest.from_file(str(ROOT/"app.py"),default_timeout=120).run()
    assert not app.exception and len(app.metric)==10
    for label in app.sidebar.radio[0].options[1:]:
        app.sidebar.radio[0].set_value(label).run()
        assert not app.exception and app.title[0].value==label
    app.sidebar.radio[0].set_value("Executive Overview").run()
    app.multiselect[0].select("Books").run()
    assert int(app.metric[1].value.replace(",","")) < 1000
    app.multiselect[1].select("Laptop").run()
    assert app.info and not app.exception
    app.button[0].click().run()
    assert not app.exception and app.metric[1].value=="1,000"
