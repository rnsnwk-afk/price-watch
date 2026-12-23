import json
import sys
import unittest
from contextlib import closing, redirect_stderr, redirect_stdout
from decimal import Decimal as D
from io import StringIO
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1]))
import pricewatch as pw


def ld(data):
    return f'<script type="application/ld+json">{json.dumps(data)}</script>'


class Numbers(unittest.TestCase):
    def test_formats(self):
        for text, want in {"1 299 990 ₸": "1299990", "1\u00a0299,50": "1299.50", "1,299.50": "1299.50", "1.299,50": "1299.50", "12.990": "12990", "12,5": "12.5", "0.500": "0.500", "$1,299": "1299", "1.299.000 ₸": "1299000", "Цена: 499 р.": "499"}.items():
            self.assertEqual(pw.number(text), D(want), text)
        for text in ("", "нет", "0", None, True):
            self.assertIsNone(pw.number(text))

    def test_money(self):
        self.assertEqual(pw.money(D("1299990"), "KZT"), "1\u00a0299\u00a0990\u00a0₸")
        self.assertEqual(pw.money(D("12.5"), "USD"), "12,50\u00a0$")


class Extract(unittest.TestCase):
    def test_json_ld(self):
        o = pw.extract(ld({"@context": "x", "@graph": [{"@type": "Product", "offers": {"@type": "Offer", "price": "1299.000", "priceCurrency": "KZT", "availability": "https://schema.org/InStock"}}]}))
        self.assertEqual((o.price, o.currency, o.available), (D("1299"), "KZT", True))

    def test_related_products_ignored(self):
        self.assertEqual(pw.extract(ld({"@type": "Product", "isRelatedTo": {"@type": "Product", "offers": {"@type": "Offer", "price": 1}}, "offers": {"price": 500}})).price, D(500))

    def test_cheapest_available(self):
        o = pw.extract(ld({"@type": "Product", "offers": [{"@type": "Offer", "price": 10, "availability": "OutOfStock"}, {"@type": "Offer", "price": 30}, {"@type": "Offer", "price": 20}]}))
        self.assertEqual((o.price, o.available), (D(20), True))

    def test_other_markup(self):
        self.assertEqual(pw.extract('<span itemprop="price">12 990 ₸</span><meta itemprop="priceCurrency" content="KZT">').price, D(12990))
        self.assertEqual(pw.extract('<span itemprop="price" content="12.99">x</span>').price, D("12.99"))
        self.assertEqual(pw.extract('<meta property="product:price:amount" content="77.5"><meta property="product:price:currency" content="EUR">').currency, "EUR")
        self.assertEqual(pw.extract('<b class="price">5&nbsp;400 ₸</b>', r'class="price">([^<]+)<').price, D(5400))

    def test_nothing(self):
        for page in ("", "<p>500 ₸</p>", '<script type="application/ld+json">{битый</script>', ld({"@type": "Offer", "price": ""}), ld([None, 5, "x"])):
            with self.assertRaises(pw.PriceError):
                pw.extract(page)


class Watching(unittest.TestCase):
    def setUp(self):
        self.db = pw.connect(":memory:")
        self.addCleanup(self.db.close)
        self.item, self.sent, self.page = pw.Item("Чай", "https://a.b/1", D(900)), [], ""

    def step(self, page, ok=True):
        def fetch(url):
            if page is None:
                raise pw.PriceError("нет связи")
            return ld({"@type": "Offer", "priceCurrency": "KZT"} | page)

        self.sent.clear()
        with redirect_stdout(StringIO()), redirect_stderr(StringIO()):
            return pw.check([self.item], self.db, 0, fetch, lambda t: ok and (self.sent.append(t) or True))

    def test_story(self):
        self.step({"price": 1000}); self.assertEqual(self.sent, [])
        self.step({"price": 1000}); self.assertEqual(self.sent, [])
        self.step({"price": 1200}); self.assertIn("подорожал на 20%", self.sent[0])
        self.step({"price": 900}); self.assertIn("подешевел на 25%", self.sent[0]); self.assertIn("цель достигнута", self.sent[0])
        self.step({"price": 900, "availability": "OutOfStock"}); self.assertIn("нет в наличии", self.sent[0])
        self.step({"price": 900}); self.assertIn("снова в наличии", self.sent[0])

    def test_goal_on_first_check(self):
        self.step({"price": 800})
        self.assertIn("не выше вашей цели", self.sent[0])

    def test_message_waits_for_telegram(self):
        self.step({"price": 1000}); self.step({"price": 500}, ok=False)
        self.step({"price": 500})
        self.assertEqual(len(self.sent), 1)
        self.assertIn("подешевел", self.sent[0])

    def test_failures(self):
        self.step({"price": 1000})
        for n in range(1, 5):
            self.assertEqual(self.step(None), 1)
            self.assertEqual(len(self.sent), int(n == 3))
        self.step({"price": 1000}); self.assertEqual(self.sent, [])

    def test_report(self):
        self.item.name = "<b>Чай</b>"
        self.step({"price": 1000}); self.step({"price": 950})
        page = pw.report([self.item, pw.Item("Новый", "https://a.b/2")], self.db)
        self.assertNotIn("<b>Чай", page)
        self.assertIn("ниже, чем когда-либо", page)
        self.assertIn("Цены пока нет", page)


class Config(unittest.TestCase):
    def test_example(self):
        items = pw.read_config(Path(pw.__file__).with_name("prices.example.toml"))
        self.assertEqual(items[0].below, D(45000))


if __name__ == "__main__":
    unittest.main()
