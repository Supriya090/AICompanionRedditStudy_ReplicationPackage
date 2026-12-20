import unittest
from unittest.mock import patch
from study import classify_post, validate
from agreement import score
from local_model import predict


class Study(unittest.TestCase):
    def test_rules(self):
        self.assertFalse(classify_post(dict(title='one two three four'), 'tier1')['included'])
        p = dict(title='one two three four five')
        self.assertTrue(classify_post(p,'tier1')['included'])
        self.assertFalse(classify_post(p,'tier2')['included'])
        p['link_flair_text'] = 'Bug report'
        self.assertFalse(classify_post(p,'tier1')['included'])
        p['title'] = 'My chatbot remembers our rituals'
        for tier in ('tier1','tier2'):
            self.assertTrue(classify_post(p,tier)['included'])

    def test_agreement(self):
        self.assertEqual(score([('y','y'),('n','n')])[0],1)
        self.assertEqual(score([('y','n'),('n','y')])[0],-1)

    @patch('local_model.ask',return_value='NOT_RELEVANT')
    def test_skip(self,ask):
        r = predict(dict(id='fiction'),'both')
        self.assertEqual(ask.call_count,1)
        r['rq1_code'] = '1.3'
        with self.assertRaises(ValueError):
            validate(r)
