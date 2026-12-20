#!/usr/bin/env python3
"""Exercise the External Secrets rotation command with local service doubles."""

import base64
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
ROTATE = ROOT / "scripts/rotate-external-secrets-aws-key.sh"
SECRET_UNIT = Path("IaC/terragrunt-catalog/units/live/kubernetes-secrets/external-secrets-aws-ssm-auth/terragrunt.hcl")
GENERATED_UNIT = Path("IaC/homelab/us-west-2/shared/kubernetes-secrets/external-secrets-aws-ssm-auth")
SSM_UNIT = ROOT / "IaC/terragrunt-catalog/units/live/aws-ssm-parameters/terragrunt.hcl"
ACCESS = "/homelab/external-secrets/aws-ssm/access-key-id"
SECRET = "/homelab/external-secrets/aws-ssm/secret-access-key"
IAM_USER = "external-secrets_aws-ssm-auth"
ACCOUNT = "123456789012"
USER_ARN = f"arn:aws:iam::{ACCOUNT}:user/{IAM_USER}"
PROFILE = "fixture-admin"
MOCK_COMMANDS = ("aws", "conftest", "git", "kubectl", "shasum", "terragrunt")


def fixture_pair(generation):
    return {ACCESS: f"{generation}-fixture-id", SECRET: f"{generation}-fixture-value"}


OLD = fixture_pair("old")
NEW = fixture_pair("new")


def mock_aws(args, state):
    operator = args[:2] == ["--profile", PROFILE]
    service, action, *options = args[2:] if operator else args

    def option(name):
        return options[options.index(name) + 1]

    if service == "ssm":
        assert option("--region") == state["region"]
    if (service, action) == ("sts", "get-caller-identity"):
        return {"Account": ACCOUNT, "Arn": f"{USER_ARN}-admin" if operator else USER_ARN}
    if (service, action) == ("sts", "get-session-token"):
        assert not operator and option("--duration-seconds") == "900"
        return {"Credentials": {"AccessKeyId": "session-id", "SecretAccessKey": "session-value", "SessionToken": "session"}}
    if service == "ssm" and not operator:
        if action == "get-parameter" and option("--name") not in OLD and not os.environ.get("AWS_SESSION_TOKEN"):
            return {"Parameter": {"Name": option("--name"), "Value": "fixture-canary"}}
        sys.exit("AccessDenied")
    if service == "ssm" and action == "put-parameter":
        if "--cli-input-json" not in options:
            assert options.count("--no-overwrite") == 1
            state["lock"] = option("--value")
            return {"Version": 1}
        payload_file = Path(option("--cli-input-json").removeprefix("file://"))
        assert payload_file.is_file() and payload_file.stat().st_mode & 0o777 == 0o600
        assert payload_file.parent.stat().st_mode & 0o777 == 0o700
        payload = json.loads(payload_file.read_text())
        name = payload["Name"]
        state["writes"].append(payload)
        if state["rollback_fails"] and payload["Value"] == OLD[SECRET]:
            return None
        state["parameters"][name] = payload["Value"]
        return {"Version": 2}
    if service == "ssm" and action == "get-parameter":
        assert state["lock"] is not None
        return {"Parameter": {"Value": state["lock"]}}
    if service == "ssm" and action == "delete-parameter":
        assert state["lock"] is not None
        state["lock"] = None
        return {}
    if service == "ssm" and action == "get-parameters":
        assert "--with-decryption" in options
        return {"Parameters": [{"Name": name, "Value": value} for name, value in state["parameters"].items()],
                "InvalidParameters": []}

    assert service == "iam" and operator
    if action == "get-user":
        return {"User": {"UserName": IAM_USER, "Arn": USER_ARN,
                         "PermissionsBoundary": {"PermissionsBoundaryArn": f"arn:aws:iam::{ACCOUNT}:policy/fixture"}}}
    if action == "get-policy":
        return {"Policy": {"DefaultVersionId": "fixture-version"}}
    if action == "get-policy-version":
        return {"PolicyVersion": {"Document": {"Statement": [{
            "Sid": "DenyTemporarySessionCredentials", "Effect": "Deny", "Action": "*", "Resource": "*",
            "Condition": {"Null": {"aws:TokenIssueTime": "false"}, "Bool": {"aws:ViaAWSService": "false"}},
        }]}}}
    if action == "list-access-keys":
        return {"AccessKeyMetadata": [
            {"AccessKeyId": key, "Status": "Inactive" if key == state.get("inactive_key") else "Active"}
            for key in state["keys"]
        ]}
    if action == "create-access-key":
        assert option("--user-name") == IAM_USER and state["keys"] == [OLD[ACCESS]]
        state["keys"].append(NEW[ACCESS])
        return {"AccessKey": {"AccessKeyId": NEW[ACCESS], "SecretAccessKey": NEW[SECRET]}}
    if action == "delete-access-key":
        key = option("--access-key-id")
        assert key == NEW[ACCESS]
        state["keys"].remove(key)
        return {}
    raise AssertionError(f"Unexpected mocked AWS operation: {service} {action}")


