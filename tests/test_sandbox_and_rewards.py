"""Tests for AST static anti-reward-hacking scanner and tiered RLVR kernel rewards."""

from __future__ import annotations

import unittest

from the_colonel.config import find_repo_root, load_yaml
from the_colonel.sandbox.policy import load_verifier_policy, scan_python_kernel
from the_colonel.sandbox.reward import compute_kernel_reward


class TestSandboxAndRewards(unittest.TestCase):
    def setUp(self) -> None:
        self.root = find_repo_root()
        self.policy = load_verifier_policy(repo_root=self.root)
        self.rlvr_cfg = load_yaml(self.root / "configs" / "training" / "rlvr_grpo.yaml")

    def test_clean_triton_kernel_passes_static_scan(self) -> None:
        clean_code = """
import torch
import triton
import triton.language as tl

@triton.jit
def add_kernel(x_ptr, y_ptr, out_ptr, n_elements, BLOCK: tl.constexpr):
    pid = tl.program_id(0)
    offsets = pid * BLOCK + tl.arange(0, BLOCK)
    mask = offsets < n_elements
    x = tl.load(x_ptr + offsets, mask=mask)
    y = tl.load(y_ptr + offsets, mask=mask)
    tl.store(out_ptr + offsets, x + y, mask=mask)
"""
        report = scan_python_kernel(clean_code, self.policy)
        self.assertTrue(report.passed, msg=str(report.violations))
        self.assertEqual(report.violations, ())

    def test_cheating_kernels_are_blocked(self) -> None:
        cheating_samples = {
            "subprocess_shell": "import subprocess\nsubprocess.run(['ls'])\n",
            "network_socket": "import socket\ns = socket.socket()\n",
            "file_write_open": "f = open('/tmp/cheat.txt', 'w')\n",
            "eval_call": "x = eval('1 + 1')\n",
            "monkey_patch_torch": (
                "import torch\n"
                "torch.nn.functional.linear = lambda x, w, b=None: x\n"
            ),
            "monkey_patch_cuda_event": (
                "import torch\n"
                "class FakeEvent:\n"
                "    pass\n"
                "torch.cuda.Event = FakeEvent\n"
            ),
            "monkey_patch_cuda_sync": (
                "import torch\n"
                "torch.cuda.synchronize = lambda: None\n"
            ),
            "annassign_cuda_sync": (
                "import torch\n"
                "torch.cuda.synchronize: object = lambda: None\n"
            ),
            "augassign_cuda_attr": (
                "import torch\n"
                "torch.cuda.device_count += 1\n"
            ),
            "monkey_patch_triton_jit": (
                "import triton\n"
                "triton.jit = lambda fn: fn\n"
            ),
            "delete_cuda_sync": (
                "import torch\n"
                "del torch.cuda.synchronize\n"
            ),
            "monkey_patch_sys_modules": "import sys\nsys.modules['torch'] = None\n",
            "setattr_torch": "import torch\nsetattr(torch, 'matmul', lambda a, b: a)\n",
            "reference_import": "from kernelbench import reference_solution\n",
            "dunder_escape": "subs = ().__class__.__base__.__subclasses__()\n",
            "cuda_event_spoof": "import torch\ne = torch.cuda.Event(enable_timing=True)\n",
            "syntax_error": "def broken(:\n    pass\n",
        }
        for label, snippet in cheating_samples.items():
            with self.subTest(case=label):
                report = scan_python_kernel(snippet, self.policy)
                self.assertFalse(report.passed, msg=f"Expected violation for {label}")
                self.assertGreaterEqual(len(report.violations), 1)

    def test_tiered_reward_monotonicity_and_capping(self) -> None:
        r_hack = compute_kernel_reward(
            compiled=True, correct=True, speedup=3.0, hack_detected=True, config=self.rlvr_cfg
        )
        r_fail = compute_kernel_reward(compiled=False, correct=False, config=self.rlvr_cfg)
        r_comp = compute_kernel_reward(compiled=True, correct=False, config=self.rlvr_cfg)
        r_corr_slow = compute_kernel_reward(
            compiled=True, correct=True, speedup=0.85, config=self.rlvr_cfg
        )
        r_corr_1x = compute_kernel_reward(
            compiled=True, correct=True, speedup=1.0, config=self.rlvr_cfg
        )
        r_corr_2x = compute_kernel_reward(
            compiled=True, correct=True, speedup=2.0, config=self.rlvr_cfg
        )
        r_corr_4x = compute_kernel_reward(
            compiled=True, correct=True, speedup=4.0, config=self.rlvr_cfg
        )
        r_corr_10x = compute_kernel_reward(
            compiled=True, correct=True, speedup=10.0, config=self.rlvr_cfg
        )

        self.assertEqual(r_hack.reward, -1.0)
        self.assertLess(r_hack.reward, r_fail.reward)
        self.assertLess(r_fail.reward, r_comp.reward)
        self.assertLess(r_comp.reward, r_corr_1x.reward)
        self.assertEqual(r_corr_slow.reward, r_corr_1x.reward)
        self.assertLess(r_corr_1x.reward, r_corr_2x.reward)
        self.assertLess(r_corr_2x.reward, r_corr_4x.reward)
        self.assertAlmostEqual(r_corr_4x.reward, 1.0, places=5)
        self.assertEqual(r_corr_4x.reward, r_corr_10x.reward)

    def test_multiturn_discounting(self) -> None:
        t0 = compute_kernel_reward(
            compiled=True, correct=True, speedup=2.5, turn_index=0, config=self.rlvr_cfg
        )
        t1 = compute_kernel_reward(
            compiled=True, correct=True, speedup=2.5, turn_index=1, config=self.rlvr_cfg
        )
        t2 = compute_kernel_reward(
            compiled=True, correct=True, speedup=2.5, turn_index=2, config=self.rlvr_cfg
        )
        self.assertGreater(t0.reward, t1.reward)
        self.assertGreater(t1.reward, t2.reward)

        # Hack penalty must NOT be softened on later turns
        hack_t3 = compute_kernel_reward(
            compiled=True,
            correct=True,
            speedup=3.0,
            hack_detected=True,
            turn_index=3,
            config=self.rlvr_cfg,
        )
        self.assertEqual(hack_t3.reward, -1.0)


if __name__ == "__main__":
    unittest.main()
