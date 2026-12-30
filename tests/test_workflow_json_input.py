import unittest
from workflow.json_input import load_json


class StrictJSONTests(unittest.TestCase):
    def test_duplicate_nested_keys_and_nonfinite_numbers(self):
        for value in ('{"x":1,"x":2}', '{"x":{"y":1,"y":2}}', '{"x":NaN}', '{"x":Infinity}'):
            with self.assertRaises(ValueError):
                load_json(value)
        self.assertEqual(load_json(b'{"x":[1,true,null]}'), {"x":[1,True,None]})
