import tempfile
import unittest
from pathlib import Path
from lab import Search, calculate, chunk_text, workflow

class LabTests(unittest.TestCase):
    def test_grounded_retrieval(self):
        result = Search().answer('How many annual leave days are available?')
        self.assertEqual(result['evidence'][0]['source'], 'leave.txt')
        self.assertIn('24', result['answer'])

    def test_unrelated_abstains(self):
        self.assertEqual(Search().retrieve('Explain photosynthesis in plants'), [])

    def test_empty_corpus(self):
        with tempfile.TemporaryDirectory() as folder:
            self.assertEqual(Search(Path(folder)).retrieve('annual leave'), [])

    def test_chunk_coverage(self):
        parts = chunk_text('a b c d e f g', size=4, overlap=1)
        self.assertEqual(parts, ['a b c d', 'd e f g'])
        with self.assertRaises(ValueError):
            chunk_text('hello', 4, 4)

    def test_calculator_rejects_code(self):
        for value in ['__import__("os")', '2**1000', '[1,2]', 'True', '1e999']:
            with self.assertRaises(ValueError):
                calculate(value)

    def test_calculator_and_route(self):
        self.assertEqual(calculate('(5000 + 800) * 3'), 17400)
        self.assertEqual(workflow('calculate: 10 / 2', Search())['answer'], 5)
        with self.assertRaises(ZeroDivisionError):
            calculate('1 / 0')

    def test_input_validation(self):
        with self.assertRaises(ValueError):
            Search().retrieve('   ')

if __name__ == '__main__':
    unittest.main()
