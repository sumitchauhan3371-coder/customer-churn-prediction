from unittest import TestCase
from streamlit.testing.v1 import AppTest


class Dashboard(TestCase):
    def test_controls(self):
        app = AppTest.from_file("app.py", default_timeout=25).run()
        self.assertFalse(app.exception)
        self.assertEqual(app.metric[0].value, "73 / 99")
        app.slider(key="limit").set_value(50).run()
        self.assertEqual(app.metric[0].value, "49 / 99")
        app.number_input(key="cost").set_value(0).run()
        self.assertEqual(app.metric[4].value, "2,450.00")
        for page in ["Customer review","Risk simulator","Batch scoring","Model checks"]:
            app.radio(key="page").set_value(page).run()
            self.assertFalse(app.exception, page)
            if page == "Customer review":
                app.text_input[0].set_value("C2350").run()
                self.assertEqual(app.metric[0].value,"1")
                app.text_input[0].set_value("missing").run()
                self.assertTrue(app.info)
            if page == "Risk simulator":
                app.number_input(key="C2350_complaint").set_value(0).run()
                self.assertNotEqual(app.metric[0].value,app.metric[1].value)
                app.button[0].click().run()
                self.assertEqual(app.metric[0].value,app.metric[1].value)
            if page == "Batch scoring":
                self.assertEqual(len(app.dataframe[0].value), 3)
