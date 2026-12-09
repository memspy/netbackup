from netbackup.models import Outcome, Status
from netbackup.report import change_report


def _outcome(diff: str) -> Outcome:
    return Outcome("r1", Status.CHANGED, commit="abc12345", diff=diff, added=1, removed=0)


def test_small_diff_is_inline():
    report = change_report(_outcome("diff --git a/x b/x\n@@ -1 +1 @@\n+ntp server 10.0.0.1\n"), 3000)
    assert report.attachment is None
    assert "language-diff" in report.text
    assert "diff --git" not in report.text


def test_large_diff_becomes_attachment():
    report = change_report(_outcome("@@ -1 +1 @@\n" + "+x\n" * 5000), 3000)
    assert report.attachment_name == "r1-abc12345.diff"
    assert report.attachment is not None
