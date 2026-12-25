import json
import os
import re
import signal
import subprocess


def safe_path(root, relative):
    path = root / relative
    if not path.resolve().is_relative_to(root.resolve()):
        raise ValueError(f'路径超出项目目录：{relative}')
    current = path
    while current != root:
        if current.is_symlink():
            raise ValueError(f'安装或写入路径不能是符号链接：{relative}')
        current = current.parent
    return path


def slug(value):
    if not re.fullmatch(r'[a-z0-9]+(?:-[a-z0-9]+)*', value) or len(value) > 80:
        raise ValueError('任务名须为小写字母、数字组成的 kebab-case，最长 80 字符')
    return value


def git(root, *args):
    result = subprocess.run(['git', '-C', str(root), *args], capture_output=True, text=True)
    if result.returncode:
        raise ValueError(result.stderr.strip() or 'Git 操作失败')
    return result.stdout.strip()


def empty_tree(root):
    result = subprocess.run(['git', '-C', str(root), 'hash-object', '-t', 'tree', '--stdin'], input='', text=True, capture_output=True)
    if result.returncode:
        raise ValueError('无法获取 Git 空树')
    return result.stdout.strip()


def run_process(command, cwd, timeout, input_text=None, shell=False):
    """Kill the whole process group on timeout, including shell children."""
    with subprocess.Popen(command, cwd=cwd, shell=shell, text=True,
                          stdin=subprocess.PIPE if input_text is not None else subprocess.DEVNULL,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          start_new_session=True) as process:
        try:
            stdout, stderr = process.communicate(input=input_text, timeout=timeout)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            process.communicate()
            raise
        return subprocess.CompletedProcess(command, process.returncode, stdout, stderr)


def write_new(root, relative, content):
    path = safe_path(root, relative)
    if path.exists():
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('x', encoding='utf-8') as stream:
        stream.write(content)
    return True


def load_config(root):
    path = safe_path(root, '.ai-sdlc/config.json')
    if not path.is_file():
        raise ValueError('请先通过 init-new.sh 或 init-legacy.sh 接入脚手架')
    config = json.loads(path.read_text(encoding='utf-8'))
    if not isinstance(config, dict) or type(config.get('version')) is not int or config.get('version') != 1:
        raise ValueError('不支持的配置版本：要求 version=1')
    if config.get('scene') not in ('new', 'legacy'):
        raise ValueError('scene 须为 new 或 legacy')
    collaboration = config.get('collaboration', {'require_human_review': False, 'reviewers': []})
    if not isinstance(collaboration, dict):
        raise ValueError('collaboration 须为对象')
    collaboration.setdefault('require_human_review', False)
    collaboration.setdefault('reviewers', [])
    if type(collaboration.get('require_human_review')) is not bool:
        raise ValueError('collaboration.require_human_review 须为布尔值')
    reviewers = collaboration.get('reviewers')
    if not isinstance(reviewers, list) or any(not isinstance(name, str) or not name.strip() for name in reviewers):
        raise ValueError('collaboration.reviewers 须为审核人名称数组')
    commands = config.get('commands')
    if not isinstance(commands, dict) or any(
        key not in ('test', 'lint', 'security', 'build') or not isinstance(value, str)
        for key, value in commands.items()
    ):
        raise ValueError('commands 须为 test/lint/security/build 到命令字符串的映射')
    required = config.get('required_checks')
    if not isinstance(required, list) or not required or any(
        key not in ('test', 'lint', 'security', 'build') for key in required
    ):
        raise ValueError('required_checks 须包含至少一个有效检查名')
    timeout = config.get('timeout_seconds', 300)
    if type(timeout) is not int or timeout <= 0:
        raise ValueError('timeout_seconds 须为正整数')
    workflow = config.get('workflow', {'mode': 'warn'})
    if not isinstance(workflow, dict) or workflow.get('mode', 'warn') not in ('warn', 'enforce'):
        raise ValueError('workflow.mode 须为 warn 或 enforce')
    config['workflow'] = {'mode': workflow.get('mode', 'warn')}
    config['timeout_seconds'] = timeout
    config['collaboration'] = collaboration
    return config
