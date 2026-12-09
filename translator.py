"""자막 묶음 번역 엔진. 외부 요청은 순차 처리하고 실패 시 안전하게 중단합니다."""
import re
import time
import requests

class TranslationError(Exception):
    pass

class SimpleTranslator:
    def __init__(self, session=None, sleep=time.sleep):
        self.session = session or requests.Session()
        self.sleep = sleep
        self.cache = {}  # 사용자 작업 내에서만 중복 문장 재사용

    def close(self):
        self.session.close()

    def request(self, text, src, dest):
        # 연결 재사용 및 제한된 재시도. 요청 제한 시 계속 요청하지 않습니다.
        for attempt in range(3):
            try:
                response = self.session.get('https://translate.googleapis.com/translate_a/single',
                    params={'client':'gtx','sl':src,'tl':dest,'dt':'t','q':text}, timeout=(5, 15))
                if response.status_code in (403, 429):
                    raise TranslationError('번역 서버가 요청을 제한했습니다. 잠시 후 다시 시도하세요.')
                response.raise_for_status()
                result = ''.join(x[0] for x in response.json()[0] if x[0])
                if not result.strip():
                    raise ValueError('빈 번역 응답')
                return result
            except (requests.RequestException, ValueError, TypeError, IndexError, KeyError) as exc:
                if attempt == 2:
                    raise TranslationError('번역 서버 응답 실패') from exc
                self.sleep(1 + attempt)
            finally:
                self.sleep(0.15)

    def translate_batch(self, texts, src, dest):
        if len(texts) == 1:
            return [self.request(texts[0], src, dest)]
        # 각 문장의 식별자를 붙이고 순서/개수를 검증합니다.
        markers = [f'[[{i:04d}]]' for i in range(len(texts))]
        if any(re.search(r'\[\[\d{4}\]\]', t) for t in texts):
            return [self.request(t, src, dest) for t in texts]
        joined = '\n'.join(m + ' ' + t for m, t in zip(markers, texts))
        result = self.request(joined, src, dest)
        matches = list(re.finditer(r'\[\[\s*(\d{4})\s*\]\]', result))
        if ([int(m.group(1)) for m in matches] == list(range(len(texts)))
                and not result[:matches[0].start()].strip()):
            parts = [result[m.end():matches[i+1].start() if i+1<len(matches) else len(result)].strip() for i,m in enumerate(matches)]
            if all(parts):
                return parts
        # 구분자가 변경되면 반씩 나누어 재시도합니다. 서버 오류는 분할하지 않습니다.
        mid = len(texts)//2
        return self.translate_batch(texts[:mid], src, dest) + self.translate_batch(texts[mid:], src, dest)

    def translate_subtitles(self, subtitles, src, dest, progress=lambda n: None, batch_size=20):
        texts = [s['text'].replace('\n',' ').strip() for s in subtitles]
        pending = list(dict.fromkeys(t for t in texts if t and (src,dest,t) not in self.cache))
        batch = []
        size = 0
        done = sum(not t or (src,dest,t) in self.cache for t in texts)
        counts = {}
        for t in texts:
            counts[t] = counts.get(t,0)+1
        progress(done)
        def flush():
            nonlocal done, batch, size
            if not batch: return
            values = self.translate_batch(batch, src, dest)
            for t,v in zip(batch,values):
                self.cache[src,dest,t] = v
                done += counts[t]
            progress(done)
            batch, size = [], 0
        for t in pending:
            # GET URL 길이를 제한하기 위해 UTF-8 URL 인코딩 길이 기준으로 묶습니다.
            from urllib.parse import quote
            cost = len(quote(t, safe='')) + 24
            if batch and (len(batch)>=batch_size or size+cost>4500): flush()
            if cost>4500:
                raise TranslationError('한 자막 문장이 너무 길어 번역할 수 없습니다.')
            batch.append(t); size += cost
        flush()
        # 원본 번호 및 타임스탬프를 그대로 유지합니다.
        return [dict(s, text=' '.join(self.cache[src,dest,t].splitlines()) if t else '') for s,t in zip(subtitles,texts)]
