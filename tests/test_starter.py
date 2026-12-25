import pytest
from typer.testing import CliRunner

from shruti.cli import app
from shruti.models import Sentence
from shruti.starter import prepare_pair, write_runtime_config
from shruti.web import private_config


def test_setup_seeds_unapproved_public_example_and_preserves_existing(tmp_path):
    private = tmp_path / "private"
    directory = private / "sentences"
    config = private / "runtime.env"
    result = CliRunner().invoke(
        app, ["setup-local", "--sentence-dir", str(directory), "--config-path", str(config)]
    )
    assert result.exit_code == 0 and '"created": 2' in result.stdout
    base = directory / "P01-baseline.json"
    variant = directory / "P01-number_format.json"
    b, v = [Sentence.model_validate_json(p.read_text(encoding="utf-8")) for p in (base, variant)]
    assert b.assertions == v.assertions and b.review is None and v.review is None
    assert b.case_id == v.case_id == "P01"
    original = base.read_bytes()
    assert prepare_pair(directory)["existing_pair_preserved"]
    assert base.read_bytes() == original
    assert not config.exists()


def test_partial_input_is_not_overwritten(tmp_path):
    base = tmp_path / "P01-baseline.json"
    base.write_text("existing")
    with pytest.raises(ValueError, match="Partial"):
        prepare_pair(tmp_path)
    assert base.read_text() == "existing"


def test_configuration_only_accepts_identifiers_and_never_overwrites(tmp_path):
    config = tmp_path / "private" / "runtime.env"
    with pytest.raises(ValueError):
        write_runtime_config(config, "model\nSARVAM_API_KEY=not-a-real-key", "sample")
    assert not config.exists()
    write_runtime_config(config, "fixture-model", "fixture-speaker")
    values = private_config(config)
    assert values["SARVAM_TTS_MODEL"] == "fixture-model"
    assert values["SARVAM_TTS_VOICE"] == "fixture-speaker"
    assert "SARVAM_API_KEY" not in config.read_text()
    with pytest.raises(FileExistsError):
        write_runtime_config(config, "changed", "sample")
    assert private_config(config) == values


def test_cli_json_handles_legacy_windows_encoding(monkeypatch):
    import json
    from types import SimpleNamespace

    from shruti import cli

    rendered = []
    monkeypatch.setattr(cli.sys, "stdout", SimpleNamespace(encoding="cp1252"))
    monkeypatch.setattr(cli.typer, "echo", rendered.append)
    cli.out({"transcript": "आपकी किस्त सौ रुपये है।"})
    assert rendered[0].isascii()
    assert json.loads(rendered[0])["transcript"] == "आपकी किस्त सौ रुपये है।"


def test_public_examples_are_unapproved_and_idempotent(tmp_path):
    from shruti.lab import eligible_pairs
    from shruti.models import Sentence
    from shruti.starter import seed_public_examples

    assert seed_public_examples(tmp_path) == 32
    assert len(eligible_pairs(tmp_path)) == 24
    assert seed_public_examples(tmp_path) == 0
    for path in tmp_path.glob("*.json"):
        s = Sentence.model_validate_json(path.read_text(encoding="utf-8"))
        assert s.review is None and s.case_id.startswith("EX")
        from shruti.normalize import screen

        assert (
            screen(s.text, s.assertions).status == "automated_pass"
        )  # text-only fixture sanity; not speech evidence
    p = tmp_path / "EX02-baseline.json"
    old = p.read_bytes()
    assert seed_public_examples(tmp_path) == 0 and p.read_bytes() == old
