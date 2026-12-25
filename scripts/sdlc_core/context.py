"""Confidence tags and evidence checks for legacy-system understanding."""
import re

from .common import load_config, safe_path

TAG = re.compile(r'\[(已确认|推断|缺口|已决策)\]')
EVIDENCE = re.compile(r'证据[:：]\s*`([^`]+)`')
DECISION = re.compile(r'决策[:：]\s*\S+')
LINE_REF = re.compile(r'^(?P<path>[^:#]+)(?::(?P<line>[0-9]+))?(?:#.*)?$')


def check_reference(root, reference):
    """Return an error message for an unusable evidence reference, else None."""
    if reference.startswith('外部:') or reference.startswith('外部：'):
        return None if reference[3:].strip() else '外部证据需说明来源'
    match = LINE_REF.match(reference)
    if not match:
        return f'证据格式无效：{reference}'
    try:
        path = safe_path(root, match['path'])
    except ValueError:
        return f'证据路径超出项目目录：{reference}'
    if not path.is_file():
        return f'证据文件不存在：{match["path"]}'
    if match['line']:
        try:
            total = len(path.read_text(encoding='utf-8', errors='replace').splitlines())
        except OSError:
            return f'无法读取证据文件：{match["path"]}'
        if not 1 <= int(match['line']) <= total:
            return f'证据行号超出文件范围：{reference}（共 {total} 行）'
    return None


ENTRY = re.compile(r'(?<![A-Za-z0-9_-])[A-Z][A-Z0-9_-]*-[0-9]+(?![A-Za-z0-9_-])')


def inventory_errors(rows, confirmed, decisions):
    seen = set()
    for number, cells in rows:
        item = cells[0]
        if not ENTRY.fullmatch(item) or item in seen:
            yield f'迁移清单第 {number} 行编号无效或重复'
            continue
        seen.add(item)
        nfr = item.startswith('NFR-')
        if len(cells) != (6 if nfr else 7) or cells[-1] not in ('已完成', '已验证', '已迁移', '已废弃', '通过'):
            yield f'{item} 列数错误或状态未完成'
            continue
        if not nfr:
            action = cells[3]
            if action not in ('保留', '修正', '合并', '废弃') or (cells[-1] == '已废弃' and action != '废弃'):
                yield f'{item} 处置与状态无效'
            if action in ('修正', '废弃') and (not cells[4] or item not in decisions):
                yield f'{item} 缺少理由或已决策记录'
        required = cells[1:5] if nfr else [cells[1], cells[5]]
        if not nfr and action != '废弃':
            required.append(cells[2])
        if not all(required) or any(c.startswith(('待填写', '待测', '例：')) for c in cells):
            yield f'{item} 清单内容未填写完整'
        if item not in confirmed:
            yield f'{item} 缺少带编号的已确认对照证据'
    if not seen:
        yield '请填写 docs/context/migration-inventory.md，至少需要一条迁移记录'


def audit(root, strict_gate=False):
    load_config(root)
    folder = safe_path(root, 'docs/context')
    counts = {'已确认': 0, '推断': 0, '缺口': 0, '已决策': 0}
    issues, open_items = [], []
    rows, confirmed, decisions = [], set(), set()
    files = sorted(folder.glob('*.md')) if folder.is_dir() else []
    for path in files:
        relative = str(path.relative_to(root))
        for number, line in enumerate(safe_path(root, relative).read_text(encoding='utf-8').splitlines(), 1):
            if strict_gate and path.name == 'migration-inventory.md' and '|' in line:
                cells = [c.strip() for c in line.strip().strip('|').split('|')]
                if cells[0] != 'ID' and not re.fullmatch(r':?-+:?', cells[0]):
                    rows.append((number, cells))
            tags = TAG.findall(re.sub(r'`[^`]*`', '', line))
            if len(tags) > 1:
                issues.append({'code': 'context-tag', 'message': f'{relative}:{number} 一行只能有一个置信度标签'})
            if re.search(r'\|\s*待决策\s*\|', line):
                open_items.append({'file': relative, 'line': number, 'kind': '待决策'})
            if not tags:
                continue
            tag = tags[0]
            counts[tag] += 1
            ids = ENTRY.findall(re.sub(r'`[^`]*`', '', line))
            if tag == '已确认':
                confirmed.update(ids)
                refs = EVIDENCE.findall(line)
                if not refs:
                    issues.append({'code': 'context-evidence', 'message': f'{relative}:{number} 已确认的结论必须附 证据：`文件:行号`'})
                for ref in refs:
                    error = check_reference(root, ref)
                    if error:
                        issues.append({'code': 'context-evidence', 'message': f'{relative}:{number} {error}'})
            elif tag == '已决策' and not DECISION.search(line):
                issues.append({'code': 'context-decision', 'message': f'{relative}:{number} 已决策必须写明 决策：决策人/来源'})
            elif tag == '已决策':
                decisions.update(ids)
            elif tag == '缺口':
                open_items.append({'file': relative, 'line': number, 'kind': '缺口'})
    if strict_gate:
        issues.extend({'code': 'context-inventory', 'message': problem}
                      for problem in inventory_errors(rows, confirmed, decisions))
    if strict_gate and open_items:
        issues.append({'code': 'context-unresolved', 'message': f'仍有 {len(open_items)} 项未解决的缺口或待决策，不得宣称可切换'})
    status = 'invalid' if issues else 'ok'
    return {'status': status, 'files': [str(p.relative_to(root)) for p in files], 'counts': counts,
            'unresolved': open_items, 'issues': issues}
