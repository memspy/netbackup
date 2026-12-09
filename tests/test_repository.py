from netbackup.repository import ConfigRepository


def test_save_lifecycle(tmp_path):
    repository = ConfigRepository(tmp_path / "repo", "tester", "tester@example.com")

    first = repository.save("r1", "hostname r1\n")
    assert first.changed and first.initial

    same = repository.save("r1", "hostname r1\n")
    assert not same.changed

    second = repository.save("r1", "hostname r1\nntp server 10.0.0.1\n")
    assert second.changed and not second.initial
    assert second.added == 1 and second.removed == 0
    assert "+ntp server 10.0.0.1" in second.diff
