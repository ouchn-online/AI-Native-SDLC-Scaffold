"""Shared strict model-output protocol; reports are data, never commands."""
SCHEMA = {
    'type': 'object', 'additionalProperties': False,
    'required': ['verdict', 'findings'],
    'properties': {
        'verdict': {'type': 'string', 'enum': ['pass', 'fail']},
        'findings': {'type': 'array', 'items': {
            'type': 'object', 'additionalProperties': False,
            'required': ['severity', 'file', 'line', 'message'],
            'properties': {
                'severity': {'type': 'string', 'enum': ['critical', 'important', 'suggestion']},
                'file': {'type': 'string'}, 'line': {'type': 'integer', 'minimum': 1},
                'message': {'type': 'string'},
            },
        }},
    },
}


def validate(value):
    if not isinstance(value, dict) or set(value) != {'verdict', 'findings'} or value.get('verdict') not in ('pass', 'fail') or not isinstance(value.get('findings'), list):
        raise ValueError('评审报告缺少有效 verdict/findings')
    for finding in value['findings']:
        if not isinstance(finding, dict) or set(finding) != {'severity', 'file', 'line', 'message'} or finding.get('severity') not in ('critical', 'important', 'suggestion'):
            raise ValueError('无效的 finding 严重程度')
        if not isinstance(finding.get('file'), str) or not finding['file'] or not isinstance(finding.get('message'), str) or not finding['message']:
            raise ValueError('finding 必须包含文件与说明')
        if type(finding.get('line')) is not int or finding['line'] < 1:
            raise ValueError('finding 行号必须为正整数')
    return value

