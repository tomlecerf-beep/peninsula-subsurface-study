import httpx

from peninsula_study.config import BORES
from peninsula_study.http import fetch


def test_http(tmp_path):
    (tmp_path / "raw").mkdir()
    for statuses in [[429, 503, 200], [408, 200], [403], [302], [0, 200], [500] * 4]:
        logs = []
        waits = []

        def handle(request, statuses=statuses, logs=logs):
            code = statuses[len(logs) - 1]
            if not code:
                raise httpx.ReadTimeout("timeout")
            return httpx.Response(code, headers={"Retry-After": "4"}, content=b"ok")

        try:
            assert (
                fetch(
                    BORES,
                    {"request": "GetCapabilities", "token": "PRIVATE"},
                    tmp_path,
                    logs,
                    lambda: "2026-01-01T00:00:00Z",
                    httpx.MockTransport(handle),
                    waits.append,
                )
                == b"ok"
            )
            assert statuses[-1] == 200
        except ValueError:
            assert statuses[-1] != 200
        assert len(logs) == len(statuses) and "PRIVATE" not in str(logs)
        if statuses[0] == 429:
            assert waits[1] == 4


def test_block_unrestricted_planning(tmp_path):
    from peninsula_study.config import OVERLAY

    try:
        fetch(
            OVERLAY,
            {"request": "GetFeature"},
            tmp_path,
            [],
            lambda: None,
            transport=httpx.MockTransport(lambda req: None),
        )
    except ValueError:
        return
    raise AssertionError("unfiltered planning request")
