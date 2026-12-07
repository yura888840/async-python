from unittest.mock import patch

import pytest

from async_python.main import main


@pytest.mark.parametrize("mode", ["sync", "async"])
def test_cli(mode, monkeypatch, capsys):
    monkeypatch.setattr("sys.argv", ["async-python", mode])
    with patch("async_python.web_scraping.run_sync") as sync, patch(
        "async_python.web_scraping_async.run_async"
    ) as asynchronous:
        sync.return_value = asynchronous.return_value = (1, 3, 0, 0.25)
        main()
        if mode == "sync":
            sync.assert_called_once_with()
            asynchronous.assert_not_called()
        else:
            asynchronous.assert_awaited_once_with()
            sync.assert_not_called()

    assert capsys.readouterr().out == (
        "Catalogue pages: 1, Books: 3, Errors: 0, Elapsed: 0.25 sec\n"
    )


def test_invalid_mode(monkeypatch):
    monkeypatch.setattr("sys.argv", ["async-python", "invalid"])
    with pytest.raises(SystemExit) as error:
        main()
    assert error.value.code == 2
