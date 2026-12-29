"""논문 요약이나 공부 자료의 HTML을 브라우저로 렌더링해 문장 목록을 뽑고, 기계적으로 확인할 수 있는 규칙을 검사함.

  check_mechanical.py 자료.html 페이지수 문장목록.txt [--pdf 자료.pdf] [--study]

--study는 공부 자료의 문체와 [그림 C-N] 번호 형식에 맞춰 검사함.

위반: 바로 고쳐야 하는 항목. 확인: 문맥을 읽고 판단해야 하는 항목.
HTML 조건: 페이지는 <section class="page">, tooltip은 data-tip 속성, 그림 설명은 figcaption, 표 설명은 class="tcap", 본문은 li로 작성함.
공부 자료는 본문을 p로, 그림과 표의 캡션을 figcaption과 caption으로 작성함.
"""
import glob, html.parser, os, re, subprocess, sys, tempfile

# 다른 브라우저를 쓰려면 환경 변수 CHROME에 실행 파일 경로를 적음
CHROME = os.environ.get('CHROME') or (sorted(glob.glob(os.path.expanduser(
    '~/.cache/ms-playwright/chromium_headless_shell-*/*/chrome-headless-shell'))) or ['chromium'])[-1]
PROBE = '''<script>document.fonts.ready.then(()=>{document.querySelectorAll(".page").forEach(p=>{const t=p.getBoundingClientRect().top;let m=0;
p.querySelectorAll("*").forEach(e=>{if(!e.closest("svg")||e.tagName=="svg")m=Math.max(m,e.getBoundingClientRect().bottom-t)});
p.dataset.bottom=m.toFixed(1);p.dataset.limit=(p.clientHeight-parseFloat(getComputedStyle(p).paddingBottom)).toFixed(1);
p.querySelectorAll("svg text").forEach(e=>{e.dataset.px=(parseFloat(getComputedStyle(e).fontSize)*Math.hypot(e.getScreenCTM().a,e.getScreenCTM().b)).toFixed(1)});
p.querySelectorAll("p,li,td,th,figcaption,caption").forEach(e=>{e.dataset.px=parseFloat(getComputedStyle(e).fontSize).toFixed(1)})})});</script></body>'''
BLOCK = {'li', 'td', 'th', 'figcaption', 'caption', 'h1', 'h2', 'h3', 'div', 'text', 'p'}


class Doc(html.parser.HTMLParser):
    """화면에 나온 순서대로 (쪽, 종류, 글자 크기, 글)을 모음."""
    def __init__(self):
        super().__init__(); self.rows, self.stack, self.page, self.skip, self.pages = [], [], 0, 0, []
    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag in ('script', 'style', 'title'): self.skip += 1
        if tag in ('section', 'div', 'article') and 'page' in a.get('class', '').split():
            self.page += 1; self.pages.append((float(a['data-bottom']), float(a['data-limit'])))
        if a.get('data-tip'): self.rows.append([self.page, 'tooltip', None, a['data-tip']])
        if tag in ('figure', 'table', 'ul'): self.rows.append([self.page, '<' + tag + '>', None, ''])
        if tag in BLOCK:
            kind = a.get('class', '') or tag if tag == 'div' else {'text': '그림 라벨', 'figcaption': '캡션', 'caption': '캡션'}.get(tag, tag)
            row = [self.page, '캡션' if kind == 'tcap' else kind, float(a['data-px']) if 'data-px' in a else None, '']
            self.rows.append(row); self.stack.append((tag, row))
    def handle_endtag(self, tag):
        if tag in ('script', 'style', 'title'): self.skip -= 1
        if self.stack and tag == self.stack[-1][0]: self.stack.pop()
    def handle_data(self, d):
        if not self.skip and self.stack: self.stack[-1][1][3] += d


