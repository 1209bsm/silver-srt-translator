import unittest
from translator import SimpleTranslator, TranslationError

class FakeTranslator(SimpleTranslator):
    def __init__(self, corrupt=False):
        super().__init__(sleep=lambda _: None)
        self.calls = 0
        self.corrupt = corrupt
    def request(self, text, src, dest):
        self.calls += 1
        if self.corrupt and '[[' in text:
            return 'broken markers'
        return text.replace('hello', '안녕').replace('world', '세계')

class TestTranslator(unittest.TestCase):
    def test_batch_and_cache(self):
        t = FakeTranslator()
        subs = [dict(index=str(i), timestamp='00:00:00,000 --> 00:00:01,000', text=x) for i,x in enumerate(['hello','world','hello',''])]
        progress = []
        result = t.translate_subtitles(subs,'en','ko',progress.append)
        self.assertEqual([s['text'] for s in result], ['안녕','세계','안녕',''])
        self.assertEqual(t.calls,1)
        self.assertEqual(progress[-1],4)
        self.assertEqual([s['timestamp'] for s in result],[s['timestamp'] for s in subs])
        self.assertEqual([s['index'] for s in result],[s['index'] for s in subs])
        t.translate_subtitles(subs,'en','ko')
        self.assertEqual(t.calls,1)
        t.close()
    def test_fallback(self):
        t = FakeTranslator(True)
        self.assertEqual(t.translate_batch(['hello','world'],'en','ko'),['안녕','세계'])
        self.assertEqual(t.calls,3)
        t.close()
    def test_rate_limit(self):
        class Response: status_code=429
        class Session:
            def get(self,*args,**kwargs): return Response()
        t = SimpleTranslator(session=Session(),sleep=lambda _: None)
        with self.assertRaises(TranslationError): t.request('hello','en','ko')

if __name__ == '__main__': unittest.main()
