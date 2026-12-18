"""Local .env loading: the terminal wins, values never echoed, quotes and comments handled (NFR-04)."""

from gateway.localenv import load_local_env


def test_env_file_fills_only_missing_variables(tmp_path, monkeypatch):
    env = tmp_path / ".env"
    env.write_text('# comment\nSF_CLIENT_ID=abc\nSF_CLIENT_SECRET="s3 cret"\nSF_INSTANCE_URL=\n'
                   "GATEWAY_DETECTOR_URL=http://file\nnot a setting\n", encoding="utf-8")
    for key in ("SF_CLIENT_ID", "SF_CLIENT_SECRET", "SF_INSTANCE_URL"):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setenv("GATEWAY_DETECTOR_URL", "http://terminal")

    loaded = load_local_env(env)

    import os
    assert loaded == ["SF_CLIENT_ID", "SF_CLIENT_SECRET"]  # names only; empty values skipped
    assert os.environ["SF_CLIENT_SECRET"] == "s3 cret"
    assert os.environ["GATEWAY_DETECTOR_URL"] == "http://terminal"
    assert "SF_INSTANCE_URL" not in os.environ


def test_missing_file_is_fine(tmp_path):
    assert load_local_env(tmp_path / "nope.env") == []


def test_env_file_is_git_ignored():
    from pathlib import Path
    ignored = Path(__file__).parents[1].joinpath(".gitignore").read_text().splitlines()
    assert ".env" in ignored
