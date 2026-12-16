from src.sync.state_store import DocRecord, State, load_state, save_state


def test_round_trip_preserves_records(tmp_path):
    path = tmp_path / "state.json"
    state = State(
        store_name="fileSearchStores/abc",
        articles={"1": DocRecord(content_hash="h", title="T", url="u", status="indexed", doc_name="d")},
    )
    save_state(path, state)
    loaded = load_state(path)
    assert loaded.store_name == "fileSearchStores/abc"
    assert loaded.articles["1"].doc_name == "d"
    assert loaded.articles["1"].status == "indexed"


def test_missing_file_returns_empty_state(tmp_path):
    state = load_state(tmp_path / "missing.json")
    assert state.store_name is None and state.articles == {}


def test_save_leaves_no_temp_files(tmp_path):
    save_state(tmp_path / "state.json", State())
    assert sorted(p.name for p in tmp_path.iterdir()) == ["state.json"]