def run_mock(command, args, directory):
    fixture = directory / "fixture.json"
    state = json.loads(fixture.read_text())
    if command == "aws":
        output = mock_aws(args, state)
        fixture.write_text(json.dumps(state))
        if output is None:
            sys.exit("Synthetic rollback write failure")
        print(json.dumps(output))
    elif command == "git":
        if args[:2] == ["rev-parse", "--show-toplevel"]:
            print(directory)
        elif args[2:] == ["branch", "--show-current"]:
            print("main")
        elif args[2] == "rev-parse":
            print("a" * 40)
        else:
            assert args[2] in ("fetch", "status")
    elif command == "kubectl":
        if args == ["config", "view", "--minify", "-o", "jsonpath={.clusters[0].cluster.server}"]:
            print("https://10.1.0.199:6443")
        elif args[:2] == ["config", "view"]:
            print(json.dumps({"clusters": [{"cluster": {"certificate-authority-data": "Zml4dHVyZQ=="}}]}))
        elif args[:2] == ["--request-timeout=15s", "get"]:
            assert args[2:] == ["--raw=/version"]
        else:
            assert args == ["-n", "external-secrets", "get", "secret", "aws-ssm-auth", "-o", "json"]
            data = {"access-key-id": OLD[ACCESS], "secret-access-key": OLD[SECRET]}
            print(json.dumps({"data": {key: base64.b64encode(value.encode()).decode() for key, value in data.items()}}))
    elif command == "shasum":
        assert args == ["-a", "256"] and sys.stdin.buffer.read() == b"fixture"
        print(state["ca_sha"])
    elif command == "terragrunt":
        if args == ["stack", "generate"]:
            return
        assert args[:2] == ["--log-disable", "plan"]
        assert os.environ["AWS_PROFILE"] == PROFILE
        sys.exit(23)
    else:
        raise AssertionError(f"Unexpected mocked command: {command}")


