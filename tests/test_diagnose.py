from copy import deepcopy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from diagnose import diagnose, net, usable, host

DATA = json.loads(Path("fixtures/lab.json").read_text())
class TestDiagnosis(unittest.TestCase):
    def setUp(self):
        self.data = deepcopy(DATA)
    def codes(self, scope):
        return {r["code"] for r in diagnose(self.data)["findings"] if r["scope"] == scope}
    def test_healthy(self):
        self.assertEqual(self.codes("terminal-a"),set())
    def test_bad_b(self):
        self.assertEqual(self.codes("terminal-b"),{"MASK_MISMATCH","GATEWAY_MISMATCH","DNS_MISMATCH","LEASE_MISMATCH","DNS_ANSWER_MISMATCH","DUPLICATE_IP"})
    def test_bad_c(self):
        self.assertEqual(self.codes("terminal-c"),{"GATEWAY_MISMATCH","GATEWAY_OFFLINK"})
    def test_network_bounds(self):
        n=net("192.0.2.0/26")
        self.assertFalse(usable(host("192.0.2.0"),n))
        self.assertTrue(usable(host("192.0.2.62"),n))
        self.assertFalse(usable(host("192.0.2.63"),n))
    def test_overlap(self):
        self.data["segments"][1]["cidr"]="192.0.2.0/25"
        self.assertIn("OVERLAP",diagnose(self.data)["summary"]["by_code"])
    def test_design_gateway(self):
        self.data["segments"][0]["gateway"]="192.0.2.63"
        self.assertIn("DESIGN_GATEWAY",self.codes("oficina-demo"))
    def test_gateway_collision(self):
        self.data["endpoints"][0]["ip"]="192.0.2.1"
        self.assertIn("GATEWAY_COLLISION",self.codes("terminal-a"))
    def test_snapshot_contradiction(self):
        self.data["endpoints"][0]["interface"]="192.0.2.11/26"
        self.assertIn("SNAPSHOT_CONTRADICTION",self.codes("terminal-a"))
    def test_unknown_segment(self):
        self.data["endpoints"][0]["segment"]="missing"
        self.assertEqual(self.codes("terminal-a"),{"UNKNOWN_SEGMENT"})
    def test_lease_missing(self):
        del self.data["endpoints"][0]["lease"]
        self.assertIn("LEASE_MISSING",self.codes("terminal-a"))
    def test_dns_missing_baseline(self):
        self.data["endpoints"][0]["dns_answer"]["name"]="other.example"
        self.assertIn("DNS_NO_BASELINE",self.codes("terminal-a"))
    def test_dns_order(self):
        self.data["segments"][0]["dns"]=["203.0.113.53","203.0.113.54"]
        self.data["endpoints"][0]["dns"]=["203.0.113.54","203.0.113.53"]
        self.assertIn("DNS_MISMATCH",self.codes("terminal-a"))
    def test_invalid_duplicate_endpoint(self):
        self.data["endpoints"].append(self.data["endpoints"][0])
        with self.assertRaises(ValueError):
            diagnose(self.data)
    def test_invalid_cidr(self):
        with self.assertRaises(ValueError):
            net("192.0.2.5/26")
    def test_invalid_ipv6(self):
        with self.assertRaises(ValueError):
            net("2001:db8::/32")
    def test_cli(self):
        out=subprocess.run([sys.executable,"diagnose.py","fixtures/lab.json"],capture_output=True,text=True,check=True)
        actual=json.loads(out.stdout)
        self.assertEqual(actual,diagnose(self.data))
        self.assertEqual(actual["summary"]["findings"],8)
    def test_cli_error(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"invalid.json"
            p.write_text("{}")
            out=subprocess.run([sys.executable,"diagnose.py",str(p)],capture_output=True,text=True)
            self.assertEqual(out.returncode,2)
            self.assertIn("invalid fixture",out.stderr)
