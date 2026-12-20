"""Deterministic tests for catalogue ingest, Awwwards discovery, and the Mac mini services."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "lib"))
sys.path.insert(0, str(ROOT / "tests"))

from helpers import make_repo, write_lift_output  # noqa: E402
from wunderkammer.awwwards import AwwwardsClient, listing_url, parse_detail, parse_listing  # noqa: E402
from wunderkammer.ingest import ingest_yoink_output  # noqa: E402
from wunderkammer.jobs import enqueue_job  # noqa: E402
from wunderkammer.libraryd import LibraryState, serve  # noqa: E402
from wunderkammer.sqlite_index import connect, connect_runtime, rebuild_library  # noqa: E402
from wunderkammer.sync_branch import SyncError, sync_ingest_branch  # noqa: E402
from wunderkammer.yoinkd import lift_section_command, process_one  # noqa: E402

FIXTURES = ROOT / "tests" / "fixtures"


class CatalogueTests(unittest.TestCase):
    def test_real_repo_validates(self) -> None:
        proc = subprocess.run(
            [sys.executable, str(ROOT / "scripts" / "validate_repo.py")],
            cwd=str(ROOT),
            capture_output=True,
            text=True,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("OK: all checks passed", proc.stdout)

    def test_reindex_builds_fts_tables(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = make_repo(Path(tmp))
            db = root / ".index" / "library.sqlite"
            stats = rebuild_library(root, db)
            self.assertEqual(stats["site_count"], 1)
            conn = connect(db)
            hit = conn.execute(
                "SELECT slug FROM sites_fts WHERE sites_fts MATCH 'example'"
            ).fetchone()
            self.assertEqual(hit["slug"], "example-test")
            conn.close()

    def test_ingest_is_idempotent_and_indexes_sections(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = make_repo(Path(tmp))
            output = Path(tmp) / "yoink-out"
            write_lift_output(output, "https://quynh.moe/")
            first = ingest_yoink_output(
                root,
                output,
                live_url="https://quynh.moe/",
                source="awwwards",
                awwwards={
                    "page_url": "https://www.awwwards.com/sites/quynh-folio",
                    "live_url": "https://quynh.moe/",
                    "title": "Quynh Folio",
                    "awards": ["Site of the Day"],
                    "technologies": ["GSAP"],
                    "colors": ["#FF5610"],
                    "fonts": ["Aeonik"],
                    "score": 7.44,
                    "description": "Folio",
                },
            )
            second = ingest_yoink_output(
                root,
                output,
                live_url="https://quynh.moe/",
                slug=first["slug"],
                source="awwwards",
            )
            self.assertEqual(first["slug"], second["slug"])
            rows = [json.loads(line) for line in (root / "sites.jsonl").read_text().splitlines() if line.strip()]
            self.assertEqual(len([row for row in rows if row["slug"] == first["slug"]]), 1)
            resource = (root / "resources" / f"{first['slug']}.md").read_text()
            self.assertIn("awwwards:", resource)
            self.assertIn("narrative:", resource)
            conn = connect(root / ".index" / "library.sqlite")
            section = conn.execute(
                "SELECT role, tsx FROM sections WHERE slug = ? AND band_id = 'band-1'",
                (first["slug"],),
            ).fetchone()
            self.assertEqual(section["role"], "hero")
            self.assertIn("Primary Block", section["tsx"])
            conn.close()

    def test_validator_rejects_partial_section(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = make_repo(Path(tmp))
            bad = root / "yoink" / "example-test" / "sections"
            bad.mkdir()
            (bad / "band-1.tsx").write_text("export const x = 1\n", encoding="utf-8")
            proc = subprocess.run(
                [sys.executable, str(root / "scripts" / "validate_repo.py"), "--root", str(root)],
                capture_output=True,
                text=True,
            )
            self.assertNotEqual(proc.returncode, 0)
            self.assertIn("missing", proc.stdout)


class AwwwardsTests(unittest.TestCase):
    def test_parsers_and_single_axis_urls(self) -> None:
        listing = parse_listing((FIXTURES / "awwwards_listing.html").read_text(), "https://www.awwwards.com/websites/")
        self.assertEqual([card["slug"] for card in listing], ["quynh-folio", "fine-acts"])
        detail = parse_detail(
            (FIXTURES / "awwwards_detail.html").read_text(),
            "https://www.awwwards.com/sites/quynh-folio",
        )
        self.assertEqual(detail["live_url"], "https://quynh.moe/")
        self.assertEqual(detail["score"], 7.44)
        self.assertIn("#FF5610", detail["colors"])
        self.assertIn("GSAP", detail["technologies"])
        self.assertEqual(
            listing_url(award="sotd"),
            "https://www.awwwards.com/websites/sites_of_the_day/",
        )
        with self.assertRaises(ValueError):
            listing_url(award="sotd", technology="gsap")

    def test_cache_rate_limit_and_degraded_fallback(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_runtime(Path(tmp) / "runtime.sqlite")
            calls = []
            sleeps = []
            clock = {"now": 1000.0}

            def fetch(url: str):
                calls.append(url)
                if url.endswith("/sites/quynh-folio"):
                    return 200, (FIXTURES / "awwwards_detail.html").read_text()
                return 200, (FIXTURES / "awwwards_listing.html").read_text()

            def sleep(seconds: float) -> None:
                sleeps.append(seconds)
                clock["now"] += seconds

            client = AwwwardsClient(
                conn,
                fetch=fetch,
                sleep=sleep,
                clock=lambda: clock["now"],
                min_interval=2.0,
            )
            cards, degraded, reason = client.listing("https://www.awwwards.com/websites/")
            self.assertFalse(degraded)
            self.assertEqual(len(cards), 2)
            cards_again, _, _ = client.listing("https://www.awwwards.com/websites/")
            self.assertEqual(len(calls), 1)
            detail, _, _ = client.detail("https://www.awwwards.com/sites/quynh-folio")
            self.assertEqual(detail["live_url"], "https://quynh.moe/")
            self.assertEqual(sleeps, [2.0])

            def blocked(url: str):
                return 403, "Forbidden"

            client.fetch = blocked
            clock["now"] += 13 * 60 * 60
            stale, degraded, reason = client.listing("https://www.awwwards.com/websites/")
            self.assertTrue(degraded)
            self.assertEqual(reason, "http_403")
            self.assertEqual(len(stale), 2)
            conn.close()


class ServiceTests(unittest.TestCase):
    def test_mcp_http_auth_and_enqueue(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = make_repo(Path(tmp))
            rebuild_library(root, root / ".index" / "library.sqlite")
            state = LibraryState(
                root,
                root / ".index" / "library.sqlite",
                root / ".index" / "runtime.sqlite",
                "secret",
                40,
            )
            server = serve(state, "127.0.0.1", 0)
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            port = server.server_address[1]
            try:
                health = json.loads(urllib.request.urlopen(f"http://127.0.0.1:{port}/health").read())
                self.assertTrue(health["ok"])
                denied = urllib.request.Request(f"http://127.0.0.1:{port}/v1/taxonomy")
                with self.assertRaises(urllib.error.HTTPError) as ctx:
                    urllib.request.urlopen(denied)
                self.assertEqual(ctx.exception.code, 401)

                def rpc(payload: dict) -> dict:
                    req = urllib.request.Request(
                        f"http://127.0.0.1:{port}/mcp",
                        data=json.dumps(payload).encode(),
                        headers={"Authorization": "Bearer secret", "Content-Type": "application/json"},
                    )
                    return json.loads(urllib.request.urlopen(req).read())

                init = rpc({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}})
                self.assertEqual(init["result"]["serverInfo"]["name"], "wunderkammer")
                listed = rpc({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
                names = [tool["name"] for tool in listed["result"]["tools"]]
                self.assertIn("search_references", names)
                self.assertIn("yoink_reference", names)
                search = rpc(
                    {
                        "jsonrpc": "2.0",
                        "id": 3,
                        "method": "tools/call",
                        "params": {"name": "search_references", "arguments": {"query": "example", "source": "local"}},
                    }
                )
                body = json.loads(search["result"]["content"][0]["text"])
                self.assertTrue(any(row["slug"] == "example-test" for row in body["results"]))
                queued = rpc(
                    {
                        "jsonrpc": "2.0",
                        "id": 4,
                        "method": "tools/call",
                        "params": {
                            "name": "yoink_reference",
                            "arguments": {"url": "https://fresh.example/", "freshness": "refresh"},
                        },
                    }
                )
                job = json.loads(queued["result"]["content"][0]["text"])
                self.assertEqual(job["status"], "queued")
                progress_req = urllib.request.Request(
                    f"http://127.0.0.1:{port}/mcp",
                    data=json.dumps(
                        {
                            "jsonrpc": "2.0",
                            "id": 6,
                            "method": "tools/call",
                            "params": {
                                "name": "yoink_reference",
                                "arguments": {"url": "https://example.test/", "freshness": "reuse"},
                                "_meta": {"progressToken": "p1"},
                            },
                        }
                    ).encode(),
                    headers={"Authorization": "Bearer secret", "Content-Type": "application/json"},
                )
                progress_body = urllib.request.urlopen(progress_req, timeout=5).read().decode()
                self.assertIn("notifications/progress", progress_body)
                self.assertIn("example-test", progress_body)
                polled = rpc(
                    {
                        "jsonrpc": "2.0",
                        "id": 5,
                        "method": "tools/call",
                        "params": {"name": "get_yoink_job", "arguments": {"job_id": job["job_id"]}},
                    }
                )
                self.assertEqual(json.loads(polled["result"]["content"][0]["text"])["status"], "queued")
            finally:
                server.shutdown()
                server.server_close()

    def test_worker_ingests_mock_lift_and_respects_cap(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = make_repo(Path(tmp))
            rebuild_library(root, root / ".index" / "library.sqlite")
            runtime = connect_runtime(root / ".index" / "runtime.sqlite")
            enqueue_job(runtime, "https://quynh.moe/", ["hero", "footer"], "refresh")

            def runner(url: str, out_dir: Path, bands: list[str]) -> None:
                self.assertEqual(bands[0], "hero")
                write_lift_output(out_dir, url)

            result = process_one(
                root,
                runtime,
                root / ".index" / "library.sqlite",
                daily_cap=40,
                ir_root=Path(tmp) / "ir",
                runner=runner,
            )
            self.assertEqual(result["status"], "ready")
            self.assertTrue((root / "yoink" / result["slug"] / "sections" / "band-1.tsx").is_file())
            capped = process_one(
                root,
                runtime,
                root / ".index" / "library.sqlite",
                daily_cap=1,
                ir_root=Path(tmp) / "ir",
                runner=runner,
            )
            self.assertEqual(capped["status"], "daily_cap")
            runtime.close()

    def test_lift_section_command_passes_slim_flag_and_tech_tags(self) -> None:
        plain = lift_section_command("yoink", "https://example.test/", Path("/tmp/out"), ["hero"])
        self.assertIn("--slim-wunderkammer", plain)
        self.assertNotIn("--tech-tags", plain)
        tagged = lift_section_command(
            "yoink",
            "https://quynh.moe/",
            Path("/tmp/out"),
            ["hero", "footer"],
            ["GSAP", "Lottie"],
        )
        self.assertEqual(tagged[tagged.index("--tech-tags") + 1], "GSAP,Lottie")
        self.assertIn("--slim-wunderkammer", tagged)

    def test_worker_invokes_yoink_with_catalogue_tech_tags(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = make_repo(Path(tmp))
            sites = root / "sites.jsonl"
            row = json.loads(sites.read_text().splitlines()[0])
            row["technologies"] = ["GSAP", "Vite"]
            sites.write_text(json.dumps(row) + "\n", encoding="utf-8")
            rebuild_library(root, root / ".index" / "library.sqlite")
            runtime = connect_runtime(root / ".index" / "runtime.sqlite")
            enqueue_job(runtime, "https://example.test/", ["hero"], "refresh")
            record = Path(tmp) / "argv.json"
            stub = Path(tmp) / "yoink-stub"
            stub.write_text(
                "#!/usr/bin/env python3\n"
                "import json, sys\n"
                "from pathlib import Path\n"
                f"sys.path.insert(0, {str(ROOT / 'tests')!r})\n"
                "from helpers import write_lift_output\n"
                "args = sys.argv[1:]\n"
                f"Path({str(record)!r}).write_text(json.dumps(args))\n"
                "out = Path(args[args.index('--out') + 1])\n"
                "write_lift_output(out, args[1])\n",
                encoding="utf-8",
            )
            stub.chmod(0o755)
            result = process_one(
                root,
                runtime,
                root / ".index" / "library.sqlite",
                yoink_bin=str(stub),
                daily_cap=40,
                ir_root=Path(tmp) / "ir",
            )
            self.assertEqual(result["status"], "ready", result)
            argv = json.loads(record.read_text())
            self.assertIn("--slim-wunderkammer", argv)
            self.assertEqual(argv[argv.index("--tech-tags") + 1], "GSAP,Vite")
            runtime.close()

    def test_sync_helper_never_commits_main(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = make_repo(Path(tmp))
            subprocess.run(["git", "init"], cwd=root, check=True, capture_output=True)
            subprocess.run(["git", "config", "user.email", "test@example.test"], cwd=root, check=True)
            subprocess.run(["git", "config", "user.name", "Test"], cwd=root, check=True)
            subprocess.run(["git", "add", "."], cwd=root, check=True)
            subprocess.run(["git", "commit", "-m", "seed"], cwd=root, check=True, capture_output=True)
            subprocess.run(["git", "branch", "-M", "main"], cwd=root, check=True)
            main_before = subprocess.run(
                ["git", "rev-parse", "main"], cwd=root, check=True, capture_output=True, text=True
            ).stdout.strip()
            (root / "sites.jsonl").write_text((root / "sites.jsonl").read_text() + "", encoding="utf-8")
            (root / "resources" / "example-test.md").write_text(
                (root / "resources" / "example-test.md").read_text() + "\n",
                encoding="utf-8",
            )
            result = sync_ingest_branch(root, message="ingest fixture")
            self.assertTrue(result["committed"])
            self.assertEqual(result["branch"], "ingest/awwwards")
            main_after = subprocess.run(
                ["git", "rev-parse", "main"], cwd=root, check=True, capture_output=True, text=True
            ).stdout.strip()
            self.assertEqual(main_before, main_after)
            branch = subprocess.run(
                ["git", "rev-parse", "--abbrev-ref", "HEAD"], cwd=root, check=True, capture_output=True, text=True
            ).stdout.strip()
            self.assertEqual(branch, "ingest/awwwards")

    def test_sync_refuses_unrelated_branch(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = make_repo(Path(tmp))
            subprocess.run(["git", "init"], cwd=root, check=True, capture_output=True)
            subprocess.run(["git", "config", "user.email", "test@example.test"], cwd=root, check=True)
            subprocess.run(["git", "config", "user.name", "Test"], cwd=root, check=True)
            subprocess.run(["git", "add", "."], cwd=root, check=True)
            subprocess.run(["git", "commit", "-m", "seed"], cwd=root, check=True, capture_output=True)
            subprocess.run(["git", "switch", "-c", "feature"], cwd=root, check=True, capture_output=True)
            with self.assertRaises(SyncError):
                sync_ingest_branch(root)


if __name__ == "__main__":
    unittest.main()