def verify_rotation(runtime_key, region, ca_sha, revision, *, rollback_fails):
    with tempfile.TemporaryDirectory(prefix="external-secrets-rotation-test-") as location:
        directory = Path(location)
        (directory / GENERATED_UNIT).mkdir(parents=True)
        (directory / SECRET_UNIT).parent.mkdir(parents=True)
        (directory / SECRET_UNIT).write_text(f"data_revision = {revision}\n")
        bin_dir = directory / "bin"
        bin_dir.mkdir()
        shim = bin_dir / "fixture-command"
        shim.write_bytes(Path(__file__).read_bytes())
        shim.chmod(0o700)
        for command in MOCK_COMMANDS:
            (bin_dir / command).symlink_to(shim)
        fixture = directory / "fixture.json"
        fixture.write_text(json.dumps({
            "keys": [OLD[ACCESS]], "parameters": OLD, "lock": None, "writes": [],
            "rollback_fails": rollback_fails, "region": region, "ca_sha": ca_sha,
        }))
        environment = {name: value for name, value in os.environ.items()
                       if not name.startswith("AWS_") and name not in ("BASH_ENV", "KUBECONFIG")}
        environment.update(PATH=f"{bin_dir}:{environment['PATH']}", TMPDIR=location,
                           ROTATION_FIXTURE=location)
        command = ["bash", str(ROTATE), PROFILE, revision]
        result = subprocess.run(command, cwd=directory, env=environment,
                                capture_output=True, text=True, timeout=30)
        state = json.loads(fixture.read_text())
        pairs = (NEW, OLD, NEW) if rollback_fails else (NEW, OLD)
        expected_writes = [{"Name": name, "Value": value, "Type": "SecureString",
                            "KeyId": runtime_key, "Overwrite": True}
                           for pair in pairs for name, value in pair.items()]
        assert result.returncode == 23, result.stderr
        assert state["writes"] == expected_writes, state["writes"]
        assert state["parameters"] == pairs[-1]
        assert state["keys"] == ([OLD[ACCESS], NEW[ACCESS]] if rollback_fails else [OLD[ACCESS]])
        assert ("SSM was recovered to the complete new pair" in result.stderr) == rollback_fails
        assert state["lock"] is None
        assert not list(directory.glob("homelab-external-secrets-key.*"))
        assert all(value not in result.stdout + result.stderr for value in (*OLD.values(), *NEW.values()))

        retry = subprocess.run(command, cwd=directory, env=environment,
                               capture_output=True, text=True, timeout=30)
        retried_state = json.loads(fixture.read_text())
        assert all(value not in retry.stdout + retry.stderr for value in (*OLD.values(), *NEW.values()))
        assert retried_state["lock"] is None
        assert not list(directory.glob("homelab-external-secrets-key.*"))
        if rollback_fails:
            recovery = "openwiki/guides/secrets-aws-ssm.md#recover-an-interrupted-external-secrets-key-rotation"
            assert recovery in result.stderr and "retry the reviewed rotation" not in result.stderr
            assert retry.returncode == 1
            assert "expected exactly one IAM access key before rotation" in retry.stderr
            assert recovery in retry.stderr
            assert retried_state == state

            # Another recovery may have already restored the prior pair and
            # deactivated the replacement while leaving its IAM slot occupied.
            state.update(parameters=OLD, inactive_key=NEW[ACCESS])
            fixture.write_text(json.dumps(state))
            inactive_retry = subprocess.run(command, cwd=directory, env=environment,
                                            capture_output=True, text=True, timeout=30)
            assert all(value not in inactive_retry.stdout + inactive_retry.stderr
                       for value in (*OLD.values(), *NEW.values()))
            assert inactive_retry.returncode == 1
            assert "expected exactly one IAM access key before rotation" in inactive_retry.stderr
            assert recovery in inactive_retry.stderr
            assert json.loads(fixture.read_text()) == state
        else:
            assert retry.returncode == 23
            assert retried_state["writes"] == expected_writes + expected_writes
            assert retried_state["parameters"] == OLD and retried_state["keys"] == [OLD[ACCESS]]


def main():
    runtime_key = re.search(r'^\s*runtime_kms_key_id\s*=\s*"([^"]+)"', (ROOT / "IaC/root.hcl").read_text(), re.M)[1]
    unit = SSM_UNIT.read_text()
    assert "kms_key_id = local.root_config.locals.runtime_kms_key_id" in unit
    assert all(f'"{name}" =' in unit for name in OLD)
    region = re.search(r'^\s*aws_region\s*=\s*"([^"]+)"',
                       (ROOT / "IaC/homelab/us-west-2/region.hcl").read_text(), re.M)[1]
    ca_sha = re.search(r'^expected_kubernetes_ca_sha256="([0-9a-f]{64})"', ROTATE.read_text(), re.M)[1]
    revision = re.search(r'^\s*data_revision\s*=\s*(\d+)', (ROOT / SECRET_UNIT).read_text(), re.M)[1]
    for rollback_fails in (False, True):
        verify_rotation(runtime_key, region, ca_sha, revision, rollback_fails=rollback_fails)
    print("External Secrets rotation rollback and retry match the runtime SSM key and one-key gate")


if __name__ == "__main__":
    if Path(sys.argv[0]).name in MOCK_COMMANDS:
        run_mock(Path(sys.argv[0]).name, sys.argv[1:], Path(os.environ["ROTATION_FIXTURE"]))
    else:
        main()
