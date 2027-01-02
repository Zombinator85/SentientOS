"""Provision isolated WSL identities and directories for cognition arms.

Run as root inside WSL after installing the custodian and oracle accounts.
This provisions the seven cycle arms, four history-baseline arms, three
Stitch-comparison treatment arms, two v2 procedure-history library arms, one
failure-conflict arm, two V6 cache-ablation arms, and one fail-fast
support-search arm.
The operation is additive and refuses to replace directories or accounts.
"""
from __future__ import annotations

import grp
import os
import pwd
import stat
import subprocess
from pathlib import Path

try:
    from .cognition_cycle_os_boundary_contract import (
        BASELINE_ARMS,
        FAILURE_CONFLICT_V3_ARMS,
        FAILURE_CONFLICT_CACHE_V6_ARMS,
        FAIL_FAST_V4_ARMS,
        SHARED_PREFIX_V5_ARMS,
        LIBRARY_ARMS,
        PROCEDURE_HISTORY_V2_ARMS,
        SOURCE_RESPONSE_GROUP,
        TREATMENT_ARMS,
    )
    from .cognition_cycle_paths import BASE_ROOT, cycle_root, cycle_run_id
except ImportError:  # direct `python tools/provision_...py` invocation
    from cognition_cycle_os_boundary_contract import (
        BASELINE_ARMS,
        FAILURE_CONFLICT_V3_ARMS,
        FAILURE_CONFLICT_CACHE_V6_ARMS,
        FAIL_FAST_V4_ARMS,
        SHARED_PREFIX_V5_ARMS,
        LIBRARY_ARMS,
        PROCEDURE_HISTORY_V2_ARMS,
        SOURCE_RESPONSE_GROUP,
        TREATMENT_ARMS,
    )
    from cognition_cycle_paths import BASE_ROOT, cycle_root, cycle_run_id


ROOT = cycle_root()
PRIVATE = ROOT / "private"
INBOX = ROOT / "inbox"
RESPONSES = ROOT / "responses"
LEARNERS = ROOT / "learners"
SCORES = ROOT / "scores"
SOURCE_ARCHIVE = ROOT / "source-archive"
ARM_LIBRARY_INVENTORIES = SOURCE_ARCHIVE / "arm-inventories"
CUSTODIAN = "sentient-custodian"
ORACLE = "sentient-oracle"
SEALED_GROUP = "sentient-cycle-sealed"
LIBRARY_GROUP = "sentient-cycle-library"

ARMS = {
    "no-library-no-history": "nolib-none",
    "library-no-history": "lib-none",
    "no-library-static-history": "nolib-static",
    "library-static-history": "lib-static",
    "no-library-cumulative-history": "nolib-cum",
    "library-cumulative-history": "lib-cum",
    "ordinary-exposure": "exposure",
}
RUNNER_ARMS = {**ARMS, **BASELINE_ARMS, **TREATMENT_ARMS,
    **PROCEDURE_HISTORY_V2_ARMS, **FAILURE_CONFLICT_V3_ARMS,
    **FAILURE_CONFLICT_CACHE_V6_ARMS, **FAIL_FAST_V4_ARMS}
RUNNER_ARMS.update(SHARED_PREFIX_V5_ARMS)


def _command(*args: str) -> None:
    subprocess.run(args, check=True, text=True, capture_output=True,
        timeout=10)


def _ensure_group(name: str) -> None:
    try:
        grp.getgrnam(name)
    except KeyError:
        _command("groupadd", "--system", name)


def _ensure_user(name: str) -> None:
    try:
        entry = pwd.getpwnam(name)
        if (entry.pw_uid == 0 or entry.pw_dir != "/nonexistent"
                or entry.pw_shell != "/usr/sbin/nologin"):
            raise RuntimeError(f"existing_runner_account_invalid:{name}")
        return
    except KeyError:
        pass
    _command("useradd", "--system", "--no-create-home", "--home-dir",
        "/nonexistent", "--shell", "/usr/sbin/nologin", name)
    _command("passwd", "--lock", name)


