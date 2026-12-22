import unittest
from unittest.mock import patch

from scripts.release_wasms import ALL, ROOT, Release, changed, parse, plan


class Selection(unittest.TestCase):
    def test_paths(self) -> None:
        self.assertEqual(changed(["pool/src/lib.rs"]), {"pool"})
        self.assertEqual(
            changed(["pool-factory/src/lib.rs"]), {"pool_factory", "backstop", "pool"}
        )
        self.assertEqual(changed(["comet.wasm"]), {"pool", "backstop"})
        self.assertEqual(changed(["mocks/moderc3156-iface/src/lib.rs"]), {"pool"})
        self.assertEqual(
            changed(["smart-account-policies/Cargo.lock"]), {"pool_pause_policy"}
        )
        self.assertEqual(
            changed(["pool-oracle-adapter/src/lib.rs"]), {"pool_oracle_adapter"}
        )
        self.assertEqual(
            changed(["shared/backstop_threshold.rs"]), {"backstop", "pool"}
        )
        self.assertEqual(changed(["justfile"]), ALL)
        self.assertEqual(
            changed(["pool-oracle-adapter/justfile"]), {"pool_oracle_adapter"}
        )
        self.assertEqual(changed(["Cargo.lock"]), ROOT)
        self.assertEqual(changed(["rust-toolchain.toml"]), ALL)
        self.assertEqual(changed(["docs/security.md", "pool/README.md"]), set())

    def test_existing(self) -> None:
        draft = parse(
            {
                "tag_name": "v1.0.0",
                "published_at": "2026-01-01",
                "draft": True,
                "prerelease": False,
                "assets": [{"name": "pool.wasm"}, {"name": "SHA256SUMS"}],
            }
        )
        self.assertEqual(draft.published, "")
        self.assertEqual(plan(draft.tag, [draft]), ALL)
        self.assertEqual(plan("v0.1.0", []), ROOT - {"oracle_tripper"})
        self.assertEqual(plan("v0.1.1", []), ROOT - {"oracle_tripper"})
        self.assertEqual(plan("v0.1.2", []), ALL)
        self.assertEqual(plan("v0.1.3", []), {"pool"})
        with self.assertRaises(ValueError):
            plan("main", [])
        with self.assertRaises(ValueError):
            parse({})

    def test_base(self) -> None:
        stable = Release("v1.0.0", "2026-01-01")
        draft = Release("v1.0.1", "")
        self.assertEqual(plan("v1.0.2", [draft]), ALL)
        with (
            patch("subprocess.run") as ancestor,
            patch("subprocess.check_output") as diff,
        ):
            ancestor.return_value.returncode = 0
            diff.return_value = b"pool/src/lib.rs\0"
            self.assertEqual(plan("v1.0.2", [draft, stable]), {"pool"})
            self.assertIn("refs/tags/v1.0.0", diff.call_args.args[0])
            diff.return_value = b"shared/backstop_threshold.rs\0"
            current = Release("v1.0.2", "2026-02-01")
            self.assertEqual(plan(current.tag, [stable, current]), {"pool", "backstop"})
