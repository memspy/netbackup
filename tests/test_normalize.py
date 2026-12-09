from netbackup.normalize import normalize


def test_strips_volatile_lines_and_trailing_whitespace():
    raw = (
        "Building configuration...\r\n\r\n"
        "Current configuration : 1234 bytes\r\n"
        "!\r\n"
        "! Last configuration change at 10:00:00 UTC Tue Dec 9 2026\r\n"
        "hostname r1\r\n"
        "!\r\n"
        "end  \r\n\r\n"
    )
    assert normalize(raw) == "!\nhostname r1\n!\nend\n"


def test_empty_input_stays_empty():
    assert normalize("\n\n") == ""