def _ensure_member(user: str, group: str) -> None:
    members = set(grp.getgrnam(group).gr_mem)
    if user not in members:
        _command("gpasswd", "--add", user, group)


def _check_root_directory(path: Path, mode: int) -> None:
    info = path.lstat()
    if (stat.S_ISLNK(info.st_mode) or not stat.S_ISDIR(info.st_mode)
            or info.st_uid != 0 or info.st_gid != 0
            or stat.S_IMODE(info.st_mode) != mode):
        raise RuntimeError(f"existing_parent_directory_mismatch:{path.name}")


def _ensure_directory(path: Path, *, owner: int, group: int, mode: int,
        label: str) -> None:
    created = False
    try:
        path.mkdir(mode=mode)
        created = True
    except FileExistsError:
        pass
    if created:
        os.chown(path, owner, group)
        os.chmod(path, mode)
    info = path.lstat()
    if (stat.S_ISLNK(info.st_mode) or not stat.S_ISDIR(info.st_mode)
            or info.st_uid != owner or info.st_gid != group
            or stat.S_IMODE(info.st_mode) != mode):
        raise RuntimeError(f"run_namespace_directory_invalid:{label}")


def _prepare_run_namespace(*, custodian_uid: int, oracle_uid: int,
        sealed_gid: int) -> None:
    """Create only the new run's isolated root; never alter the legacy root."""
    if cycle_run_id() is None:
        return
    base_info = BASE_ROOT.lstat()
    if (stat.S_ISLNK(base_info.st_mode) or not stat.S_ISDIR(base_info.st_mode)
            or base_info.st_uid != 0 or base_info.st_gid != 0
            or stat.S_IMODE(base_info.st_mode) != 0o711):
        raise RuntimeError("cycle_namespace_base_root_invalid")
    runs_root = BASE_ROOT / "runs"
    if not runs_root.exists():
        runs_root.mkdir(mode=0o711)
        os.chown(runs_root, 0, 0)
        os.chmod(runs_root, 0o711)
    _check_root_directory(runs_root, 0o711)
    _ensure_directory(ROOT, owner=0, group=0, mode=0o711, label="root")
    _ensure_directory(PRIVATE, owner=custodian_uid, group=sealed_gid,
        mode=0o750, label="private")
    _ensure_directory(SCORES, owner=oracle_uid, group=sealed_gid,
        mode=0o2770, label="scores")
    for path in (INBOX, RESPONSES, LEARNERS):
        _ensure_directory(path, owner=0, group=0, mode=0o711,
            label=path.name)


