"""Rehearse migration, backup/restore and image rollback using disposable Docker resources only."""

# Assertions are acceptance checks; SQL interpolation uses only generated UUIDs and fixed DB names.
# ruff: noqa: S101, S608

import argparse
import json
import shutil
import subprocess
import time
import uuid
from pathlib import Path


def docker(*args: str, input_data: bytes | None = None) -> bytes:
    executable = shutil.which("docker")
    if executable is None:
        raise RuntimeError("Docker executable is required")
    result = subprocess.run(  # noqa: S603
        [executable, *args], input=input_data, capture_output=True, timeout=180, check=False
    )
    if result.returncode:
        # Docker errors can contain env/DSN values. Report the operation without its arguments.
        raise RuntimeError(f"Docker {args[0]} failed ({result.returncode})")
    return result.stdout


def main() -> None:
    if not __debug__:
        raise RuntimeError("Run this acceptance drill without Python optimization")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--candidate-image", required=True)
    parser.add_argument("--previous-image", required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    prefix = f"heh-w15-drill-{uuid.uuid4().hex[:10]}"
    network, pg, api = f"{prefix}-net", f"{prefix}-pg", f"{prefix}-api"
    password = uuid.uuid4().hex
    database, restored = "heh_test_w15_drill", "heh_test_w15_restore"
    dsn = f"postgresql://heh:{password}@{pg}:5432/{database}"
    candidate_id = docker("image", "inspect", args.candidate_image, "--format", "{{.Id}}")
    previous_id = docker("image", "inspect", args.previous_image, "--format", "{{.Id}}")
    assert candidate_id != previous_id, "Rollback requires two different existing images"
    created: list[str] = []
    network_created = False
    report: dict[str, object] = {}
    try:
        docker("network", "create", "--internal", network)
        network_created = True
        docker(
            "run",
            "--rm",
            "-d",
            "--name",
            pg,
            "--network",
            network,
            "--tmpfs",
            "/var/lib/postgresql/data:rw,size=256m",
            "-e",
            f"POSTGRES_DB={database}",
            "-e",
            "POSTGRES_USER=heh",
            "-e",
            f"POSTGRES_PASSWORD={password}",
            "postgres:17-alpine",
        )
        created.append(pg)
        for _ in range(60):
            try:
                docker("exec", pg, "pg_isready", "-U", "heh", "-d", database)
                break
            except RuntimeError:
                time.sleep(0.5)
        else:
            raise RuntimeError("Disposable PostgreSQL startup timed out")
        docker(
            "run",
            "--rm",
            "--network",
            network,
            "-e",
            f"HEH_DATABASE_URL={dsn}",
            args.candidate_image,
            "alembic",
            "upgrade",
            "head",
        )

        def sql(db: str, statement: str) -> bytes:
            return docker(
                "exec",
                pg,
                "psql",
                "-U",
                "heh",
                "-d",
                db,
                "-v",
                "ON_ERROR_STOP=1",
                "-Atc",
                statement,
            )

        owner = str(uuid.uuid4())
        sql(
            database,
            f"INSERT INTO users(id,auth_provider_sub) VALUES ('{owner}','{owner}');"
            f"INSERT INTO user_preferences(user_id) VALUES ('{owner}');",
        )
        sql(
            database,
            "INSERT INTO saved_searches(id,user_id,query_text,canonical_criteria,"
            "schema_version,parser_version,client_id) VALUES "
            f"('{uuid.uuid4()}','{owner}','w15-synthetic','{{}}','2.0','unknown','drill');",
        )
        before = sql(database, "SELECT count(*) FROM users;")
        backup = docker(
            "exec",
            pg,
            "pg_dump",
            "-U",
            "heh",
            "-d",
            database,
            "--format=custom",
            "--no-owner",
            "--no-acl",
        )
        sql(database, f"CREATE DATABASE {restored};")
        docker(
            "exec",
            "-i",
            pg,
            "pg_restore",
            "-U",
            "heh",
            "-d",
            restored,
            "--no-owner",
            "--no-acl",
            "--exit-on-error",
            input_data=backup,
        )
        assert sql(restored, "SELECT count(*) FROM users;") == before == b"1\n"
        assert sql(restored, "SELECT count(*) FROM user_preferences;") == b"1\n"
        assert sql(restored, "SELECT count(*) FROM saved_searches;") == b"1\n"
        assert sql(restored, "SELECT version_num FROM alembic_version;") == b"20261130_0003\n"
        assert (
            sql(
                restored,
                "SELECT count(*) FROM pg_tables WHERE schemaname='public' AND rowsecurity;",
            )
            == b"5\n"
        )
        sql(restored, f"DELETE FROM users WHERE id='{owner}';")
        assert sql(restored, "SELECT count(*) FROM user_preferences;") == b"0\n"
        assert sql(restored, "SELECT count(*) FROM saved_searches;") == b"0\n"

        smoke = """import json,os,urllib.request
base='http://127.0.0.1:8000/api/v1'
def request(path,data=None):
 body=None if data is None else json.dumps(data).encode()
 req=urllib.request.Request(base+path,data=body,headers={'Content-Type':'application/json'})
 with urllib.request.urlopen(req,timeout=5) as response: return json.load(response)
assert os.getuid()==10001
assert request('/health/live')['status']=='ok'
ready=request('/health/ready')
assert ready['mapping_snapshot']=='ready' and ready['db_status']=='ok'
assert request('/account/status')=={'available':False}
parsed=request('/search/parse',{'text':'3000 altı siyah mont'})
assert request('/search/resolve',{'intent':parsed['intent']})
"""
        for image in [args.candidate_image, args.previous_image]:
            docker(
                "run",
                "--rm",
                "-d",
                "--name",
                api,
                "--network",
                network,
                "--read-only",
                "--tmpfs",
                "/tmp:rw,noexec,nosuid,size=64m",  # noqa: S108 -- container-private tmpfs
                "--cap-drop",
                "ALL",
                "--security-opt",
                "no-new-privileges:true",
                "-e",
                "HEH_ENV=staging",
                "-e",
                "HEH_ENABLE_ACCOUNT_SYNC=false",
                "-e",
                f"HEH_DATABASE_URL={dsn}",
                image,
            )
            created.append(api)
            for _ in range(60):
                try:
                    docker("exec", api, "python", "-c", smoke)
                    break
                except RuntimeError:
                    time.sleep(0.5)
            else:
                raise RuntimeError("Image HTTP readiness/guest smoke failed")
            docker("stop", api)
            created.remove(api)
        report = {
            "scope": "LOCAL_DISPOSABLE_DRILL_NOT_LIVE_STAGING",
            "migration": "PASS",
            "backup_restore_counts_schema_rls_cascade": "PASS",
            "candidate_and_previous_image_http_smoke": "PASS",
            "uid": 10001,
            "candidate_image_id": candidate_id.decode().strip(),
            "previous_image_id": previous_id.decode().strip(),
            "accounts_enabled": False,
            "network": "internal",
            "host_ports": [],
            "tls_managed_db_remote_backup_and_alerting": "VERIFY_REQUIRED",
        }
    finally:
        for container in reversed(created):
            docker("stop", container)
        if network_created:
            docker("network", "rm", network)
    report["cleanup"] = "PASS"
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report))


if __name__ == "__main__":
    main()
