from fscss import engine


def test_engine_bin_uses_user_cache(monkeypatch, tmp_path):
    monkeypatch.setenv("FSCSS_ENGINE_HOME", str(tmp_path / "cache"))
    assert engine.engine_bin() == (
        tmp_path / "cache" / "node_modules" / "fscss" / "bin" / "fscss.js"
    )


def test_resolve_managed_engine(monkeypatch, tmp_path):
    monkeypatch.setenv("FSCSS_ENGINE_HOME", str(tmp_path / "cache"))
    target = engine.engine_bin()
    target.parent.mkdir(parents=True)
    target.write_text("// compiler", encoding="utf-8")
    assert engine.resolve_engine_bin() == target


def test_resolve_missing_engine_has_install_hint(monkeypatch, tmp_path):
    monkeypatch.setenv("FSCSS_ENGINE_HOME", str(tmp_path / "cache"))
    monkeypatch.setattr(engine, "legacy_engine_bin", lambda: tmp_path / "missing" / "fscss.js")
    try:
        engine.resolve_engine_bin()
    except engine.EngineError as exc:
        assert "fscss engine install" in str(exc)
    else:
        raise AssertionError("Expected EngineError")


def test_installed_version(monkeypatch, tmp_path):
    monkeypatch.setenv("FSCSS_ENGINE_HOME", str(tmp_path / "cache"))
    target = engine.package_dir()
    target.mkdir(parents=True)
    (target / "package.json").write_text('{"name":"fscss","version":"1.2.7"}', encoding="utf-8")
    assert engine.installed_version() == "1.2.7"


def test_rejects_invalid_version(monkeypatch):
    monkeypatch.setattr(engine, "find_npm", lambda: "npm")
    try:
        engine.install_engine("../unsafe")
    except engine.EngineError as exc:
        assert "Invalid engine version" in str(exc)
    else:
        raise AssertionError("Expected EngineError")
