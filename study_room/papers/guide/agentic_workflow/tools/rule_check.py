"""가이드라인 규칙 확인 단계의 입력을 만들고, 규칙 확인 agent의 결과를 검사해 검토 문서로 정리함.

  준비: rule_check.py prepare 작업폴더 --html v3.html --pdf v3.pdf --paper 논문.pdf --pages 6 \\
                      --reviews review_pass2.md review_pass3.md [--note "심사 중 원고"]
  공부 자료 준비: 위 명령에서 --paper 대신 --study 설계서.md [--refs 참고문헌1 참고문헌2 ...]
  재확인 준비: 위 명령에서 --reviews 대신 --recheck review_rules.md (채택하거나 축소 반영한 항목만 다시 확인함)
  정리: rule_check.py collect 작업폴더 review_rules.md
"""
import argparse, glob, json, os, re, shutil, sys

sys.dont_write_bytecode = True
import check_mechanical
from embed_font import BLOCK

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '../../../..')
GUIDES = {False: ROOT + '/papers/guide/논문_요약_자료_작성_가이드라인.md', True: ROOT + '/study_with_ai/guide/공부_자료_작성_가이드라인.md'}
EXAMPLE = re.compile(r'^\**(교정|좋은 예|나쁜 예|예:|금지|통과|수정|허용 예외|→)')
VERDICTS = ('통과', '위반', '적용 안 됨', '확인 불가')
FOLLOWUP = ('해결됨', '남아 있음', '문제 아님')


def read(path):
    return open(path, encoding='utf-8').read()