def main(path, npages, out, pdf=None, study=False):
    src = open(path, encoding='utf-8').read()
    with tempfile.TemporaryDirectory() as tmp:
        f = os.path.join(tmp, 'm.html'); open(f, 'w', encoding='utf-8').write(src.replace('</body>', PROBE))
        dom = subprocess.run([CHROME, '--no-sandbox', '--disable-gpu', '--window-size=1200,2000', '--virtual-time-budget=3000',
                              '--dump-dom', 'file://' + f], capture_output=True, text=True).stdout
    d = Doc(); d.feed(dom)
    rows = [[p, k, s, re.sub(r'\s+', ' ', t).strip()] for p, k, s, t in d.rows]
    text = [r for r in rows if r[3]]
    with open(out, 'w', encoding='utf-8') as g:
        last = 0
        for p, k, s, t in text:
            if p != last: g.write(f'\n=== {p}페이지 ===\n'); last = p
            g.write(f'[{k}] {t}\n')
    bad, ask = [], []
    B = lambda rule, r, why: bad.append((rule, r[0], why, r[3][:110]))
    A = lambda rule, r, why: ask.append((rule, r[0], why, r[3][:110]))

    # 쪽수, 넘침, 글자 크기 (8장, 9장, 7-2)
    if len(d.pages) != npages: bad.append(('8', 0, f'페이지 {len(d.pages)}장, 지정 분량 {npages}장', ''))
    for i, (b, l) in enumerate(d.pages, 1):
        if b > l + 0.5: bad.append(('9', i, f'하단 {b}px, 기준 {l}px 넘침', ''))
    if pdf:
        n = int(re.search(r'Pages:\s+(\d+)', subprocess.run(['pdfinfo', pdf], capture_output=True, text=True).stdout)[1])
        if n != npages: bad.append(('9', 0, f'PDF {n}장, 지정 분량 {npages}장', ''))
        names = subprocess.run(['pdffonts', pdf], capture_output=True, text=True).stdout.split('\n')[2:]
        fonts = sorted({re.sub(r'^[A-Z]{6}\+|-.*', '', n.split()[0]) for n in names if n.strip()})
        fonts = [f for f in fonts if f != 'STIXTwoMath' and not re.search('Mono|Consolas|Courier|Cousine', f)]   # 수식 기호와 코드 글꼴은 제외함
        if len(fonts) != 1: bad.append(('9', 0, f'글꼴이 섞임: {", ".join(fonts)}', ''))
        elif fonts[0] not in ('NotoSerifKR', 'Pretendard'): ask.append(('9', 0, f'사용자가 지정한 글꼴인지: {fonts[0]}', ''))
    for r in text:
        if r[2] and r[2] < {'그림 라벨': 14, 'li': 18}.get(r[1], 16): B('7-2, 9', r, f'글자 크기 {r[2]}px')
    if re.search(r'src="https?://|<link[^>]*href="https?://|url\(["\']?https?://', src): bad.append(('9', 0, '외부 파일을 불러옴', ''))

    if study: return report(d, *check_study(text, bad, ask))

    # 소제목 뒤에 도입 문장이 없음 (4-1, 7-1)
    flow = [r for r in rows if r[1] in ('h2', 'h3', '<figure>', '<table>', '캡션', 'li', 'insight', 'head')]
    for a, b in zip(flow, flow[1:]):
        if a[1] == 'h3' and b[1] in ('<figure>', '<table>', '캡션'): B('4-1, 7-1', a, '소제목 바로 뒤에 그림이나 표가 나옴')

    # 번호 순서와 그림, 표 설명의 첫 문장 (7-1, 10-1)
    for name in ('그림', '표'):
        nums = [int(m[1]) for r in text if r[1] == '캡션' and (m := re.match(name + r' (\d+)\.', r[3]))]
        if nums != list(range(1, len(nums) + 1)): bad.append(('10-1', 0, f'{name} 번호가 순서대로가 아님 {nums}', ''))
        for n in nums:
            josa = '은' if str(n)[-1] in '013678' else '는'
            if not any(r[3].startswith(f'[{name} {n}]{josa} ') for r in text if r[1] == 'li'):
                bad.append(('7-1', 0, f'"[{name} {n}]{josa}"으로 시작하는 설명이 없음', ''))

    # 문장 규칙 (4-1, 5장, 6장, 7-3)
    never = [('5-3', r'[·ㆍ‧•∙・`]', '쓰지 않는 문장부호'), ('5-3', r'\$[^$]+\$|\bmax\(|\bmin\(', '수식 표기'),
             ('4-1', r'\d-\d+절|\d장에서|(?:앞|뒤) 절', '절 번호나 절 위치 참조'),
             ('4-1', r'(?:논문\s*)?(?:Figure|Fig\.|Table|Section|Algorithm|Equation)\s*\d', '논문 위치 참조'),
             ('5-1', r'(?:습니다|한다|이다|된다|않는다)\.', '종결어미'), ('5-1', r'했으나|했으며|했고|였으며|었으며|았으며', '과거형 연결어미'),
             ('5-1', r'다음으로|이어서|마지막으로|최종적으로|그 다음|먼저,', '기계적 순서 접속어'),
             ('5-1', r'(?<![가-힣])(?:이를|이는|이로 인해|이로써|이에|이 과정|이 경우|이처럼|이와 같이|이와 함께|이들|이 중|이러한|이때|해당)(?=[ ,]|한 |하여)', '가리키는 대상이 모호한 말'),
             ('5-1', r'함으로써|함으로서|됨으로써|임으로써|으로서|하고자 함|수 있게 됨|하는 한편|을 거쳐|분포함|분포하며|경향을 보임|수준을 유지함|공존|구체적으로|회수함|산출함|산출한|계측|대조함', '번역투나 금지 표현'),
             ('5-2', '|'.join('완벽 심각 정밀 정교 극대화 압도 막대한 극심 극히 원천 획기적 방대 폭넓은 지배적 대폭 탁월 경직 다각도 심층 유기적 핵심적 일관되게 과도하게 체계적 입증 무결성 통합적 일괄 선도적'.split()), '과장 표현')]
    maybe = [('5-4', r'크게|충분히|상당히|훨씬|매우|(?<![가-힣])(?:높음|낮음|많음|적음)$', '기준이 없는 정도 표현인지'),
             ('7-3', r'\d\s*~\s*\d[\d.]*\s*(?:%|배|bit|ms|us)', '값을 범위로 묶은 표현인지'), ('7-3', r'(?<![\d.])\d+\.\d{3,}', '소수 셋째 자리 이상'),
             ('6-1', '|'.join('주기 발행 규격 종단 처리량 데이터셋 양자화 절삭 반올림 채널 호스트 코어 캐시 레지스터 레이어 커널 레이아웃 시퀀스 병렬성 트레이드오프 가중치 정점 내적 민감도 상한 메모리 하드웨어 시뮬레이터 비트 접근 병목 지연'.split()), '영어로 쓰는 용어인지'),
             ('5-4', r'고름|(?<![가-힣])둠|올림|남김|모음|맡음|따라감|피함|옮김', '일상 동사인지')]
    for r in text:
        if r[1] in ('hdr', 'title', 'meta', 't'): continue
        for rule, pat, why in never:
            if m := re.search(pat, r[3]): B(rule, r, f'{why}: {m[0]}')
        for rule, pat, why in maybe:
            if m := re.search(pat, r[3]): A(rule, r, f'{why}: {m[0]}')
        for m in re.findall(r'\(([^)]*)\)', r[3]):
            if not re.fullmatch(r'[A-Z][A-Za-z0-9-]*|[a-z]+[A-Z][A-Za-z]*|%|[a-zµ]+', m): A('6-3', r, f'필요한 괄호인지: ({m})')
    body = ' '.join(r[3] for r in text)
    for ab in dict.fromkeys(re.findall(r'\(([A-Za-z]*[A-Z][A-Za-z]*[A-Z][A-Za-z]*)\)', body)):
        if len(re.findall(rf'(?<![A-Za-z]){ab}(?![a-z])', body)) == 1: ask.append(('6-3', 0, f'정의한 뒤 다시 쓰지 않는 약어: {ab}', ''))

    return report(d, bad, ask)


