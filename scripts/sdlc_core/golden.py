"""Golden-master recording and comparison of an old system against its rewrite."""
from datetime import datetime, timezone
import json
import os
import re
import urllib.error
import urllib.parse
import urllib.request

from .artifacts import digest
from .evidence import atomic_json, now
from .common import load_config, safe_path

BASE = 'docs/context/golden'
SAFE_METHODS = ('GET', 'HEAD', 'OPTIONS')
MAX_BODY = 5_000_000
ENV = re.compile(r'\$\{(?:ENV:)?([A-Za-z_][A-Za-z0-9_]*)\}')
CASE_ID = re.compile(r'^[A-Za-z0-9][A-Za-z0-9_.-]{0,79}$')
FIELD = re.compile(r'(?:\.(?:[\w-]+|\*)|\[(?:\d+|\*)\])+')
SENSITIVE = re.compile(
    r'(?:password|passwd|secret|token|apikey|accesskey|privatekey|authorization|cookie|sessionid|'
    r'(?:phone|mobile|idcard|bankcard)(?:no|number)?|tel|email|identitynumber|'
    r'密码|密钥|口令|令牌|身份证号?|银行卡号?|手机号|邮箱)$')


def load_json(path):
    try:
        return json.loads(path.read_text(encoding='utf-8'))
    except (OSError, ValueError) as error:
        raise ValueError(f'无法读取 {path.name}：{error}') from None


def load_cases(root):
    data = load_json(safe_path(root, f'{BASE}/cases.json'))
    cases = data.get('cases') if isinstance(data, dict) else None
    if not isinstance(cases, list) or not cases:
        raise ValueError('cases.json 须包含非空 cases 数组')
    for key in ('ignore', 'redact', 'headers'):
        values = data.get(key, [])
        if not isinstance(values, list) or not all(isinstance(v, str) and v for v in values):
            raise ValueError(f'{key} 须为非空字符串组成的数组')
        if key != 'headers':
            for value in values:
                tokens(value)
    seen = set()
    for case in cases:
        if not isinstance(case, dict) or not isinstance(case.get('id'), str) or not CASE_ID.fullmatch(case['id']) or case['id'] in seen:
            raise ValueError('每个用例须有唯一 id（字母数字、点、下划线、连字符）')
        seen.add(case['id'])
        method = str(case.get('method', 'GET')).upper()
        if method not in SAFE_METHODS and case.get('safe') is not True:
            raise ValueError(f"{case['id']}：{method} 可能修改数据，须在用例中显式写 \"safe\": true（确认只对测试环境执行）")
        if not isinstance(case.get('headers', {}), dict) or not isinstance(case.get('path'), str) or not case['path'].startswith('/'):
            raise ValueError(f"{case['id']}：path 须以 / 开头")
    return cases, data


def expand(value):
    def replace(match):
        if match.group(1) not in os.environ:
            raise ValueError(f'环境变量未设置：{match.group(1)}')
        return os.environ[match.group(1)]
    return ENV.sub(replace, value)


def fetch(base_url, case, data):
    parsed = urllib.parse.urlparse(base_url)
    if parsed.scheme not in ('http', 'https') or not parsed.hostname or parsed.username is not None or parsed.query or parsed.fragment:
        raise ValueError('base-url 须为不含凭据、查询或片段的 http(s) 地址')
    body = case.get('body')
    payload = json.dumps(body).encode() if body is not None else None
    headers = {k: expand(str(v)) for k, v in (case.get('headers') or {}).items()}
    if payload is not None:
        headers.setdefault('Content-Type', 'application/json')
    request = urllib.request.Request(base_url.rstrip('/') + case['path'], data=payload, headers=headers, method=str(case.get('method', 'GET')).upper())
    keep = [h.lower() for h in data.get('headers', ['content-type'])]
    try:
        response = urllib.request.urlopen(request, timeout=30)
    except urllib.error.HTTPError as error:
        response = error
    except (OSError, ValueError):
        return {'error': '网络或请求参数错误'}
    with response:
        raw = response.read(MAX_BODY + 1)
        if len(raw) > MAX_BODY:
            return {'error': '响应超过 5MB 上限'}
        try:
            body_value = json.loads(raw.decode('utf-8')) if raw else None
        except ValueError:
            return {'error': '无法脱敏非 JSON 响应'}
        return {'status': response.status if hasattr(response, 'status') else response.code,
                'headers': {k: v for k, v in ((k.lower(), v) for k, v in response.headers.items()) if k in keep},
                'body': body_value}


def tokens(path):
    if path.startswith('$'):
        path = path[1:]
    elif not path.startswith(('.', '[')):
        path = '.' + path
    if not FIELD.fullmatch(path):
        raise ValueError('无效字段路径，请使用 $.data.name 或 $.items[*].id')
    return re.findall(r'[^.\[\]]+|\[[^\]]*\]', path)


def filter_fields(value, parts, mask=False):
    head, rest = parts[0], parts[1:]
    if isinstance(value, list):
        if head in ('[*]', '*'):
            keys = reversed(range(len(value)))
        elif head.startswith('[') and int(head[1:-1]) < len(value):
            keys = [int(head[1:-1])]
        else:
            return
    elif isinstance(value, dict):
        keys = list(value) if head == '*' else ([head] if head in value else [])
    else:
        return
    for key in keys:
        if rest:
            filter_fields(value[key], rest, mask)
        elif mask:
            value[key] = '[REDACTED]'
        else:
            del value[key]