def save(path, data):
    json.dump(data, open(path, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)


def guide_rules(study=False):
    """가이드라인 1~10장을 규칙 하나씩으로 나눔."""
    text = read(GUIDES[study])
    text = text[text.index('\n## 1. '):text.index('\n## 11. ')]
    items, sec, title, count, parent = [], '', '', 0, None

    def add(body, head=''):
        nonlocal count
        count += 1
        items.append({'id': f'{sec}.{count:02d}', '절': title, '규칙': (head + body).strip()})

    for line in text.split('\n'):
        m = re.match(r'^#{2,3} (\d+(?:-\d+)?)\.? (.*)', line)
        if m:
            sec, title, count, parent = m[1], f'{m[1]}. {m[2]}', 0, None
            continue
        if not line.strip() or line.strip() == '---':
            continue
        m = re.match(r'^( *)(?:[-*]|\d+\.) (.*)', line)
        if not m:                                   # 문단이나 표
            if parent is None:
                add(line); parent = 'intro'
            else:
                items[-1]['규칙'] += '\n' + line
            continue
        indent, body = len(m[1]), m[2]
        if indent == 0:
            add(body); parent = re.sub(r'\*\*', '', body).split(':')[0][:60]
        elif re.match(r'^\*\*[^*]+:\*\*', body) and not EXAMPLE.match(body):
            add(body, f'[{parent}] ')               # 이름이 붙은 하위 규칙은 따로 확인함
        else:
            items[-1]['규칙'] += '\n  - ' + body
    return items


def review_items(path):
    """검토 문서의 항목을 (번호, 제목, 작성 AI의 판정을 뺀 내용, 판정)으로 읽음."""
    for part in re.split(r'^## 항목 ', read(path), flags=re.M)[1:]:
        head, _, body = part.partition('\n')
        num, _, title = head.partition('. ')
        content, _, rest = body.partition('- **타당성 재검토 판정:**')
        m = re.match(r'[\s`*]*(채택|축소 반영|기각)[\s`*]*(?:\n|$)', rest)
        if not m: sys.exit(f'{path}: 항목 {num}의 판정이 비어 있음')
        yield num, title, content.strip(), m[1]


def prepare(a):
    if os.path.exists(a.work): sys.exit(f'{a.work}: 이미 있는 폴더임. 새 폴더 이름을 지정함')
    study, name = bool(a.study), '자료' if a.study else '요약본'
    if not study and not a.paper: sys.exit('--paper로 논문 PDF를, 공부 자료이면 --study로 설계서를 지정함')
    rules, previous = guide_rules(study), []
    if a.recheck:
        titles = [t for _, t, _, v in review_items(a.recheck) if v != '기각']
        ids = {i for t in titles for m in re.findall(r'\[규칙 ([^\]]+)\]', t) for i in m.split(', ')}
        nums = {i for t in titles for i in re.findall(r'\[이전 지적 ([^\]]+)\]', t)}
        rules = [r for r in rules if r['id'] in ids]
        old = os.path.join(os.path.dirname(a.recheck), re.search(r'^- 작업 폴더: `(.+)`$', read(a.recheck), re.M)[1], '입력/이전_지적.json')
        previous = [p for p in json.loads(read(old)) if p['번호'] in nums] if nums else []
        if not rules and not previous: sys.exit('다시 확인할 항목이 없음')
    for path in a.reviews or []:
        n = re.search(r'pass(\d)', os.path.basename(path))[1]
        previous += [{'번호': f'{n}-{num}', '제목': t, '지적': c} for num, t, c, v in review_items(path) if v != '채택']
    src = os.path.join(a.work, '입력')
    os.makedirs(src); os.makedirs(os.path.join(a.work, '결과'))
    files = [(a.html, name + '.html'), (a.pdf, name + '.pdf')]
    files += [(a.study, '설계서.md')] + [(f, '참고문헌_' + os.path.basename(f)) for f in a.refs] if study else [(a.paper, '논문.pdf')]
    for f, copy in files: shutil.copy(f, os.path.join(src, copy))
    page = os.path.join(src, name + '.html')         # 글꼴 데이터는 읽을 필요가 없으므로 뺌
    text = BLOCK.sub('<!-- 원본에는 글꼴 데이터가 들어 있음. 규칙 확인용 복사본에서만 뺌 -->\n', read(page)); open(page, 'w', encoding='utf-8').write(text)
    save(os.path.join(src, '규칙_목록.json'), rules)
    save(os.path.join(src, '이전_지적.json'), previous)
    with open(os.path.join(src, '작업_조건.txt'), 'w', encoding='utf-8') as g:
        g.write(f'지정 분량: {a.pages}페이지\n' + (f'{a.note}\n' if a.note else ''))
    print(f'규칙 {len(rules)}개, 이전 지적 {len(previous)}개\n\n# 스크립트 검사')
    return check_mechanical.main(a.html, a.pages, os.path.join(src, name + '_문장.txt'), a.pdf, study)


def norm(s):
    return re.sub(r'[\s"“”\'‘’`*]+', '', s)


def load(files, key, wanted, verdicts, source, errors):
    """결과가 빠지거나 겹치지 않았는지, 근거 문장이 자료에 실제로 있는지 확인함."""
    got = {}
    for f in files:
        try:
            rows = json.loads(read(f))
        except (OSError, ValueError) as e:
            errors.append(f'{f}: 읽을 수 없음 {e}'); continue
        for r in rows:
            if r.get(key) in got: errors.append(f'{r[key]}: 결과가 두 번 있음')
            got[r.get(key)] = r
    errors += [f'{i}: 결과 없음' for i in wanted if i not in got]
    errors += [f'{i}: 목록에 없는 번호' for i in got if i not in wanted]
    for i, r in got.items():
        v, evidence = r.get('판정'), r.get('근거') or []
        if v not in verdicts: errors.append(f'{i}: 판정 값 오류 {v!r}')
        if v in ('통과', '위반', '남아 있음') and not evidence: errors.append(f'{i}: 근거 없음')
        if not r.get('이유'): errors.append(f'{i}: 이유 없음')
        for e in evidence:
            parts = [p for p in re.split(r'\.\.\.|…', e.get('문장', '')) if norm(p)]
            if not parts: errors.append(f'{i}: 빈 근거 문장')
            errors += [f'{i}: 자료에 없는 근거 {p[:70]!r}' for p in parts if norm(p) not in source]
    return {i: got[i] for i in wanted if i in got}


def collect(a):
    src, errors = os.path.join(a.work, '입력'), []
    rules = {r['id']: r for r in json.loads(read(os.path.join(src, '규칙_목록.json')))}
    previous = {p['번호']: p for p in json.loads(read(os.path.join(src, '이전_지적.json')))}
    source = norm(read(glob.glob(src + '/*_문장.txt')[0]))
    got = load(sorted(glob.glob(a.work + '/결과/*.json')), 'id', rules, VERDICTS, source, errors)
    old = load([a.work + '/이전_지적_결과.json'], '번호', previous, FOLLOWUP, source, errors) if previous else {}
    groups = {}
    for i, r in got.items():
        if r.get('판정') != '위반': continue
        first = r.get('같은 문제') or i
        if first != i and (got.get(first, {}).get('판정') != '위반' or got[first].get('같은 문제')):
            errors.append(f'{i}: 같은 문제로 적은 {first}이 대표 위반이 아님')
        groups.setdefault(first, []).append(i)
    count = lambda d, names: ', '.join(f"{v} {sum(r.get('판정') == v for r in d.values())}개" for v in names)
    summary = f'규칙 {len(rules)}개: {count(got, VERDICTS)}' + (f'. 이전 지적 {len(previous)}개: {count(old, FOLLOWUP)}' if previous else '')
    print(summary, f'\n결과 오류 {len(errors)}개', *(f'\n - {e}' for e in errors))
    if errors: return 1                             # 빈칸이나 잘못된 근거가 있으면 문서를 만들지 않음

    where = lambda r: '; '.join(f"{e.get('위치', '')} \"{e['문장']}\"" for e in r.get('근거') or [])
    entries = []
    for first, ids in groups.items():
        r = got[first]
        entries.append((r.get('심각도', 'Minor'), f"[규칙 {', '.join(ids)}] {rules[first]['절']}",
                        [where(got[i]) for i in ids], [rules[i]['규칙'].split('\n')[0] for i in ids], [got[i]['이유'] for i in ids]))
    for i, r in old.items():
        if r['판정'] == '남아 있음':
            level = re.match(r'\[(Critical|Major|Minor)\]\s*', previous[i]['제목'])
            entries.append((level[1] if level else 'Major', f"[이전 지적 {i}] {previous[i]['제목'][level.end() if level else 0:]}",
                            [where(r)], ['앞선 검토에서 축소 반영하거나 기각한 지적'], [r['이유']]))
    entries.sort(key=lambda e: ('Critical', 'Major', 'Minor').index(e[0]) if e[0] in ('Critical', 'Major', 'Minor') else 3)
    unknown = [f"- `{i}` {rules[i]['절']}: {r['이유']}" for i, r in got.items() if r['판정'] == '확인 불가']
    if os.path.exists(a.out): sys.exit(f'{a.out}: 이미 있는 파일임. 새 이름을 지정함')
    with open(a.out, 'w', encoding='utf-8') as g:
        g.write(f'# 가이드라인 규칙 확인 결과\n\n- 작업 폴더: `{os.path.relpath(a.work, os.path.dirname(a.out) or ".")}`\n- 결과: {summary}\n')
        if unknown: g.write('\n## 확인 불가 항목\n' + '\n'.join(unknown) + '\n')
        for n, (level, title, places, quoted, reasons) in enumerate(entries, 1):
            g.write(f'\n## 항목 {n}. [{level}] {title}\n')
            for name, values in (('대상 위치', places), ('근거', quoted), ('발견된 문제', reasons)):
                g.write(f'- **{name}:** ' + '\n  - '.join([''] * (len(values) > 1) + values) + '\n')
            g.write('- **타당성 재검토 판정:** \n- **판정 사유:** \n- [ ] 반영\n> 작성자 의견:\n')
    print(f'판정할 항목 {len(entries)}개 -> {a.out}')
    return 0


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    s = p.add_subparsers(dest='cmd', required=True)
    q = s.add_parser('prepare'); q.add_argument('work'); q.add_argument('--pages', type=int, required=True)
    for o in ('--html', '--pdf'): q.add_argument(o, required=True)
    q.add_argument('--paper'); q.add_argument('--study', metavar='설계서'); q.add_argument('--refs', nargs='*', default=[])
    q.add_argument('--note'); g = q.add_mutually_exclusive_group(required=True)
    g.add_argument('--reviews', nargs='+'); g.add_argument('--recheck')
    q = s.add_parser('collect'); q.add_argument('work'); q.add_argument('out')
    a = p.parse_args()
    sys.exit(prepare(a) if a.cmd == 'prepare' else collect(a))