def provision() -> None:
    if os.geteuid() != 0:
        raise RuntimeError("run_as_root_inside_wsl")
    custodian = pwd.getpwnam(CUSTODIAN)
    oracle = pwd.getpwnam(ORACLE)
    if (custodian.pw_uid == oracle.pw_uid
            or custodian.pw_uid == 0 or oracle.pw_uid == 0):
        raise RuntimeError("custodian_or_oracle_identity_invalid")
    _prepare_run_namespace(custodian_uid=custodian.pw_uid,
        oracle_uid=oracle.pw_uid, sealed_gid=grp.getgrnam(SEALED_GROUP).gr_gid)
    for name, entry in ((CUSTODIAN, custodian), (ORACLE, oracle)):
        groups = {group.gr_name for group in grp.getgrall()
            if name in group.gr_mem or group.gr_gid == entry.pw_gid}
        if groups.intersection({"sudo", "wheel"}):
            raise RuntimeError(f"trusted_identity_has_root_group:{name}")
    grp.getgrnam(SEALED_GROUP)
    _ensure_group(LIBRARY_GROUP)
    if not SOURCE_ARCHIVE.exists():
        SOURCE_ARCHIVE.mkdir(mode=0o2750)
    if not SOURCE_ARCHIVE.is_dir() or SOURCE_ARCHIVE.is_symlink():
        raise RuntimeError("source_archive_directory_invalid")
    os.chown(SOURCE_ARCHIVE, custodian.pw_uid,
        grp.getgrnam(LIBRARY_GROUP).gr_gid)
    os.chmod(SOURCE_ARCHIVE, 0o2750)
    if not LEARNERS.exists():
        LEARNERS.mkdir(mode=0o711)
    for path in (ROOT, INBOX, RESPONSES, LEARNERS):
        if not path.is_dir() or path.is_symlink():
            raise RuntimeError(f"required_directory_missing:{path.name}")
    _check_root_directory(ROOT, 0o711)

    # Existing parent directories are empty in the initial setup. On a later
    # idempotent run, only known arm directories are accepted.
    expected_inbox = set(RUNNER_ARMS.values())
    expected_responses = set(RUNNER_ARMS.values())
    expected_learners = set(RUNNER_ARMS.values())
    if set(os.listdir(INBOX)) - expected_inbox:
        raise RuntimeError("inbox_contains_unmanaged_entries")
    if set(os.listdir(RESPONSES)) - expected_responses:
        raise RuntimeError("responses_contains_unmanaged_entries")
    if set(os.listdir(LEARNERS)) - expected_learners:
        raise RuntimeError("learners_contains_unmanaged_entries")

    runner_uids: set[int] = set()
    for condition, slug in RUNNER_ARMS.items():
        runner = f"sc-runner-{slug}"
        input_group = f"sc-in-{slug}"
        response_group = f"sc-out-{slug}"
        _ensure_group(input_group)
        _ensure_group(response_group)
        _ensure_user(runner)
        runner_uid = pwd.getpwnam(runner).pw_uid
        if runner_uid in runner_uids:
            raise RuntimeError(f"runner_uid_reused:{condition}")
        runner_uids.add(runner_uid)
        _ensure_member(CUSTODIAN, input_group)
        _ensure_member(runner, input_group)
        _ensure_member(runner, response_group)
        _ensure_member(ORACLE, response_group)
        if condition == "no-library-no-history":
            # The custodian builds the qualified source archive from this
            # arm's closed, answer-free runner responses.
            _ensure_member(CUSTODIAN, SOURCE_RESPONSE_GROUP)
        if slug.startswith("lib-"):
            _ensure_member(runner, LIBRARY_GROUP)

        runner_groups = {group.gr_name for group in grp.getgrall()
            if runner in group.gr_mem
            or group.gr_gid == pwd.getpwnam(runner).pw_gid}
        expected_groups = {runner, input_group, response_group}
        if slug.startswith("lib-"):
            expected_groups.add(LIBRARY_GROUP)
        if runner_groups != expected_groups:
            raise RuntimeError(f"runner_privilege_too_broad:{condition}")

        input_dir = INBOX / slug
        output_dir = RESPONSES / slug
        learner_dir = LEARNERS / slug
        input_dir.mkdir(mode=0o2750, exist_ok=True)
        output_dir.mkdir(mode=0o2770, exist_ok=True)
        learner_dir.mkdir(mode=0o700, exist_ok=True)
        if any(path.is_symlink() for path in (
                input_dir, output_dir, learner_dir)):
            raise RuntimeError(f"arm_directory_is_symlink:{condition}")
        os.chown(input_dir, custodian.pw_uid, grp.getgrnam(input_group).gr_gid)
        os.chmod(input_dir, 0o2750)
        os.chown(output_dir, pwd.getpwnam(runner).pw_uid,
            grp.getgrnam(response_group).gr_gid)
        os.chmod(output_dir, 0o2770)
        os.chown(learner_dir, pwd.getpwnam(runner).pw_uid,
            pwd.getpwnam(runner).pw_gid)
        os.chmod(learner_dir, 0o700)

    if not ARM_LIBRARY_INVENTORIES.exists():
        ARM_LIBRARY_INVENTORIES.mkdir(mode=0o2750)
    if ARM_LIBRARY_INVENTORIES.is_symlink() or not ARM_LIBRARY_INVENTORIES.is_dir():
        raise RuntimeError("arm_library_inventory_root_invalid")
    os.chown(ARM_LIBRARY_INVENTORIES, custodian.pw_uid,
        grp.getgrnam(LIBRARY_GROUP).gr_gid)
    os.chmod(ARM_LIBRARY_INVENTORIES, 0o2750)
    for slug in LIBRARY_ARMS.values():
        arm_directory = ARM_LIBRARY_INVENTORIES / slug
        if not arm_directory.exists():
            arm_directory.mkdir(mode=0o2750)
        if arm_directory.is_symlink() or not arm_directory.is_dir():
            raise RuntimeError(f"arm_library_inventory_directory_invalid:{slug}")
        os.chown(arm_directory, custodian.pw_uid,
            grp.getgrnam("sc-in-" + slug).gr_gid)
        os.chmod(arm_directory, 0o2750)
    expected_arm_directories = set(LIBRARY_ARMS.values())
    if set(os.listdir(ARM_LIBRARY_INVENTORIES)) != expected_arm_directories:
        raise RuntimeError("arm_library_inventory_root_contains_unmanaged_entries")
    for slug in expected_arm_directories:
        entries = set(os.listdir(ARM_LIBRARY_INVENTORIES / slug))
        if entries - {"cycle-library-candidates.json"}:
            raise RuntimeError(
                f"arm_library_inventory_contains_unmanaged_entries:{slug}")

    os.chown(INBOX, 0, 0)
    os.chmod(INBOX, 0o711)
    os.chown(RESPONSES, 0, 0)
    os.chmod(RESPONSES, 0o711)
    os.chown(LEARNERS, 0, 0)
    os.chmod(LEARNERS, 0o711)
    _check_root_directory(INBOX, 0o711)
    _check_root_directory(RESPONSES, 0o711)
    _check_root_directory(LEARNERS, 0o711)
    archive_stat = os.stat(SOURCE_ARCHIVE)
    if (archive_stat.st_uid != custodian.pw_uid
            or archive_stat.st_gid != grp.getgrnam(LIBRARY_GROUP).gr_gid
            or stat.S_IMODE(archive_stat.st_mode) != 0o2750):
        raise RuntimeError("source_archive_owner_or_mode_invalid")
    arm_inventory_root_stat = os.stat(ARM_LIBRARY_INVENTORIES)
    if (arm_inventory_root_stat.st_uid != custodian.pw_uid
            or arm_inventory_root_stat.st_gid
                != grp.getgrnam(LIBRARY_GROUP).gr_gid
            or stat.S_IMODE(arm_inventory_root_stat.st_mode) != 0o2750):
        raise RuntimeError("arm_library_inventory_root_owner_or_mode_invalid")
    for slug in LIBRARY_ARMS.values():
        arm_directory = ARM_LIBRARY_INVENTORIES / slug
        arm_stat = os.stat(arm_directory)
        if (arm_stat.st_uid != custodian.pw_uid
                or arm_stat.st_gid != grp.getgrnam("sc-in-" + slug).gr_gid
                or stat.S_IMODE(arm_stat.st_mode) != 0o2750):
            raise RuntimeError(
                f"arm_library_inventory_owner_or_mode_invalid:{slug}")
    print(f"PASS:{len(RUNNER_ARMS)}-runner-identities-provisioned")
    print("PASS:arm-inboxes-and-responses-isolated")
    print("PASS:procedure-library-read-access-limited-to-library-arms")
    print("PASS:library-inventory-filesystem-scope-isolated-per-arm")


if __name__ == "__main__":
    provision()