def mask_sensitive(value):
    if isinstance(value, dict):
        for key, child in value.items():
            if SENSITIVE.search(re.sub(r'[\W_]', '', key.lower())):
                value[key] = '[REDACTED]'
            else:
                mask_sensitive(child)
    elif isinstance(value, list):
        for child in value:
            mask_sensitive(child)


def normalize(item, ignore, redact=()):
    for paths, mask in ((redact, True), (ignore, False)):
        for path in paths:
            parts = tokens(path)
            if not path.startswith('headers.'):
                parts.insert(0, 'body')
            filter_fields(item, parts, mask)
    return item


def sanitized(response, data):
    if response['body'] is not None and not isinstance(response['body'], (dict, list)):
        raise ValueError('无法安全录制纯文本响应，请返回 JSON 对象或数组')
    mask_sensitive(response)
    return normalize(response, data.get('ignore', []), data.get('redact', []))


def diff(old, new, path='$'):
    if type(old) is not type(new):
        return [{'path': path}]
    if isinstance(old, dict):
        out = []
        for key in sorted(set(old) | set(new)):
            if key not in old or key not in new:
                out.append({'path': f'{path}.{key}'})
            else:
                out += diff(old[key], new[key], f'{path}.{key}')
        return out
    if isinstance(old, list):
        out = [] if len(old) == len(new) else [{'path': f'{path}.length'}]
        for index, (a, b) in enumerate(zip(old, new)):
            out += diff(a, b, f'{path}[{index}]')
        return out
    return [] if old == new else [{'path': path}]


def checksum(value):
    return digest(json.dumps(value, sort_keys=True, ensure_ascii=False).encode())


def baseline_path(label):
    if not re.fullmatch(r'[a-z0-9-]+', label):
        raise ValueError('label 只能含小写字母、数字、连字符')
    return f'{BASE}/recordings/{label}.json'


def record(root, base_url, label='old'):
    load_config(root)
    target = baseline_path(label)
    cases, data = load_cases(root)
    responses = {}
    for case in cases:
        result = fetch(base_url, case, data)
        if 'error' in result:
            raise ValueError(f"{case['id']}：请求失败：{result['error']}")
        responses[case['id']] = sanitized(result, data)
    batch = {'recorded_at': now(), 'source': urllib.parse.urlparse(base_url).hostname,
             'cases_sha256': checksum(data), 'responses': responses}
    batch['sha256'] = checksum(batch)
    atomic_json(root, target, batch)
    return {'status': 'recorded', 'label': label, 'count': len(cases), 'files': [target],
            'notice': '已按字段规则脱敏。请核对业务自定义字段，录制文件仅供本地使用。'}


def accepted_for(root, case_id):
    path = safe_path(root, f'{BASE}/accepted.json')
    if not path.is_file():
        return {}
    value = load_json(path).get(case_id, {})
    return {p: why for p, why in value.items() if isinstance(why, str) and why.strip()} if isinstance(value, dict) else {}


def compare(root, base_url, label='old'):
    load_config(root)
    cases, data = load_cases(root)
    baseline = safe_path(root, baseline_path(label))
    if not baseline.is_file():
        raise ValueError('缺少旧系统录制或仍为旧格式，请重新运行 golden record')
    batch = load_json(baseline)
    saved_digest = batch.pop('sha256', None) if isinstance(batch, dict) else None
    if not saved_digest or saved_digest != checksum(batch):
        raise ValueError('录制文件校验失败，请重新录制')
    responses = batch.get('responses')
    if (batch.get('cases_sha256') != checksum(data) or not isinstance(responses, dict)
            or set(responses) != {case['id'] for case in cases}):
        raise ValueError('用例或脱敏规则已改变，请重新录制')
    results, failed = [], 0
    for case in cases:
        old = responses[case['id']]
        fresh = fetch(base_url, case, data)
        if 'error' in fresh:
            results.append({'case': case['id'], 'status': 'error', 'message': fresh['error']})
            failed += 1
            continue
        found = diff(old, sanitized(fresh, data))
        accepted = accepted_for(root, case['id'])
        open_diffs = [d for d in found if not any(d['path'] == p or d['path'].startswith(p + '.') or d['path'].startswith(p + '[') for p in accepted)]
        status = 'match' if not found else ('accepted' if not open_diffs else 'diff')
        failed += status == 'diff'
        results.append({'case': case['id'], 'status': status, 'diffs': open_diffs, 'accepted': [d['path'] for d in found if d not in open_diffs]})
    report = {'status': 'failed' if failed else 'passed', 'compared': len(results), 'failed': failed, 'results': results,
              'created_at': datetime.now(timezone.utc).isoformat()}
    target = f'.ai-sdlc/reports/golden-{datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")}.json'
    atomic_json(root, target, report)
    report['report'] = target
    return report


def diff_files(root, first, second, ignore=()):
    a, b = (load_json(safe_path(root, p)) for p in (first, second))
    found = diff(normalize({'body': a}, list(ignore)), normalize({'body': b}, list(ignore)))
    return {'status': 'match' if not found else 'diff', 'diffs': found}
