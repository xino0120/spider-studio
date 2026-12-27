import unittest
from server import collect, extract


class CollectorTests(unittest.TestCase):
    def test_demo(self):
        result = collect("demo", "Python")
        self.assertEqual(len(result["results"]), 2)

    def test_deduplication_and_hidden_scripts(self):
        html = "<p>押金</p><p>押金</p><script>押金示例</script>"
        result = extract(html, "押金", "demo")
        self.assertEqual(result["results"], [{"tag": "p", "text": "押金"}])

    def test_empty_keyword(self):
        with self.assertRaises(ValueError):
            collect("demo", "")


if __name__ == "__main__":
    unittest.main()
