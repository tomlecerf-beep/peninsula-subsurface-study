from peninsula_study.provenance import replay, snapshot
from peninsula_study.config import digest, encode


def test_replay(tmp_path):
    path = tmp_path / 'raw/0000001.bin'
    path.parent.mkdir()
    path.write_bytes(b'one')
    req = [dict(source_id='x', file='raw/0000001.bin', sha256=digest(b'one'))]
    (tmp_path / 'provenance.json').write_bytes(encode(dict(
        requests=req,
        snapshot=snapshot(req),
    )))
    assert replay(tmp_path)['requests'] == req
    path.write_bytes(b'two')
    try:
        replay(tmp_path)
    except ValueError:
        return
    raise AssertionError('tamper')


def test_snapshot_sequence():
    a = dict(source_id='a', sha256=digest(b'a'))
    b = dict(source_id='b', sha256=digest(b'b'))
    c = dict(source_id='b', sha256=digest(b'c'))
    assert snapshot([a, b, c]) == snapshot([b, a, c])
    assert snapshot([a, b, c]) != snapshot([a, c, b])
