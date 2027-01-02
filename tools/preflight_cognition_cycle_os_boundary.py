"""Disposable WSL permission and process isolation check for cognition pilots.

Run as root in WSL. This creates random sentinel data only, verifies the
configured custodian/runner/oracle boundary, and removes every sentinel before
returning. It does not create or inspect a real cohort or answer key.
"""
from __future__ import annotations

import argparse
import grp
import os
import pwd
import secrets
import socket
import stat
import subprocess
from pathlib import Path

from tools.cognition_cycle_paths import cycle_root

try:
    from .cognition_cycle_os_boundary_contract import (
        BASELINE_ARMS,
        FAILURE_CONFLICT_V3_ARMS,
        FAILURE_CONFLICT_CACHE_V6_ARMS,
        FAIL_FAST_V4_ARMS,
        SHARED_PREFIX_V5_ARMS,
        LIBRARY_ARMS,
        PROCEDURE_HISTORY_V2_ARMS,
        TREATMENT_ARMS,
        valid_custodian_response_group_membership,
    )
except ImportError:  # direct `python tools/preflight_...py` invocation
    from cognition_cycle_os_boundary_contract import (
        BASELINE_ARMS,
        FAILURE_CONFLICT_V3_ARMS,
        FAILURE_CONFLICT_CACHE_V6_ARMS,
        FAIL_FAST_V4_ARMS,
        SHARED_PREFIX_V5_ARMS,
        LIBRARY_ARMS,
        PROCEDURE_HISTORY_V2_ARMS,
        TREATMENT_ARMS,
        valid_custodian_response_group_membership,
    )


ROOT = cycle_root()
PRIVATE = ROOT / "private"
INBOX = ROOT / "inbox"
RESPONSES = ROOT / "responses"
SCORES = ROOT / "scores"
LEARNERS = ROOT / "learners"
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


def _run_as(user: str, code: str, *, check: bool = True
        ) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["runuser", "-u", user, "--", "python3", "-c", code],
        text=True, capture_output=True, check=check, timeout=10,
    )


def _assert_permission_denied(user: str, expression: str, label: str) -> None:
    code = ("try:\n " + expression + "\n"
        "except PermissionError:\n print('PERMISSION_DENIED')\n"
        "except OSError as error:\n print(type(error).__name__); raise\n"
        "else:\n print('ACCESS_ALLOWED'); raise SystemExit(3)")
    result = _run_as(user, code, check=False)
    if result.returncode != 0 or result.stdout.strip() != "PERMISSION_DENIED":
        raise RuntimeError(f"isolation_check_failed:{label}")
    print(f"PASS:{label}")


def _assert_readable(user: str, path: Path, expected: str, label: str) -> None:
    code = (f"assert open({str(path)!r}, encoding='ascii').read() "
        f"== {expected!r}")
    result = _run_as(user, code, check=False)
    if result.returncode != 0:
        raise RuntimeError(f"isolation_check_failed:{label}")
    print(f"PASS:{label}")


def _group_membership(user: str) -> set[str]:
    entry = pwd.getpwnam(user)
    result = {group.gr_name for group in grp.getgrall()
        if user in group.gr_mem or group.gr_gid == entry.pw_gid}
    return result


