import json
import pytest
from wheelreach.wheels import parse_wheel_filename, wheel_supports
from wheelreach.specifier import allows, validate
from wheelreach.versions import sort_versions_newest_first, is_prerelease, parse_python_set
from wheelreach.pypi import fetch_pypi_info, latest_version
from wheelreach.http import FetchError
from wheelreach.checker import check_version, check_package
import wheelreach.config as config
import wheelreach.cli as cli


@pytest.mark.parametrize('py,abi,minor,expected', [('cp38','none',11,False),('cp313','cp313t',13,False),('cp313t','none',13,False),('py311','none',11,True),('py38','none',11,True),('py312','none',11,False),('py27','none',11,False),('cp311','cp311',1,False),('cp39','abi3',8,False),('cp39','abi3',11,True),('cp311','cp310',11,False),('cp310.cp311','cp310.cp311',12,False)])
def test_pairs(py, abi, minor, expected):
    assert wheel_supports(parse_wheel_filename(f'p-1-{py}-{abi}-any.whl'), 3, minor) is expected


def test_filename_parts():
    assert parse_wheel_filename('p-1---.whl') is None
    assert parse_wheel_filename('p-1-2-py3-none-any.whl')


@pytest.mark.parametrize('spec', ['~=3', '==3.*.11', '>=3.11.*', '>=3.11,', ',>=3.11', '>=3.11,,<4', '<3.10,garbage', '>=3.14,garbage'])
def test_invalid_spec(spec):
    with pytest.raises(ValueError): validate(spec)
    with pytest.raises(ValueError): allows(spec, 3, 11)


def test_compatible_spec():
    assert allows('~=3.11.2', 3, 11)
    assert not allows('~=3.11.2', 3, 12)


def test_version_order():
    values = ['1.0.dev1','1.0a1.dev1','1.0a1','1.0b2','1.0rc1','1.0','1.0+abc','1.0.post1','1.0.1','2!0.5']
    assert sort_versions_newest_first(values) == values[::-1]
    assert sort_versions_newest_first(['bad', '1.0']) == ['1.0','bad']
    for x in ['1.0-rc1','1.0_rc1','1.0c1','1.0-alpha','2.0b1','1.0.dev1']:
        assert is_prerelease(x)
    assert not is_prerelease('1.0+abc')
    assert latest_version(['1.0+abc','1.0rc1']) == '1.0+abc'


@pytest.mark.parametrize('value', ['2.7','4.0','3.100'])
def test_bad_target(value):
    with pytest.raises(ValueError): parse_python_set(value)


def test_pypi_metadata():
    payload = {'info': {'requires_python': '>=3.12'}, 'releases': {'0': [], '1': [{'filename':'p-1-py3-none-any.whl','requires_python':None}, {'filename':'p-1.tar.gz','requires_python':'>=3.12'}], '2':[{'filename':'p-2-py3-none-any.whl','yanked':True}], '3':[{'filename':'p.egg'}]}}
    urls = []
    def get(url, timeout):
        urls.append((url, timeout)); return json.dumps(payload), {}
    info = fetch_pypi_info('a/b', get=get, timeout=12)
    assert '%2F' in urls[0][0] and urls[0][1] == 12
    assert '0' not in info['versions'] and '3' in info['versions']
    assert check_version('1', info['releases']['1'], [(3,11)])[0].verdict == 'WHEEL_ELIGIBLE'
    result = check_version('2', info['releases']['2'], [(3,11)])[0]
    assert result.verdict == 'NO_WHEEL' and 'yanked' in result.detail


@pytest.mark.parametrize('payload', [[], {'info':[]}, {'releases':[]}])
def test_invalid_payload(payload):
    with pytest.raises(FetchError): fetch_pypi_info('x', get=lambda url: (json.dumps(payload), {}))


def test_checker_priority_and_sdist():
    a, b = 'p-1-py3-none-any.whl', 'p-1-py311-none-any.whl'
    rel = {'wheels':[a,b], 'wheel_requires_python':{a:'bad',b:None}}
    assert check_version('1', rel, [(3,11)])[0].verdict == 'WHEEL_ELIGIBLE'
    for spec, verdict in [('>=3.14','BLOCKED_BY_REQUIRES_PYTHON'), ('bad','UNKNOWN_METADATA'), (None,'NO_WHEEL_HAS_SDIST')]:
        assert check_version('1', {'has_sdist':True, 'sdist_requires_python':spec}, [(3,11)])[0].verdict == verdict
    rows = check_package({'3':{},'2':{},'1':{}}, ['3','2','1'], [(3,11)], ignore=['3'], limit=1)
    assert [x.version for x in rows] == ['3','2']
    assert check_package({}, []) == []


def test_fallback_config(tmp_path, monkeypatch):
    monkeypatch.setattr(config, 'tomllib', None)
    p = tmp_path/'x.toml'; p.write_text("[tool.wheelreach]\npython_set = '3.11'\nignore = [\n 'a',\n \"b\",\n]\n")
    assert config.load_config_file(str(p))['ignore'] == ['a','b']
    p.write_text('[tool.wheelreach]\npythonset = "x"\n')
    with pytest.raises(config.ConfigError): config.load_config_file(str(p))


@pytest.mark.parametrize('line', ['python_set = 3', 'ignore = [3]', 'expected_python = 3', 'pythonset = "x"'])
def test_config_invalid(tmp_path, line):
    p = tmp_path/'x.toml'; p.write_text('[tool.wheelreach]\n'+line+'\n')
    with pytest.raises(config.ConfigError): config.load_config_file(str(p))


def test_cli_validation_and_config(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    p = tmp_path/'pyproject.toml'; p.write_text('[tool.wheelreach]\nignore = ["1"]\nexpected_python = ">=3.12"\n')
    monkeypatch.setattr(cli, 'fetch_pypi_info', lambda name, timeout: {'versions':['1'], 'releases':{'1':{}}})
    base = ['check','--package','x']
    assert cli.main(base + ['--python','3.11']) == 0
    assert 'IGNORED' in capsys.readouterr().out
    for args in [['--all','--version','1'], ['--limit','2'], ['--timeout','0'], ['--expected-python','<3.10,garbage'], ['--config','missing']]:
        assert cli.main(base + args) == 2
    monkeypatch.setattr(cli, 'fetch_pypi_info', lambda name, timeout: {'versions':[], 'releases':{}})
    assert cli.main(base) == 2
    assert 'no published releases' in capsys.readouterr().err