def check_study(text, bad, ask):
    """공부 자료 가이드라인의 문장 규칙과 그림, 표 번호를 확인함. 적힌 절 번호도 공부 자료 가이드라인 기준임."""
    body = [r for r in text if r[1] not in ('hdr', 'title', 'meta', 't') and not re.match('출처|참고 문헌', r[3])]
    for r in body:
        if r[1] == 'p' and r[2] and r[2] < 18: ask.append(('9', r[0], f'본문이 18px보다 작음: {r[2]}px', r[3][:110]))

    # 번호 순서와 그림, 표 아래 설명의 첫 문장 (7-1)
    for name in ('그림', '표'):
        nums = [(int(m[1]), int(m[2])) for r in body if r[1] == '캡션' and (m := re.match(rf'\[?{name} (\d+)-(\d+)', r[3]))]
        for c in sorted({c for c, _ in nums}):
            seq = [n for k, n in nums if k == c]
            if seq != list(range(1, len(seq) + 1)): bad.append(('7-1', 0, f'{c}장의 {name} 번호가 순서대로가 아님 {seq}', ''))
        for c, n in nums:
            josa = '은' if str(n)[-1] in '013678' else '는'
            if not any(r[3].startswith(f'[{name} {c}-{n}]{josa} ') for r in body if r[1] != '캡션'):
                bad.append(('7-1', 0, f'"[{name} {c}-{n}]{josa}"으로 시작하는 설명이 없음', ''))

    # 가장 많이 쓴 종결어미와 다른 문장 (5-1)
    ends = [(r, m[0]) for r in body for m in re.finditer(r'[가-힣]{1,6}[다함임됨음](?=\.(?:\s|$))', r[3])]
    style = lambda w: '경어체' if w.endswith('니다') else '평서체' if w.endswith('다') else '개조식'
    count = {s: sum(style(w) == s for _, w in ends) for s in ('경어체', '평서체', '개조식')}
    main_style = max(count, key=count.get)
    for r, w in ends:
        if style(w) != main_style: bad.append(('5-1', r[0], f'종결어미가 {main_style}와 다름: {w}', r[3][:110]))

    never = [('5-4', r'[·ㆍ‧•∙・`]', '쓰지 않는 문장부호'), ('5-4', r'\$[^$]+\$', '수식 표기'),
             ('5-1', r'했으나|했으며|했고|였으며|었으며|았으며', '과거형 연결어미'),
             ('5-1', r'다음으로|이어서|마지막으로|최종적으로|그 다음|(?<![가-힣])먼저,', '기계적 순서 접속어'),
             ('5-1', r'(?<![가-힣])(?:이를|이는|이로 인해|이로써|이에 따라|이에 대한|이에 대해|이 과정|이 경우|이처럼|이와 같이|이와 함께|이들|이 중|이러한|이때|해당)(?=[ ,]|한 |하여)', '가리키는 대상이 모호한 말'),
             ('5-1', r'함으로써|함으로서|됨으로써|임으로써|으로서|하고자 |수 있게 [되됩]|하는 한편|을 거쳐|를 거쳐|분포[함하합]|경향을 보[이입]|수준을 유지|공존|구체적으로|좋은 예시|(?:회수|산출|계측|대조)[함하합]', '번역투나 금지 표현'),
             ('5-3', '|'.join('완벽 심각 정밀 정교 극대화 압도 막대한 극심 극히 원천 획기적 방대 폭넓은 지배적 대폭 탁월 경직 다각도 심층 유기적 핵심적 일관되게 과도하게 체계적 입증 무결성 통합적 일괄 선도적'.split()), '과장 표현'),
             ('5-2', r'맞물|채점|골라 둡|골라 둔|밀어[내냅]|따라가지 못|부딪|덜어[내냅]|쪼[개갭갠]|뭉뚱그|잘라 [내냅낸]|우겨 넣|얼버무|끊김 없이|가림막|희석|옅어|병목 충돌', '비유나 구어 표현'),
             ('6-3', r'\(\[(?:그림|표) ', '괄호 안의 그림, 표 참조')]
    maybe = [('1-2', r'뒤 (?:절|장)|다음 (?:절|장)|뒤에서|나중에', '뒤 내용을 미리 사용한 문장인지'),
             ('4-1', r'(?:아래|다음) (?:그림|표)[은는]', '그림이나 표를 앞에서 예고하는 문장인지'),
             ('5-3', r'크게|충분히|기대만큼|상당히|훨씬|매우', '기준이 없는 정도 표현인지'),
             ('6-1', '|'.join('발행 규격 종단 처리량 데이터셋 양자화 절삭 반올림 채널 호스트 레지스터 레이어 커널 레이아웃 시퀀스 병렬성 트레이드오프 가중치 정점 내적 민감도 시뮬레이터'.split()), '영어로 쓰는 용어인지')]
    for r in body:
        for rule, pat, why in never:
            if m := re.search(pat, r[3]): bad.append((rule, r[0], f'{why}: {m[0]}', r[3][:110]))
        for rule, pat, why in maybe:
            if m := re.search(pat, r[3]): ask.append((rule, r[0], f'{why}: {m[0]}', r[3][:110]))
        for m in re.findall(r'\(([^)]*[가-힣][^)]*)\)', r[3]) if r[1] in ('p', 'li') else []:
            ask.append(('6-3', r[0], f'필요한 괄호인지: ({m})', r[3][:110]))
    return bad, ask


def report(d, bad, ask):
    print(f'페이지 하단: {", ".join(str(b) for b, _ in d.pages)}px (기준 {d.pages[0][1] if d.pages else "-"}px)')
    for name, L in (('위반', bad), ('확인', ask)):
        print(f'\n## {name} {len(L)}건')
        for rule, p, why, t in L: print(f'- {rule} | {p or "-"}페이지 | {why}' + (f' | {t}' if t else ''))
    return 1 if bad else 0


if __name__ == '__main__':
    study = '--study' in sys.argv; a = [x for x in sys.argv[1:] if x != '--study']; pdf = a[a.index('--pdf') + 1] if '--pdf' in a else None
    sys.exit(main(a[0], int(a[1]), a[2], pdf, study))
