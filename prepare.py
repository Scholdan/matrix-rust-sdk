"""Resolve paired stable clients and replay pinned changes in disposable checkouts."""
import json
import os
import re
import subprocess
from pathlib import Path

sources = {
    'matrix-rust-sdk': ('997dd25af8db25ae7464a55f9bef20052bfb8185', 'd010c8383e2f9d270e07e456a8b2b44ffe5c0439'),
    'element-x-android': ('3725ebb6ca59226d992b1b204b72fb69efa59585', '0789d99a098a8214456daef3498fa75dc1e9e175'),
    'element-x-ios': ('b6336ef4a19c1129b2716c76dc913fb35d3057bc', '1b1ba31803a52f0a23f5bdd441b49f8d921c7321'),
}


def api(repo, path):
    return json.loads(subprocess.check_output(['gh', 'api', f'repos/{repo}/{path}']))


def binding(repo, ref):
    commit = api(repo, 'commits/' + ref)
    sdk, = re.findall(r'\b[0-9a-f]{40}\b', commit['commit']['message'])
    return commit['sha'], sdk


def resolve():
    import base64
    result = {}
    for platform, prefix in [('android', 'v'), ('ios', 'release/')]:
        repo = 'element-hq/element-x-' + platform
        tag = api(repo, 'releases/latest')['tag_name']
        if not re.fullmatch(prefix + r'\d+\.\d+\.\d+', tag):
            raise ValueError(tag)
        result[platform] = tag
        result['element-x-' + platform] = api(repo, 'commits/' + tag)['sha']

    def content(platform, path):
        name = 'element-x-' + platform
        response = api('element-hq/' + name, f'contents/{path}?ref={result[name]}')
        return base64.b64decode(response['content']).decode()

    catalog = content('android', 'gradle/libs.versions.toml')
    version, = re.findall(r'org.matrix.rustcomponents:sdk-android:([\d.]+)"', catalog)
    lock = content('ios', 'ElementX.xcodeproj/project.xcworkspace/xcshareddata/swiftpm/Package.resolved')
    swift, = [p['state'] for p in json.loads(lock)['pins'] if p['identity'] == 'matrix-rust-components-swift']
    result['kotlin'], android_sdk = binding('matrix-org/matrix-rust-components-kotlin', 'sdk-v' + version)
    result['swift'], ios_sdk = binding('element-hq/matrix-rust-components-swift', swift['revision'])
    if android_sdk != ios_sdk or swift['version'] != version:
        raise ValueError(f'Binding mismatch: {version} {android_sdk} vs {swift} {ios_sdk}')
    result['bindings'] = version
    result['matrix-rust-sdk'] = android_sdk
    result['patches'] = sources
    result['automation'] = os.getenv('GITHUB_SHA', 'local')
    return result


def prepare(name, target):
    def git(*args, **kwargs):
        return subprocess.check_output(['git', '-C', name, *args], **kwargs)

    base, patch = sources[name]
    owner = 'matrix-org' if name == 'matrix-rust-sdk' else 'element-hq'
    Path(name).mkdir()
    git('init', '-q')
    for remote, account in [('upstream', owner), ('origin', 'Scholdan'), ('mtls', 'sp3Qc')]:
        git('remote', 'add', remote, f'https://github.com/{account}/{name}.git')
    git('fetch', '-q', '--no-tags', '--depth=1', 'upstream', target, base)
    git('fetch', '-q', '--no-tags', '--depth=1', 'origin', patch)
    git('checkout', '-q', '--detach', target)
    diff = git('diff', '--binary', base, patch)
    git('apply', '--quiet', '--index', '--3way', '--whitespace=nowarn', '-', input=diff)
    tree = git('write-tree').decode().strip()
    if target == base and tree != git('rev-parse', patch + '^{tree}').decode().strip():
        raise ValueError('Replay differs from reviewed tree')
    print(name, tree)
    return tree


if __name__ == '__main__':
    plan = resolve()
    print(json.dumps(plan, indent=2), flush=True)
    plan['trees'] = {name: prepare(name, plan[name]) for name in sources}
    Path('sources.json').write_text(json.dumps(plan, indent=2) + '\n')
    if 'GITHUB_OUTPUT' in os.environ:
        changed = any(plan[name] != base for name, (base, _) in sources.items())
        with open(os.environ['GITHUB_OUTPUT'], 'a') as out:
            print('changed=' + str(changed).lower(), file=out)
