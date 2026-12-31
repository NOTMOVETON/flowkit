import os

import pytest

from flowkit.kernel.errors import KernelError
from flowkit.kernel.extensions.approvals import Approvals


@pytest.fixture
def approvals(user):
    return Approvals(user.approvals)


def test_project_approval_is_bound_to_the_folder_itself(approvals, tmp_path):
    root = tmp_path / "p"
    root.mkdir()
    assert not approvals.project_allowed(root)
    approvals.allow_project(root)
    assert approvals.project_allowed(root)
    root.rename(tmp_path / "old")
    root.mkdir()
    assert not approvals.project_allowed(root)
    assert approvals.revoke_project(root) and not approvals.revoke_project(root)


def test_records_are_private_files(approvals, tmp_path):
    approvals.allow_project(tmp_path / "elsewhere")
    assert approvals.directory.stat().st_mode & 0o777 == 0o700
    (record,) = approvals.directory.iterdir()
    assert record.stat().st_mode & 0o777 == 0o600


def test_unsafe_storage_is_refused(approvals, tmp_path):
    root = tmp_path / "elsewhere"
    approvals.allow_project(root)
    (record,) = approvals.directory.iterdir()
    moved = tmp_path / "copy"
    record.rename(moved)
    record.symlink_to(moved)
    with pytest.raises(KernelError):
        approvals.project_allowed(root)
    os.chmod(approvals.directory, 0o755)
    with pytest.raises(KernelError) as caught:
        approvals.project_allowed(root)
    assert caught.value.code == "invalid_approvals"


def test_storage_inside_the_project_is_refused(approvals, tmp_path):
    with pytest.raises(KernelError) as caught:
        approvals.allow_project(tmp_path)
    assert caught.value.code == "invalid_approvals"


def test_outside_path_covers_its_content_for_one_project(approvals, tmp_path):
    first, second, outside = (tmp_path / name for name in ("p1", "p2", "out"))
    for folder in (first, second, outside / "deep"):
        folder.mkdir(parents=True)
    approvals.allow_path(first, outside)
    assert approvals.path_allowed(first, outside / "deep/file.md") and approvals.path_allowed(first, outside)
    assert not approvals.path_allowed(first, tmp_path)
    assert not approvals.path_allowed(second, outside)
    assert approvals.revoke_path(first, outside)
    assert not approvals.path_allowed(first, outside)
