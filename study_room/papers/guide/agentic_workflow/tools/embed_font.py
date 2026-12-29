"""자료에 나오는 글자만 뽑은 글꼴을 HTML 안에 넣음. 글꼴이 없는 컴퓨터에서도 같은 모양으로 보이고, 외부 파일도 필요 없음.

  embed_font.py 자료.html [--font pretendard]

기본 글꼴은 Noto Serif KR이며, 문장을 고칠 때마다 PDF를 만들기 전에 다시 실행함.
본문 글꼴에 없는 수식 기호는 STIX Two Math로 표시함. monospace로 지정한 코드의 영문과 숫자는 원래 글꼴을 유지함.
글꼴 원본은 study_room/fonts/에 두고, 없으면 내려받음. fontTools와 brotli(또는 brotlicffi)가 필요함.
"""
import argparse, base64, html, io, os, re, unicodedata, urllib.request

from fontTools.subset import Options, Subsetter
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont

FOLDER = os.path.join(os.path.dirname(os.path.abspath(__file__)), '../../../../fonts')
PRETENDARD = 'https://raw.githubusercontent.com/orioncactus/pretendard/main/packages/pretendard/dist/public/static/alternative/'
FONTS = {  # 이름: (CSS 이름, 대체 글꼴, {굵기: (파일, 내려받을 주소)})
    'notoserifkr': ('Noto Serif KR', 'serif', {w: ('NotoSerifKR-VF.ttf', 'https://raw.githubusercontent.com/google/fonts/main/ofl/notoserifkr/NotoSerifKR%5Bwght%5D.ttf') for w in (400, 700)}),
    'pretendard': ('Pretendard', 'sans-serif', {400: ('Pretendard-Regular.ttf', PRETENDARD + 'Pretendard-Regular.ttf'),
                                               700: ('Pretendard-Bold.ttf', PRETENDARD + 'Pretendard-Bold.ttf')})}
MATH = ('STIX Two Math', 'STIXTwoMath-Regular.ttf', 'https://raw.githubusercontent.com/google/fonts/main/ofl/stixtwomath/STIXTwoMath-Regular.ttf')
BLOCK = re.compile(r'<!-- 아래는 글꼴 데이터이므로 읽지 않음 -->\n<style id="embedded-font">.*?</style>\n', re.S)


def subset(name, url, weight, chars, label):
    path = os.path.join(FOLDER, name)
    if not os.path.exists(path):
        os.makedirs(FOLDER, exist_ok=True)
        data = urllib.request.urlopen(url, timeout=120).read()
        open(path, 'wb').write(data)
    font = TTFont(path)
    missing = [c for c in chars if ord(c) not in font.getBestCmap()]
    opt = Options(); opt.layout_features = ['*']; opt.name_IDs = ['*']
    s = Subsetter(opt); s.populate(unicodes=[ord(c) for c in chars]); s.subset(font)
    if 'fvar' in font: font = instantiateVariableFont(font, {'wght': weight})
    font['name'].setName(f"{label.replace(' ', '')}-{'Bold' if weight == 700 else 'Regular'}", 6, 3, 1, 0x409)
    font.flavor = 'woff2'
    out = io.BytesIO(); font.save(out)
    return out.getvalue(), missing


def main(path, key):
    label, generic, weights = FONTS[key]
    src = BLOCK.sub('', open(path, encoding='utf-8').read())
    family = f'"{label}", "{MATH[0]}", {generic}'

    def replace(m):
        names = [n for n in re.split(r'\s*,\s*', m[2].strip()) if n.strip('"\'') not in {f[0] for f in FONTS.values()} | {MATH[0]}]
        if 'inherit' in names: return m[0]
        return m[1] + (', '.join(names[:-1] + [f'"{label}"', 'monospace']) if names[-1] == 'monospace' else family)

    # font-family와, 글자 크기 뒤에 글꼴 이름을 적는 font 속성을 모두 바꿈
    src, n = re.subn(r'(font-family:\s*|font:\s*[^;}"]*?\d(?:px|em|rem|pt|%)(?:\s*/\s*[\d.]+(?:px|em|%)?)?\s+)([^;}]+)', replace, src)
    src, k = re.subn(r'font-family="[^"]*"', 'font-family="' + family.replace('"', "'") + '"', src)   # SVG 속성
    if not n + k: raise SystemExit('body와 svg text에 font-family를 먼저 적어야 함')
    chars = sorted({c for c in html.unescape(src) if ord(c) >= 32} | {chr(i) for i in range(32, 127)})
    css, missing = '', []
    for w, (name, url) in weights.items():
        data, missing = subset(name, url, w, chars, label)
        css += f'@font-face {{ font-family: "{label}"; font-weight: {w}; src: url(data:font/woff2;base64,{base64.b64encode(data).decode()}) format("woff2"); }}\n'
    if missing:                                     # 결합 문자는 앞 글자와 같은 글꼴이어야 제자리에 놓임
        extra = set(missing) | {a for a, b in zip(src, src[1:]) if b in missing and unicodedata.combining(b)}
        data, missing = subset(*MATH[1:], 400, extra, MATH[0])
        css += f'@font-face {{ font-family: "{MATH[0]}"; font-weight: 400 700; src: url(data:font/woff2;base64,{base64.b64encode(data).decode()}) format("woff2"); }}\n'
    block = f'<!-- 아래는 글꼴 데이터이므로 읽지 않음 -->\n<style id="embedded-font">\n{css}</style>\n'
    head, _, tail = src.rpartition('</body>')
    open(path, 'w', encoding='utf-8').write(head + block + '</body>' + tail)
    print(f'{label}: 글자 {len(chars)}개, 글꼴 {len(block) // 1024} KB' + (f', 글꼴에 없는 글자 {missing}' if missing else ''))


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('html'); p.add_argument('--font', choices=FONTS, default='notoserifkr')
    a = p.parse_args(); main(a.html, a.font)