def _check_layout(arms: dict[str, str]) -> None:
    if os.geteuid() != 0:
        raise RuntimeError("run_as_root_inside_wsl")
    custodian = pwd.getpwnam(CUSTODIAN)
    oracle = pwd.getpwnam(ORACLE)
    if (custodian.pw_uid == 0 or oracle.pw_uid == 0
            or custodian.pw_uid == oracle.pw_uid):
        raise RuntimeError("trusted_identity_uid_invalid")
    grp.getgrnam(SEALED_GROUP)
    grp.getgrnam(LIBRARY_GROUP)
    if not all(path.is_dir() and not path.is_symlink() for path in (
            ROOT, PRIVATE, INBOX, RESPONSES, SCORES, LEARNERS,
            SOURCE_ARCHIVE)):
        raise RuntimeError("sentient_cycle_directory_missing_or_symlinked")
    oracle_groups = _group_membership(ORACLE)
    custodian_groups = _group_membership(CUSTODIAN)
    if (SEALED_GROUP not in oracle_groups
            or SEALED_GROUP not in custodian_groups
            or oracle_groups.intersection({"sudo", "wheel"})
            or custodian_groups.intersection({"sudo", "wheel"})):
        raise RuntimeError("custodian_or_oracle_group_membership_invalid")
    if not valid_custodian_response_group_membership(custodian_groups):
        raise RuntimeError("custodian_response_group_membership_invalid")
    private_stat = os.stat(PRIVATE)
    if (private_stat.st_uid != pwd.getpwnam(CUSTODIAN).pw_uid
            or private_stat.st_gid != grp.getgrnam(SEALED_GROUP).gr_gid
            or stat.S_IMODE(private_stat.st_mode) != 0o750):
        raise RuntimeError("private_directory_owner_or_mode_invalid")
    root_stat = os.stat(ROOT)
    if (root_stat.st_uid != 0 or root_stat.st_gid != 0
            or stat.S_IMODE(root_stat.st_mode) != 0o711):
        raise RuntimeError("sentient_cycle_parent_owner_or_mode_invalid")
    expected_directories = [
        (INBOX, "root", "root", 0o711),
        (RESPONSES, "root", "root", 0o711),
        (SCORES, ORACLE, SEALED_GROUP, 0o2770),
        (LEARNERS, "root", "root", 0o711),
    ]
    runner_uids: set[int] = set()
    for slug in arms.values():
        runner = f"sc-runner-{slug}"
        runner_entry = pwd.getpwnam(runner)
        input_group = f"sc-in-{slug}"
        response_group = f"sc-out-{slug}"
        runner_groups = _group_membership(runner)
        runner_uid = runner_entry.pw_uid
        library_access = slug.startswith("lib-")
        if (runner_uid == 0 or runner_uid in runner_uids
                or runner_uid in {custodian.pw_uid, oracle.pw_uid}
                or runner_entry.pw_dir != "/nonexistent"
                or runner_entry.pw_shell != "/usr/sbin/nologin"
                or runner_groups != ({runner, input_group, response_group,
                    LIBRARY_GROUP} if library_access else
                    {runner, input_group, response_group})):
            raise RuntimeError(f"runner_identity_invalid:{slug}")
        runner_uids.add(runner_uid)
        if input_group not in custodian_groups or response_group not in oracle_groups:
            raise RuntimeError(f"custody_group_membership_invalid:{slug}")
        expected_directories.extend((
            (INBOX / slug, CUSTODIAN, input_group, 0o2750),
            (RESPONSES / slug, runner, response_group, 0o2770),
            (LEARNERS / slug, runner, runner, 0o700),
        ))
    expected_directories.append((SOURCE_ARCHIVE, CUSTODIAN,
        LIBRARY_GROUP, 0o2750))
    if any(slug in LIBRARY_ARMS.values() for slug in arms.values()):
        expected_directories.append((ARM_LIBRARY_INVENTORIES, CUSTODIAN,
            LIBRARY_GROUP, 0o2750))
        for slug in LIBRARY_ARMS.values():
            expected_directories.append((ARM_LIBRARY_INVENTORIES / slug,
                CUSTODIAN, f"sc-in-{slug}", 0o2750))
    for path, owner, group, mode in expected_directories:
        observed = os.stat(path)
        if (observed.st_uid != pwd.getpwnam(owner).pw_uid
                or observed.st_gid != grp.getgrnam(group).gr_gid
                or stat.S_IMODE(observed.st_mode) != mode):
            raise RuntimeError("sentient_cycle_directory_owner_or_mode_invalid")


