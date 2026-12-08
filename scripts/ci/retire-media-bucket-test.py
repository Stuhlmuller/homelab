#!/usr/bin/env python3
import pathlib
import runpy
import unittest
from unittest.mock import Mock, patch

SCRIPT = pathlib.Path(__file__).resolve().parents[2] / "IaC/terragrunt-catalog/modules/aws-media-backup/before_apply.py"
MODULE = runpy.run_path(str(SCRIPT))


class RetirementTests(unittest.TestCase):
    def test_only_configured_destination(self):
        config = MODULE["CONFIG"].read_text()
        MODULE["validate_destination"](config)
        for old, new in (("bucket     =", "other ="), (MODULE["BUCKET"], "shared-backups"),
                         (MODULE["ACCOUNT"], "000000000000"), (MODULE["REGION"], "us-west-2")):
            with self.subTest(new=new), self.assertRaises(ValueError):
                MODULE["validate_destination"](config.replace(old, new))

    def test_other_bucket_or_shared_resource_in_plan_is_rejected(self):
        resource = {"type": "aws_s3_bucket", "address": "aws_s3_bucket.backup",
                    "change": {"actions": ["delete"], "before": {"bucket": MODULE["BUCKET"],
                                                                "region": MODULE["REGION"]}}}
        plan = {"resource_changes": [resource]}
        MODULE["validate_plan"](plan)
        resource["change"]["before"]["bucket"] = "shared-backup"
        with self.assertRaises(ValueError):
            MODULE["validate_plan"](plan)
        resource["change"]["before"]["bucket"] = MODULE["BUCKET"]
        plan["resource_changes"].append(dict(resource, type="aws_kms_key"))
        with self.assertRaises(ValueError):
            MODULE["validate_plan"](plan)

    def test_noop_only_accepted_when_bucket_is_absent(self):
        plan = {"resource_changes": []}
        with self.assertRaises(ValueError):
            MODULE["validate_plan"](plan)
        MODULE["validate_plan"](plan, bucket_absent=True)

    def test_identity_cleanup_rejects_shared_keys_and_unrelated_roles(self):
        for kind, name in (("aws_kms_key", "shared"), ("aws_iam_role", "backup")):
            with self.subTest(kind=kind), self.assertRaises(ValueError):
                MODULE["validate_identity_plan"]({"resource_changes": [{
                    "address": kind + "." + name, "type": kind,
                    "change": {"actions": ["delete"], "before": {"arn": "unrelated"}},
                }]})

    def test_all_pages_and_markers_are_drained(self):
        s3 = Mock(side_effect=[
            {"Uploads": [{"Key": "a%2Bb", "UploadId": "u"}]}, {}, {},
            {"Versions": [{"Key": "a%2Bb", "VersionId": "1"}]}, {},
            {"DeleteMarkers": [{"Key": "a%2Bb", "VersionId": "2"}]}, {}, {}, {}, {},
        ])
        with patch.dict(MODULE["drain"].__globals__, s3=s3):
            MODULE["drain"]()
        s3.assert_any_call("abort-multipart-upload", "--key", "a+b", "--upload-id", "u")
        self.assertEqual([c.kwargs["payload"] for c in s3.call_args_list if "payload" in c.kwargs],
                         ['{"Objects": [{"Key": "a+b", "VersionId": "1"}], "Quiet": true}',
                          '{"Objects": [{"Key": "a+b", "VersionId": "2"}], "Quiet": true}'])


if __name__ == "__main__":
    unittest.main()