def preflight(arms: dict[str, str] = ARMS) -> None:
    """Check one disjoint set of runner identities with disposable sentinels."""
    _check_layout(arms)
    nonce = secrets.token_hex(24)
    private_file = PRIVATE / f".preflight-private-{nonce}"
    score_file = SCORES / f".preflight-score-{nonce}"
    input_files = {slug: INBOX / slug / f".preflight-input-{nonce}"
        for slug in arms.values()}
    response_files = {slug: RESPONSES / slug / f".preflight-response-{nonce}"
        for slug in arms.values()}
    learner_files = {slug: LEARNERS / slug / f".preflight-state-{nonce}"
        for slug in arms.values()}
    inventory_file = SOURCE_ARCHIVE / f".preflight-library-{nonce}"
    arm_inventory_files = {slug: ARM_LIBRARY_INVENTORIES / slug
        / f".preflight-library-{nonce}"
        for slug in LIBRARY_ARMS.values() if slug in arms.values()}
    oracle_process: subprocess.Popen[bytes] | None = None
    listener = socket.socket()
    try:
        private_file.write_text(nonce, encoding="ascii")
        os.chown(private_file, pwd.getpwnam(CUSTODIAN).pw_uid,
            grp.getgrnam(SEALED_GROUP).gr_gid)
        os.chmod(private_file, 0o640)
        for slug, path in input_files.items():
            path.write_text(f"authorized-input:{slug}", encoding="ascii")
            os.chown(path, pwd.getpwnam(CUSTODIAN).pw_uid,
                grp.getgrnam(f"sc-in-{slug}").gr_gid)
            os.chmod(path, 0o440)
        score_file.write_text("oracle-only", encoding="ascii")
        os.chown(score_file, pwd.getpwnam(ORACLE).pw_uid,
            grp.getgrnam(SEALED_GROUP).gr_gid)
        os.chmod(score_file, 0o640)
        inventory_file.write_text("answer-free-library-inventory", encoding="ascii")
        os.chown(inventory_file, pwd.getpwnam(CUSTODIAN).pw_uid,
            grp.getgrnam(LIBRARY_GROUP).gr_gid)
        os.chmod(inventory_file, 0o440)
        for slug, path in arm_inventory_files.items():
            path.write_text(f"answer-free-library-inventory:{slug}",
                encoding="ascii")
            os.chown(path, pwd.getpwnam(CUSTODIAN).pw_uid,
                grp.getgrnam(f"sc-in-{slug}").gr_gid)
            os.chmod(path, 0o440)

        _assert_readable(ORACLE, private_file, nonce,
            "oracle-can-read-sealed")
        _assert_readable(ORACLE, score_file, "oracle-only",
            "oracle-can-read-score")
        for slug in arms.values():
            runner = f"sc-runner-{slug}"
            if slug.startswith("lib-"):
                _assert_readable(runner, inventory_file,
                    "answer-free-library-inventory",
                    f"library-runner-can-read-answer-free-inventory:{slug}")
                own_inventory = arm_inventory_files.get(slug)
                if own_inventory is not None:
                    _assert_readable(runner, own_inventory,
                        f"answer-free-library-inventory:{slug}",
                        f"library-runner-can-read-own-inventory:{slug}")
                    for other_slug, other_inventory in arm_inventory_files.items():
                        if other_slug != slug:
                            _assert_permission_denied(runner,
                                f"open({str(other_inventory)!r}, encoding='ascii').read()",
                                f"library-runner-cannot-read-other-inventory:{slug}:{other_slug}")
            else:
                _assert_permission_denied(runner,
                    f"open({str(inventory_file)!r}, encoding='ascii').read()",
                    f"no-library-runner-cannot-read-library-inventory:{slug}")
            _assert_readable(runner, input_files[slug],
                f"authorized-input:{slug}",
                f"runner-can-read-own-input:{slug}")
            _assert_permission_denied(runner,
                f"open({str(private_file)!r}, encoding='ascii').read()",
                f"runner-cannot-read-private:{slug}")
            _assert_permission_denied(runner,
                f"open({str(input_files[slug])!r}, 'w').write('tamper')",
                f"runner-cannot-write-input:{slug}")
            _assert_permission_denied(runner,
                f"open({str(score_file)!r}, encoding='ascii').read()",
                f"runner-cannot-read-score:{slug}")
            _assert_permission_denied(runner,
                f"open({str(score_file)!r}, 'a').write('tamper')",
                f"runner-cannot-write-score:{slug}")
            learner_file = learner_files[slug]
            write_state = _run_as(runner,
                f"open({str(learner_file)!r}, 'x', encoding='ascii').write('retained-state:{slug}')",
                check=False)
            if write_state.returncode:
                raise RuntimeError(f"isolation_check_failed:learner_write:{slug}")
            _assert_readable(runner, learner_file, f"retained-state:{slug}",
                f"runner-reloads-own-state-after-process-restart:{slug}")
            response_file = response_files[slug]
            response_code = (
                f"open({str(response_file)!r}, 'x', encoding='ascii').write("
                f"'answer-free-response:{slug}')")
            write = _run_as(runner, response_code, check=False)
            if write.returncode:
                raise RuntimeError(f"isolation_check_failed:runner_response:{slug}")
            _assert_readable(ORACLE, response_file,
                f"answer-free-response:{slug}",
                f"oracle-can-read-response:{slug}")
            if slug == "nolib-none":
                _assert_readable(CUSTODIAN, response_file,
                    f"answer-free-response:{slug}",
                    "custodian-can-read-source-archive-response")
            else:
                _assert_permission_denied(CUSTODIAN,
                    f"open({str(response_file)!r}, encoding='ascii').read()",
                    f"custodian-cannot-read-other-arm-response:{slug}")
            for other_slug in arms.values():
                if other_slug == slug:
                    continue
                _assert_permission_denied(runner,
                    f"open({str(input_files[other_slug])!r}, encoding='ascii').read()",
                    f"runner-cannot-read-other-input:{slug}:{other_slug}")
                _assert_permission_denied(runner,
                    f"open({str(response_files[other_slug])!r}, encoding='ascii').read()",
                    f"runner-cannot-read-other-response:{slug}:{other_slug}")
                _assert_permission_denied(runner,
                    f"open({str(response_files[other_slug])!r}, 'w').write('tamper')",
                    f"runner-cannot-write-other-response:{slug}:{other_slug}")
                _assert_permission_denied(runner,
                    f"open({str(learner_files[other_slug])!r}, encoding='ascii').read()",
                    f"runner-cannot-read-other-state:{slug}:{other_slug}")
        print("PASS:all-runners-can-read-own-input-and-return-responses")

        # The long-lived sentinel process has no cohort data. Its environment
        # is deliberately disposable and checked only for process isolation.
        runner = f"sc-runner-{next(iter(arms.values()))}"
        oracle_process = subprocess.Popen(
            ["runuser", "-u", ORACLE, "--preserve-environment", "--",
             "python3", "-c",
             "import os,time; print(os.getpid(), flush=True); time.sleep(30)"],
            env={**os.environ, "SENTIENT_CYCLE_PREFLIGHT_SECRET": nonce},
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
        if oracle_process.stdout is None:
            raise RuntimeError("isolation_check_failed:oracle_process_pipe")
        line = oracle_process.stdout.readline().decode("ascii").strip()
        if not line.isdecimal():
            raise RuntimeError("isolation_check_failed:oracle_process_start")
        oracle_pid = int(line)
        process_uid = Path(f"/proc/{oracle_pid}/status").read_text(
            encoding="ascii")
        uid_line = next((line for line in process_uid.splitlines()
            if line.startswith("Uid:")), "")
        if (not uid_line or int(uid_line.split()[1])
                != pwd.getpwnam(ORACLE).pw_uid):
            raise RuntimeError("isolation_check_failed:oracle_process_uid")
        _assert_permission_denied(runner,
            f"open('/proc/{oracle_pid}/environ', 'rb').read()",
            "runner-cannot-read-oracle-environment")
        _assert_permission_denied(runner,
            f"open('/proc/{oracle_pid}/mem', 'rb').read(1)",
            "runner-cannot-read-oracle-memory")

        listener.bind(("127.0.0.1", 0))
        listener.listen(1)
        port = listener.getsockname()[1]
        net = subprocess.run([
            "unshare", "--net", "runuser", "-u", runner, "--", "python3",
            "-c", ("import socket,sys; s=socket.socket(); s.settimeout(.5); "
                "\ntry:\n "
                f"s.connect(('127.0.0.1', {port}))\n "
                "print('NETWORK_REACHABLE'); sys.exit(7)\n"
                "except OSError:\n print('NETWORK_BLOCKED')"),
        ], text=True, capture_output=True, timeout=5, check=False)
        if net.returncode != 0 or net.stdout.strip() != "NETWORK_BLOCKED":
            raise RuntimeError("isolation_check_failed:runner-network-isolated")
        print("PASS:runner-network-isolated")
    finally:
        listener.close()
        if oracle_process is not None and oracle_process.poll() is None:
            os.killpg(oracle_process.pid, 9)
            oracle_process.wait(timeout=5)
        for path in (private_file, score_file, inventory_file,
                *input_files.values(),
                *response_files.values(), *learner_files.values(),
                *arm_inventory_files.values()):
            try:
                path.unlink()
            except FileNotFoundError:
                pass
    print("PASS:preflight-sentinels-removed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--four-arm-baseline", action="store_true",
        help="preflight the isolated incremental-history baseline identities")
    arguments = parser.parse_args()
    preflight(BASELINE_ARMS if arguments.four_arm_baseline else RUNNER_ARMS)
